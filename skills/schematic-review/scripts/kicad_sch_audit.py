#!/usr/bin/env python3
"""
Deterministic KiCad (.kicad_sch) & Schematic PDF Audit Helper for /schematic-review.

Features:
1. Auto-detects kicad-cli (if installed) to run native ERC in JSON mode.
2. Parses KiCad 6/7/8/9+ S-expression (.kicad_sch) hierarchies directly:
   - Compares .kicad_sch vs .kicad_pcb timestamps & flags unreferenced .kicad_sch files.
   - Verifies parent sheet pins vs child hierarchical_labels.
   - Detects unannotated ('?') and duplicate (Reference, unit) symbols.
   - Resolves exact pin-to-net connectivity (proper rotation-before-mirror transform,
     power-symbol pin offsets, mid-segment T-connections, no_connects, and DNP flags).
   - Flags true floating/unconnected IC/connector/passive pins.
   - Summarizes root inter-sheet wiring, power/PG/EN nets, straps, crystals, and USB-C CC/VBUS nets.
3. PDF Fallback Mode: extracts per-page text/nets and optionally renders high-DPI PNGs
   for visual inspection when KiCad source files are unavailable.
"""

import argparse
import glob
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict


def parse_sexpr(txt: str):
    tokens = []
    i, n = 0, len(txt)
    while i < n:
        c = txt[i]
        if c in ' \t\r\n':
            i += 1
        elif c in '()':
            tokens.append(c)
            i += 1
        elif c == '"':
            j, buf = i + 1, []
            while j < n:
                ch = txt[j]
                if ch == '\\' and j + 1 < n:
                    buf.append(txt[j + 1])
                    j += 2
                elif ch == '"':
                    break
                else:
                    buf.append(ch)
                    j += 1
            tokens.append(('STR', ''.join(buf)))
            i = j + 1
        else:
            j = i
            while j < n and txt[j] not in ' \t\r\n()':
                j += 1
            tokens.append(txt[i:j])
            i = j
    stack = [[]]
    for tok in tokens:
        if tok == '(':
            lst = []
            stack[-1].append(lst)
            stack.append(lst)
        elif tok == ')':
            if len(stack) > 1:
                stack.pop()
        else:
            stack[-1].append(tok[1] if isinstance(tok, tuple) else tok)
    return stack[0][0] if stack[0] else []


def pt(x, y):
    return (round(float(x), 2), round(float(y), 2))


def find_sub(lst, key):
    for item in lst:
        if isinstance(item, list) and item and item[0] == key:
            return item
    return None


def find_all(lst, key):
    return [item for item in lst if isinstance(item, list) and item and item[0] == key]


def get_prop(lst, name):
    for item in find_all(lst, 'property'):
        if len(item) >= 3 and item[1] == name:
            return item[2]
    return ''


def transform_pin(px, py, sx, sy, sangle, mirror):
    """KiCad applies symbol rotation first in Y-up space, then mirror, then negates Y for schematic space."""
    rad = math.radians(sangle)
    ca, sa = math.cos(rad), math.sin(rad)
    rx = px * ca - py * sa
    ry = px * sa + py * ca
    if mirror == 'x':
        ry = -ry
    elif mirror == 'y':
        rx = -rx
    return pt(sx + rx, sy - ry)


def find_kicad_cli():
    exe = shutil.which('kicad-cli')
    if exe:
        return exe
    if os.name == 'nt':
        for pat in (r'C:\Program Files\KiCad\*\bin\kicad-cli.exe', r'C:\Program Files (x86)\KiCad\*\bin\kicad-cli.exe'):
            matches = sorted(glob.glob(pat), reverse=True)
            if matches:
                return matches[0]
    return None


