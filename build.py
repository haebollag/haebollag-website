#!/usr/bin/env python3
"""해볼락(haebollag.com) 새 홈페이지 정적 빌드 스크립트.

data/content.json + src/templates/*.html → 사이트 루트의 정적 HTML 6장
  index.html, about.html, artworks.html, design.html, local.html, contact.html

사용법 (저장소 루트에서):
    python3 build.py

필요 패키지: Jinja2
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

try:
    from jinja2 import Environment, FileSystemLoader, select_autoescape
except ImportError:  # pragma: no cover
    sys.exit("Jinja2가 필요합니다: pip install jinja2")

ROOT = Path(__file__).resolve().parent
TEMPLATES = ROOT / "src" / "templates"
CONTENT = ROOT / "data" / "content.json"

PAGES = [
    ("home", "index.html", "index.html"),
    ("about", "about.html", "about.html"),
    ("artworks", "artworks.html", "artworks.html"),
    ("design", "design.html", "design.html"),
    ("local", "local.html", "local.html"),
    ("contact", "contact.html", "contact.html"),
]


def main() -> int:
    content = json.loads(CONTENT.read_text(encoding="utf-8"))
    env = Environment(
        loader=FileSystemLoader(str(TEMPLATES)),
        autoescape=select_autoescape(["html", "xml"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    for page_id, template_name, out_name in PAGES:
        meta = content["pages"][page_id]
        html = env.get_template(template_name).render(page=page_id, meta=meta, **content)
        out = ROOT / out_name
        out.write_text(html, encoding="utf-8")
        print(f"  built {out_name:14s} {len(html) / 1024:6.1f} KB")
    print("빌드 완료 —", ", ".join(p[2] for p in PAGES))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
