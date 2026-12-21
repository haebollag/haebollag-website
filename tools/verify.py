#!/usr/bin/env python3
"""해볼락 새 홈페이지 시안 — 로컬 정적 서버 + Playwright 검증/스크린샷 스크립트.

검증 항목
  · 데스크톱(1440×900) · 모바일(390×844) 모든 페이지
  · 모든 이미지 로드 (naturalWidth > 0)
  · 한글 한 글자 떨어짐(고아 줄) 0건
  · 가로 넘침(scrollWidth) 없음, 콘솔 오류·404 없음
  · 모바일 햄버거 메뉴 열기/닫기, 내비게이션 이동
  · 관리자 화면(admin/index.html) 렌더링

산출물
  · preview/{desktop,mobile}-<page>.png  (전체 페이지)
  · preview/{desktop,mobile}-<page>-hero.png
  · preview/mobile-nav-open.png, preview/desktop-admin.png
  · preview/verification-report.json

사용법: python3 tools/verify.py
"""
from __future__ import annotations

import functools
import http.server
import json
import socket
import threading
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
PREVIEW = ROOT / "preview"
PREVIEW.mkdir(exist_ok=True)

PAGES = ["index.html", "about.html", "artworks.html", "local.html", "contact.html", "admin/index.html"]
PAGE_NAMES = {"index.html": "home"}
VIEWPORTS = {"desktop": {"width": 1440, "height": 900}, "mobile": {"width": 390, "height": 844}}

ORPHAN_JS = r"""
() => {
  const blocks = document.querySelectorAll(
    'p, h1, h2, h3, h4, .eyebrow, .card__tag, .arrow-link, .btn, .contact-item__value, .feature-card__title, .timeline__title, .expansion-item__title, .portfolio__title, .portfolio__badge, .portfolio__subtitle, .section-title, .band__statement, .band__title, .contact-statement, .source-card__title'
  );
  const out = [];
  for (const el of blocks) {
    if (el.closest('script,style,noscript')) continue;
    const st = getComputedStyle(el);
    if (st.display === 'none' || st.visibility === 'hidden') continue;
    const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, {
      acceptNode(n) {
        if (!n.nodeValue.trim()) return NodeFilter.FILTER_REJECT;
        const p = n.parentElement;
        if (!p) return NodeFilter.FILTER_REJECT;
        const ps = getComputedStyle(p);
        if (ps.display === 'none' || ps.visibility === 'hidden') return NodeFilter.FILTER_REJECT;
        return NodeFilter.FILTER_ACCEPT;
      }
    });
    const nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);
    if (!nodes.length) continue;
    const chars = [];
    for (const n of nodes) {
      const t = n.nodeValue;
      for (let i = 0; i < t.length; i++) {
        if (/\s/.test(t[i])) continue;
        const r = document.createRange();
        r.setStart(n, i); r.setEnd(n, i + 1);
        const rects = r.getClientRects();
        if (!rects.length) continue;
        const rc = rects[0];
        chars.push({ ch: t[i], y: rc.top + rc.height / 2, h: rc.height, x: rc.left, w: rc.width });
      }
    }
    if (!chars.length) continue;
    const tol = Math.max(4, (chars[0].h || 16) * 0.52);
    const lines = [];
    for (const c of chars) {
      let line = lines.find(l => Math.abs(l.y - c.y) <= tol);
      if (!line) { line = { y: c.y, chars: [] }; lines.push(line); }
      line.chars.push(c);
    }
    lines.sort((a, b) => a.y - b.y);
    for (const l of lines) l.chars.sort((a, b) => a.x - b.x);
    const texts = lines.map(l => l.chars.map(c => c.ch).join(''));
    const lastText = texts[texts.length - 1] || '';
    const single = texts.filter(t => t.length === 1);
    if (lastText.length <= 2 || single.length) {
      out.push({ tag: el.tagName.toLowerCase(), cls: typeof el.className === 'string' ? el.className : '', text: (el.textContent || '').trim().slice(0, 70), lines: texts.length, lastLine: lastText, singleLines: single });
    }
  }
  return out;
}
"""

IMG_JS = r"""
() => Array.from(document.images).map(i => ({
  src: i.getAttribute('src'),
  complete: i.complete,
  naturalWidth: i.naturalWidth,
  naturalHeight: i.naturalHeight
}))
"""