def resolve_sheet_nets(tree):
    lib_pins = defaultdict(list)
    lib_sec = find_sub(tree, 'lib_symbols')
    if lib_sec:
        for sym in find_all(lib_sec, 'symbol'):
            lid = sym[1]
            for sub in find_all(sym, 'symbol'):
                parts = sub[1].rsplit('_', 2)
                unit = int(parts[1]) if len(parts) == 3 and parts[1].isdigit() else 0
                for p in find_all(sub, 'pin'):
                    at, nm, nb = find_sub(p, 'at'), find_sub(p, 'name'), find_sub(p, 'number')
                    if at and nm and nb:
                        lib_pins[(lid, unit)].append((nb[1], nm[1], p[1], float(at[1]), float(at[2])))

    parent = {}

    def find(p):
        if p not in parent:
            parent[p] = p
        while parent[p] != p:
            parent[p] = parent[parent[p]]
            p = parent[p]
        return p

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    segments = []
    for w in find_all(tree, 'wire'):
        pts_node = find_sub(w, 'pts')
        if pts_node:
            coords = [pt(x[1], x[2]) for x in find_all(pts_node, 'xy')]
            for i in range(len(coords) - 1):
                union(coords[i], coords[i + 1])
                segments.append((coords[i], coords[i + 1]))

    nc_pts = set(pt(nc[1][1], nc[1][2]) for nc in find_all(tree, 'no_connect') if len(nc) > 1 and nc[1][0] == 'at')
    junc_pts = set(pt(jn[1][1], jn[1][2]) for jn in find_all(tree, 'junction') if len(jn) > 1 and jn[1][0] == 'at')

    by_lbl = defaultdict(list)
    for lt in ('label', 'global_label', 'hierarchical_label'):
        for l in find_all(tree, lt):
            at = find_sub(l, 'at')
            if at:
                by_lbl[(lt, l[1])].append(pt(at[1], at[2]))

    sheet_pins = []
    for sh in find_all(tree, 'sheet'):
        sn = get_prop(sh, 'Sheetname')
        for sp in find_all(sh, 'pin'):
            at = find_sub(sp, 'at')
            if at:
                sheet_pins.append((sn, sp[1], sp[2], pt(at[1], at[2])))

    pwr_pts = defaultdict(list)
    comp_pins = []
    dnp_map = {}
    for s in find_all(tree, 'symbol'):
        lid_n, at_n = find_sub(s, 'lib_id'), find_sub(s, 'at')
        if not lid_n or not at_n:
            continue
        lid = lid_n[1]
        sx, sy = float(at_n[1]), float(at_n[2])
        sang = float(at_n[3]) if len(at_n) > 3 else 0.0
        mir_n = find_sub(s, 'mirror')
        mirror = mir_n[1] if mir_n else None
        unit_n = find_sub(s, 'unit')
        unit = int(unit_n[1]) if unit_n else 1
        ref, val = get_prop(s, 'Reference'), get_prop(s, 'Value')
        dnp_n = find_sub(s, 'dnp')
        is_dnp = (dnp_n[1] == 'yes') if dnp_n and len(dnp_n) > 1 else False

        if lid.startswith('power:'):
            p_list = lib_pins.get((lid, 1), []) + lib_pins.get((lid, 0), [])
            wp = transform_pin(p_list[0][3], p_list[0][4], sx, sy, sang, mirror) if p_list else pt(sx, sy)
            pwr_pts[val].append(wp)
            continue
        if ref.startswith('#'):
            continue
        dnp_map[ref] = is_dnp
        for u in (0, unit):
            for pnum, pname, ptype, px, py in lib_pins.get((lid, u), []):
                wp = transform_pin(px, py, sx, sy, sang, mirror)
                comp_pins.append((ref, val, pnum, pname, ptype, wp, is_dnp))

    non_wire_pts = (
        set(p for *_, p, _ in comp_pins)
        | set(p for *_, p in sheet_pins)
        | junc_pts
        | nc_pts
    )
    for pts in by_lbl.values():
        non_wire_pts.update(pts)
    for pts in pwr_pts.values():
        non_wire_pts.update(pts)

    for p in non_wire_pts:
        px, py = p
        for (x1, y1), (x2, y2) in segments:
            if x1 == x2 == px and min(y1, y2) <= py <= max(y1, y2):
                union(p, (x1, y1))
            elif y1 == y2 == py and min(x1, x2) <= px <= max(x1, x2):
                union(p, (x1, y1))

    for pts in by_lbl.values():
        for p in pts[1:]:
            union(pts[0], p)
    for pts in pwr_pts.values():
        for p in pts[1:]:
            union(pts[0], p)

    net_names = defaultdict(set)
    for (lt, ln), pts in by_lbl.items():
        for p in pts:
            net_names[find(p)].add(ln)
    for pwr_name, pts in pwr_pts.items():
        for p in pts:
            net_names[find(p)].add(pwr_name)

    nc_roots = set(find(p) for p in nc_pts)
    nets = defaultdict(list)
    for ref, val, pnum, pname, ptype, wp, is_dnp in comp_pins:
        nets[find(wp)].append(('COMP', ref, val, pnum, pname, ptype, is_dnp))
    for sn, spname, sptype, wp in sheet_pins:
        nets[find(wp)].append(('SHEET', sn, '', spname, sptype, 'sheet_pin', False))

    return net_names, nets, nc_roots, dnp_map


