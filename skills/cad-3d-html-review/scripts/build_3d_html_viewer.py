"""
Standalone Exact-STEP 3D PDF-Style Interactive HTML Drawing Builder.
Gzip-compresses model_data.json (produced by tessellate_fcstd.py) and injects it into
resources/viewer_template.html to create a single self-contained .html file that opens
directly in any browser via file:/// with zero local server required.

Usage:
    python build_3d_html_viewer.py <model_data.json> <output.html>
"""

import os
import re
import sys
import json
import gzip
import base64
import html

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE_PATH = os.path.join(SKILL_DIR, "resources", "viewer_template.html")


def build_html(model_json_path, out_html_path, template_path=TEMPLATE_PATH):
    with open(model_json_path, "rb") as f:
        raw_bytes = f.read()

    meta = json.loads(raw_bytes.decode("utf-8"))
    gz_bytes = gzip.compress(raw_bytes, compresslevel=9)
    gz_b64 = base64.b64encode(gz_bytes).decode("ascii")

    with open(template_path, "r", encoding="utf-8") as f:
        tpl = f.read()

    title = html.escape(str(meta.get("title", "Exact STEP 3D Engineering Drawing Review")))
    subtitle = html.escape(str(meta.get("subtitle", "")))
    badge = html.escape(str(meta.get("badge", "EXACT STEP 1:1")))
    pills_html = "".join(f"<span>{html.escape(str(p))}</span>" for p in meta.get("footerPills", []))

    out = (
        tpl.replace("__DOC_TITLE__", title)
           .replace("__DOC_SUBTITLE__", subtitle)
           .replace("__DOC_BADGE__", badge)
           .replace("__FOOTER_PILLS__", pills_html)
           .replace("__MODEL_GZ_B64__", gz_b64)
    )

    unreplaced = re.findall(r"__[A-Z0-9_]+__", out)
    if unreplaced:
        raise RuntimeError(f"Unreplaced template placeholders found: {unreplaced}")

    os.makedirs(os.path.dirname(os.path.abspath(out_html_path)), exist_ok=True)
    with open(out_html_path, "w", encoding="utf-8") as f:
        f.write(out)

    parts = meta.get("parts", [])
    tot_tris = sum(int(p.get("tCount", 0)) for p in parts)
    print(
        f"Built standalone Exact-STEP 3D HTML viewer: {out_html_path}\n"
        f"  Exact Parts  : {len(parts)} ({tot_tris:,} tris)\n"
        f"  Raw JSON     : {len(raw_bytes)/1e6:.2f} MB\n"
        f"  Gzipped      : {len(gz_bytes)/1e6:.2f} MB\n"
        f"  HTML Out     : {os.path.getsize(out_html_path)/1e6:.2f} MB\n"
        f"  Placeholders : 0"
    )


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python build_3d_html_viewer.py <model_data.json> <output.html>")
        sys.exit(1)
    build_html(sys.argv[1], sys.argv[2])