LAYOUT_JS = r"""
() => ({
  scrollWidth: document.documentElement.scrollWidth,
  innerWidth: window.innerWidth,
  scrollHeight: document.documentElement.scrollHeight,
  title: document.title,
  h1: (document.querySelector('h1') || {}).textContent || '',
  navLinks: Array.from(document.querySelectorAll('#primary-nav a')).map(a => [a.textContent.trim(), a.getAttribute('href'), a.classList.contains('is-active')]),
  ogTitle: (document.querySelector('meta[property="og:title"]') || {}).content || '',
  ogImage: (document.querySelector('meta[property="og:image"]') || {}).content || '',
  kanjiKeepAll: getComputedStyle(document.body).wordBreak
})
"""


def start_server() -> tuple[http.server.ThreadingHTTPServer, int]:
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(ROOT))

    class Quiet(http.server.ThreadingHTTPServer):
        def handle_error(self, request, client_address):  # noqa: D401
            pass

    srv = Quiet(("127.0.0.1", 0), handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, port


def scroll_through(page) -> None:
    height = page.evaluate("document.documentElement.scrollHeight")
    y = 0
    while y < height:
        page.evaluate("(y) => window.scrollTo(0, y)", y)
        page.wait_for_timeout(70)
        y += 500
        height = page.evaluate("document.documentElement.scrollHeight")
    page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    page.wait_for_timeout(250)
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(300)


def main() -> int:
    srv, port = start_server()
    base = f"http://127.0.0.1:{port}"
    report = {"base": base, "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"), "pages": {}, "problems": []}
    # HTTP status check
    for p in PAGES:
        with urllib.request.urlopen(f"{base}/{p}") as r:
            report["pages"].setdefault(p, {})["http_status"] = r.status

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for vp_name, vp in VIEWPORTS.items():
            for page_path in PAGES:
                name = PAGE_NAMES.get(page_path, page_path.replace("/", "-").replace(".html", ""))
                ctx = browser.new_context(viewport=vp, device_scale_factor=1, locale="ko-KR")
                page = ctx.new_page()
                console_errors, failed = [], []
                page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
                page.on("pageerror", lambda e: console_errors.append("pageerror: " + str(e)))
                page.on("requestfailed", lambda r: failed.append(r.url))
                url = f"{base}/{page_path}"
                resp = page.goto(url, wait_until="load", timeout=45000)
                page.wait_for_timeout(400)
                try:
                    page.evaluate("() => document.fonts && document.fonts.ready")
                except Exception:
                    pass
                page.wait_for_timeout(600)
                scroll_through(page)

                imgs = page.evaluate(IMG_JS)
                broken_imgs = [i for i in imgs if not i["complete"] or i["naturalWidth"] == 0]
                layout = page.evaluate(LAYOUT_JS)
                orphans = page.evaluate(ORPHAN_JS) if "admin" not in page_path else []
                overflow = layout["scrollWidth"] > layout["innerWidth"] + 1

                key = f"{vp_name}:{page_path}"
                entry = report["pages"].setdefault(page_path, {})
                entry[vp_name] = {
                    "status": resp.status if resp else None,
                    "images_total": len(imgs),
                    "images_broken": broken_imgs,
                    "image_dims": [[i["src"].split("/")[-1], i["naturalWidth"], i["naturalHeight"]] for i in imgs],
                    "horizontal_overflow": overflow,
                    "scrollWidth": layout["scrollWidth"],
                    "innerWidth": layout["innerWidth"],
                    "scrollHeight": layout["scrollHeight"],
                    "title": layout["title"],
                    "h1": layout["h1"].strip(),
                    "orphans": orphans,
                    "console_errors": console_errors,
                    "failed_requests": failed,
                    "word_break": layout["kanjiKeepAll"],
                }
                if broken_imgs:
                    report["problems"].append(f"{key}: broken images {broken_imgs}")
                if overflow:
                    report["problems"].append(f"{key}: horizontal overflow {layout['scrollWidth']}>{layout['innerWidth']}")
                if orphans:
                    report["problems"].append(f"{key}: orphan lines {orphans}")
                if console_errors:
                    report["problems"].append(f"{key}: console errors {console_errors}")
                if failed:
                    report["problems"].append(f"{key}: failed requests {failed}")

                # 지도 iframe 확인 (문의하기)
                map_frame = None
                if page_path == "contact.html":
                    page.evaluate("document.querySelector('.contact-map').scrollIntoView({block:'center'})")
                    page.wait_for_timeout(3500)
                    frames = [f.url for f in page.frames]
                    map_frame = next((u for u in frames if 'google' in u and 'maps' in u), None)
                    entry[vp_name]["map_frame"] = map_frame
                    if not map_frame:
                        report["problems"].append(f"{key}: google maps iframe not loaded")
                    else:
                        page.screenshot(path=str(PREVIEW / f"{vp_name}-contact-map.png"))
                    page.evaluate("window.scrollTo(0, 0)")
                    page.wait_for_timeout(300)

                # screenshots
                if "admin" not in page_path:
                    page.screenshot(path=str(PREVIEW / f"{vp_name}-{name}-hero.png"))
                    page.screenshot(path=str(PREVIEW / f"{vp_name}-{name}.png"), full_page=True)
                else:
                    # Decap CMS (admin/index.html) — CDN 스크립트가 마운트하는 #nc-root 확인
                    page.wait_for_selector("#nc-root", timeout=15000)
                    page.wait_for_timeout(1800)
                    page.screenshot(path=str(PREVIEW / f"{vp_name}-admin.png"), full_page=(vp_name == "desktop"))

                # mobile nav test on home
                if vp_name == "mobile" and page_path == "index.html":
                    page.click(".nav-toggle")
                    page.wait_for_timeout(350)
                    nav_open = page.evaluate("() => ({open: document.body.classList.contains('nav-open'), expanded: document.querySelector('.nav-toggle').getAttribute('aria-expanded'), vis: getComputedStyle(document.getElementById('primary-nav')).visibility})")
                    page.screenshot(path=str(PREVIEW / "mobile-nav-open.png"))
                    entry["mobile_nav"] = nav_open
                    if not (nav_open["open"] and nav_open["vis"] == "visible"):
                        report["problems"].append(f"mobile nav did not open: {nav_open}")
                    page.click(".nav-toggle")
                    page.wait_for_timeout(300)
                    closed = page.evaluate("() => !document.body.classList.contains('nav-open')")
                    entry["mobile_nav"]["closed_ok"] = closed

                ctx.close()

        # navigation click flow on desktop
        ctx = browser.new_context(viewport=VIEWPORTS["desktop"], locale="ko-KR")
        page = ctx.new_page()
        flow = []
        page.goto(f"{base}/index.html", wait_until="load")
        for label, expect in [("해볼락 소개", "about.html"), ("J:IN ArtWorks", "artworks.html"), ("로컬 프로젝트", "local.html"), ("문의하기", "contact.html"), ("홈", "index.html")]:
            page.click(f"#primary-nav a:has-text('{label}')")
            page.wait_for_load_state("load")
            flow.append({"click": label, "url": page.url.split("/")[-1], "ok": page.url.endswith(expect), "h1": page.locator("h1").first.text_content().strip()})
        report["nav_flow"] = flow
        for f in flow:
            if not f["ok"]:
                report["problems"].append(f"nav flow failed: {f}")
        ctx.close()
        browser.close()

    srv.shutdown()
    (PREVIEW / "verification-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")

    print("== VERIFICATION SUMMARY ==")
    for p in PAGES:
        e = report["pages"][p]
        for vp_name in VIEWPORTS:
            d = e.get(vp_name)
            if not d:
                continue
            print(f"{vp_name:7s} {p:18s} http={d['status']} imgs={d['images_total']} broken={len(d['images_broken'])} overflow={d['horizontal_overflow']} orphans={len(d['orphans'])} console={len(d['console_errors'])} failedReq={len(d['failed_requests'])} h={d['scrollHeight']}")
    for f in report.get("nav_flow", []):
        print("nav:", f["click"], "->", f["url"], "ok" if f["ok"] else "FAIL", "|", f["h1"][:30])
    print("PROBLEMS:", len(report["problems"]))
    for pr in report["problems"]:
        print("  -", pr[:500])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