def audit_kicad_project(root_sch_path, sheet_filter=None, net_filter=None, dump_all=False):
    sch_dir = os.path.dirname(os.path.abspath(root_sch_path))
    root_fn = os.path.basename(root_sch_path)

    # 1. Discover hierarchy recursively
    trees = {}
    active_order = []

    def load_recursive(fn):
        if fn in trees:
            return
        full_p = os.path.join(sch_dir, fn)
        if not os.path.exists(full_p):
            print(f"[ERROR] Missing referenced sheet file: {full_p}")
            return
        txt = open(full_p, encoding='utf-8', errors='ignore').read()
        tree = parse_sexpr(txt)
        trees[fn] = tree
        active_order.append(fn)
        for sh in find_all(tree, 'sheet'):
            sf = get_prop(sh, 'Sheetfile')
            if sf:
                load_recursive(sf)

    load_recursive(root_fn)

    print(f"=== KICAD PROJECT AUDIT: {root_sch_path} ===")
    print(f"Active sheets ({len(active_order)}): {', '.join(active_order)}")

    # Unreferenced .kicad_sch files & .kicad_pcb staleness
    all_sch_on_disk = set(os.path.basename(p) for p in glob.glob(os.path.join(sch_dir, '*.kicad_sch')))
    unused_sch = sorted(all_sch_on_disk - set(active_order))
    if unused_sch:
        print(f"[INFO] Unreferenced .kicad_sch files in folder: {', '.join(unused_sch)}")

    pcb_files = glob.glob(os.path.join(sch_dir, '*.kicad_pcb'))
    if pcb_files:
        newest_sch_mtime = max(os.path.getmtime(os.path.join(sch_dir, f)) for f in active_order)
        pcb_mtime = os.path.getmtime(pcb_files[0])
        if newest_sch_mtime > pcb_mtime + 5:
            print(f"[WARN] PCB file ({os.path.basename(pcb_files[0])}) is older than schematics — do NOT rely on .kicad_pcb for netlist checks!")

    # Optional kicad-cli ERC
    kcli = find_kicad_cli()
    if kcli:
        with tempfile.TemporaryDirectory() as td:
            erc_json = os.path.join(td, 'erc.json')
            cmd = [kcli, 'sch', 'erc', '--format', 'json', '--output', erc_json, root_sch_path]
            res = subprocess.run(cmd, capture_output=True, text=True)
            if os.path.exists(erc_json):
                data = json.load(open(erc_json, encoding='utf-8'))
                sheets_erc = data.get('sheets', [])
                total_v = sum(len(s.get('violations', [])) for s in sheets_erc)
                print(f"\n=== KICAD-CLI NATIVE ERC ({total_v} violations) ===")
                for s in sheets_erc:
                    for v in s.get('violations', [])[:50]:
                        items_desc = "; ".join(it.get('description', '') for it in v.get('items', []))
                        print(f"  [{v.get('severity','?').upper()}] {v.get('type')}: {v.get('description')} -> {items_desc}")

    # 2. Annotation, Duplicate & Hierarchy Checks
    print("\n=== HIERARCHY, ANNOTATION & GLOBAL LABEL CHECKS ===")
    refs_seen = {}
    glabels = defaultdict(list)
    issues_found = 0
    for fn in active_order:
        tree = trees[fn]
        for gl in find_all(tree, 'global_label'):
            glabels[gl[1]].append(fn)
        for s in find_all(tree, 'symbol'):
            lid = find_sub(s, 'lib_id')
            if not lid or lid[1].startswith('power:'):
                continue
            ref, val = get_prop(s, 'Reference'), get_prop(s, 'Value')
            if ref.startswith('#'):
                continue
            unit_n = find_sub(s, 'unit')
            unit = int(unit_n[1]) if unit_n else 1
            if '?' in ref:
                print(f"  [UNANNOTATED] [{fn}] {ref} ({val})")
                issues_found += 1
            k = (ref, unit)
            if k in refs_seen:
                print(f"  [DUPLICATE REF] {ref} unit {unit} in {refs_seen[k]} AND ({fn}, {val})")
                issues_found += 1
            refs_seen[k] = (fn, val)

        for sh in find_all(tree, 'sheet'):
            sf = get_prop(sh, 'Sheetfile')
            spins = {sp[1]: sp[2] for sp in find_all(sh, 'pin')}
            if sf in trees:
                hlabels = {hl[1]: (find_sub(hl, 'shape')[1] if find_sub(hl, 'shape') else '?') for hl in find_all(trees[sf], 'hierarchical_label')}
                if set(spins.keys()) != set(hlabels.keys()):
                    print(f"  [HIERARCHY MISMATCH] {fn} -> {sf}: parent_only={sorted(set(spins)-set(hlabels))}, child_only={sorted(set(hlabels)-set(spins))}")
                    issues_found += 1

    for gl, fns in sorted(glabels.items()):
        if len(fns) == 1:
            print(f"  [SINGLETON GLOBAL LABEL] '{gl}' appears only once (in {fns[0]})")
            issues_found += 1
    if issues_found == 0:
        print("  OK — Zero unannotated refs, duplicate refs, hierarchy mismatches, or singleton global labels.")

    # 3. Per-sheet connectivity, floating pins, TP value mismatches, and net dump
    for fn in active_order:
        if sheet_filter and sheet_filter.lower() not in fn.lower():
            continue
        net_names, nets, nc_roots, _ = resolve_sheet_nets(trees[fn])
        print(f"\n================ {fn} ================")

        # Check floating pins & TestPoint value mismatches & inter-sheet connections
        for r, items in sorted(nets.items(), key=lambda kv: str(sorted(net_names.get(kv[0], ['~'])))):
            nm = sorted(net_names.get(r, []))
            is_nc = r in nc_roots

            # Unconnected singletons
            if len(items) == 1 and not nm and not is_nc:
                kind, rf, vl, pn, pnm, pt_, is_dnp = items[0]
                if kind == 'SHEET' and not pnm.startswith('{'):
                    print(f"  [UNCONNECTED SHEET PIN] {rf}.{pnm} ({pt_})")
                elif kind == 'COMP' and pt_ != 'no_connect' and not any(x in pnm.upper() for x in ('NC', 'DNC')):
                    print(f"  [FLOATING PIN] {rf}({vl}{',DNP' if is_dnp else ''}).{pn}({pnm}) [{pt_}]")

            # TestPoint Value vs Net Name check
            for kind, rf, vl, pn, pnm, pt_, is_dnp in items:
                if kind == 'COMP' and rf.startswith('TP') and nm and vl and vl not in ('TestPoint', '~'):
                    if vl not in nm and any(v_tok in vl.upper() for v_tok in ('VCC', 'VDD', '1V', '2V', '3V', '5V', '12V')):
                        print(f"  [TP LABEL MISMATCH] {rf} has Value='{vl}' on net {nm}")

            # Filtered or full net dump
            if net_filter:
                hay = f"{nm} " + " ".join(f"{it[1]} {it[2]} {it[4]}" for it in items)
                if net_filter.lower() not in hay.lower():
                    continue
            elif not dump_all:
                # Default concise summary: show inter-sheet links and named non-GND nets
                if 'GND' in nm or 'GNDPWR' in nm:
                    continue
                if not nm and not any(it[0] == 'SHEET' for it in items):
                    continue

            desc = ", ".join(
                f"{it[1]}.{it[3]}({it[4]})" if it[0] == 'SHEET'
                else f"{it[1]}({it[2]}{',DNP' if it[6] else ''}).{it[3]}({it[4]})"
                for it in items[:14]
            )
            extra = f" ...+{len(items)-14}" if len(items) > 14 else ""
            print(f"  NET {nm if nm else '[WIRE]'}{' [NC]' if is_nc else ''}: {desc}{extra}")


def audit_pdf(pdf_path, render_dir=None, dpi=200):
    print(f"=== PDF SCHEMATIC EXTRACTION: {pdf_path} ===")
    try:
        import pymupdf
        doc = pymupdf.open(pdf_path)
        print(f"Pages: {len(doc)}")
        for i, page in enumerate(doc):
            txt = page.get_text()
            lines = [ln.strip() for ln in txt.splitlines() if len(ln.strip()) > 1]
            print(f"\n--- Page {i+1} ({len(lines)} text items) ---")
            print("  Sample:", " | ".join(lines[:30]))
            if render_dir:
                os.makedirs(render_dir, exist_ok=True)
                out_png = os.path.join(render_dir, f"page_{i+1:02d}.png")
                pix = page.get_pixmap(dpi=dpi)
                pix.save(out_png)
                print(f"  Rendered: {out_png}")
    except ImportError:
        from pypdf import PdfReader
        reader = PdfReader(pdf_path)
        print(f"Pages: {len(reader.pages)} (install pymupdf to render page PNGs)")
        for i, page in enumerate(reader.pages):
            txt = page.extract_text() or ''
            lines = [ln.strip() for ln in txt.splitlines() if ln.strip()]
            print(f"\n--- Page {i+1} ({len(lines)} text lines) ---")
            print("  Sample:", " | ".join(lines[:30]))


def main():
    ap = argparse.ArgumentParser(description="KiCad (.kicad_sch) & PDF Schematic Audit Helper")
    ap.add_argument("target", help="Path to root .kicad_sch, project directory, or .pdf schematic")
    ap.add_argument("--sheet", help="Filter output to matching sheet filename")
    ap.add_argument("--net", help="Filter nets/components by substring (e.g. 'VCC', 'SPI', 'U5', 'CC1')")
    ap.add_argument("--dump-all", action="store_true", help="Dump all unnamed 2+ pin nets as well")
    ap.add_argument("--render-dir", help="For PDF mode: directory to render high-DPI page PNGs")
    ap.add_argument("--dpi", type=int, default=200, help="DPI for PDF page rendering (default: 200)")
    args = ap.parse_args()

    target = os.path.abspath(args.target)
    if os.path.isdir(target):
        pro_files = glob.glob(os.path.join(target, '*.kicad_pro'))
        if pro_files:
            cand = os.path.splitext(pro_files[0])[0] + '.kicad_sch'
            if os.path.exists(cand):
                target = cand
        if os.path.isdir(target):
            schs = glob.glob(os.path.join(target, '*.kicad_sch'))
            pdfs = glob.glob(os.path.join(target, '*.pdf'))
            target = schs[0] if schs else (pdfs[0] if pdfs else target)

    if target.lower().endswith('.pdf'):
        audit_pdf(target, render_dir=args.render_dir, dpi=args.dpi)
    elif target.lower().endswith('.kicad_sch'):
        audit_kicad_project(target, sheet_filter=args.sheet, net_filter=args.net, dump_all=args.dump_all)
    else:
        sys.exit(f"No .kicad_sch or .pdf schematic found at: {target}")


if __name__ == '__main__':
    main()
