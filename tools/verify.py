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
    'p, h1, h2, h3, h4, .eyebrow, .card__tag, .arrow-link, .btn, .contact-item__value, .feature-card__title, .timeline__title, .expansion-item__title, .portfolio__title, .portfolio__badge, .portfolio__subtitle, .section-title, .band__statement, .band__title, .contact-statement, .source-card__title, .portal-card__title, .app-tile__name, .solve-card__name, .solve-step__text, .trust-card__title, .trust-card__contact'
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
        for label, expect in [("해볼락 소개", "about.html"), ("J:IN ArtWorks", "artworks.html"), ("로컬 앱", "local.html"), ("문의하기", "contact.html"), ("홈", "index.html")]:
            page.click(f"#primary-nav a:has-text('{label}')")
            page.wait_for_load_state("load")
            flow.append({"click": label, "url": page.url.split("/")[-1], "ok": page.url.endswith(expect), "h1": page.locator("h1").first.text_content().strip()})
        report["nav_flow"] = flow
        for f in flow:
            if not f["ok"]:
                report["problems"].append(f"nav flow failed: {f}")
        ctx.close()

        # ── 로컬 앱 대개편 (2026-12-26) 전용 검증: 모바일 390×844 · PC 1280×800 ──
        local = {"viewports": {}, "checks": [], "pass": 0, "fail": 0}

        def lc(name, ok, detail=""):
            local["checks"].append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})
            if ok:
                local["pass"] += 1
            else:
                local["fail"] += 1
                report["problems"].append(f"local_revamp: {name} — {str(detail)[:300]}")

        LOCAL_VPS = {"mobile390": {"width": 390, "height": 844}, "desktop1280": {"width": 1280, "height": 800}}
        LOCAL_JS = r"""
        () => ({
          scrollWidth: document.documentElement.scrollWidth,
          innerWidth: window.innerWidth,
          appTiles: document.querySelectorAll('.app-tile').length,
          solveCards: document.querySelectorAll('.solve-card').length,
          trustCards: document.querySelectorAll('.trust-card').length,
          reportBoxes: document.querySelectorAll('.report-box').length,
          trust3Links: Array.from((document.querySelectorAll('.trust-card')[2] || document).querySelectorAll('a[href]')).map(a => ({href: a.getAttribute('href'), text: a.textContent.trim()})),
          trustContactLinks: Array.from(document.querySelectorAll('#trust a[href]')).filter(a => /^(mailto:|tel:)/.test(a.getAttribute('href'))).map(a => a.getAttribute('href')),
          appGridCols: getComputedStyle(document.querySelector('.app-grid')).gridTemplateColumns.split(' ').length,
          flowDir: getComputedStyle(document.querySelector('.solve-flow')).gridTemplateColumns.split(' ').length,
          icons: Array.from(document.querySelectorAll('.portal-card__icon img, .app-tile__icon img, .solve-card__icon img')).map(i => [i.getAttribute('src'), i.complete, i.naturalWidth]),
          links: Array.from(document.querySelectorAll('a[href]')).map(a => ({href: a.getAttribute('href'), target: a.getAttribute('target'), rel: a.getAttribute('rel') || '', text: a.textContent.trim()})),
          text: document.body.innerText,
          html: document.documentElement.outerHTML
        })
        """
        LOCAL_REQUIRED = [
            "로컬 앱", "흩어진 진안의", "정보를 한곳에",
            "직접 만든 도구도, 허락을 받아 함께 소개하는 도구도 — 진안 생활에 필요한 것들을 하나씩 담아 갑니다.",
            "진안 포털", "jin-an.kr", "진안 포털 (jin-an.kr) 열기",
            "진안 버스·달력·구인·지원사업·현안 따라가기·빠망아 도와줘!",
            "진안 버스", "진안 달력", "진안 구인·지원사업", "진안 현안 따라가기", "빠망아 도와줘!",
            "해볼락 제작", "외부 제작 · 픽앤고",
            "문제", "해결",
            "군내·시외 시간표가 흩어져 있어 언제 오는지 알기 어려움",
            "649개 정류장·185개 노선 시간표를 한곳에 통합",
            "실시간 도착정보는 진안군청 송출 연계를 기다리고 있습니다.",
            "행사·교육·주민참여 일정이 기관마다 흩어져 있어 놓치기 쉬움",
            "6개 기관 일정을 매일 자동 수집하고, 관심 분야만 중복 선택해 보는 월 달력",
            "구인·지원 공고가 곳마다 흩어져 있어 일일이 찾아보기 번거롭고 마감을 놓치기 쉬움",
            "한눈에 모아 보고 D-day 마감순·상시 모집을 구분해 확인",
            "큰 지역 현안이 시간이 지나면 잊혀지고 진행 상황 따라가기가 어려움",
            "시간순 타임라인으로 흐름을 기록하고 팩트·출처 링크·찬반 및 행정 입장을 함께 병기",
            "앱 상단에 진안신문 바로가기 링크를 두었습니다.",
            "면 주민이 빠망카드(기본소득)를 어디서 쓸 수 있는지 알기 막막함",
            "면 단위 가맹점 466곳을 한눈에 찾는 지도",
            "픽앤고 님이 만드신 서비스를, 허락을 받아 연결·소개합니다.",
            "출처·제작자 표기", "자동 수집 + 오류 감시", "누락·오류 제보 환영", "어디서 가져왔는지 함께 적습니다",
            "진안 포털 열기 (jin-an.kr)", "haebollag@gmail.com", "063-433-2882",
        ]
        LOCAL_FORBIDDEN = ["진안읍 사용 불가", "부귀면 90곳", "제보 · 아이디어", "틀린 곳이나 빠진 것이 보이면 알려 주세요"]
        LOCAL_HREFS = ["https://jin-an.kr/", "https://bus.jin-an.kr/", "https://calendar.jin-an.kr/", "https://apply.jin-an.kr/", "https://issue.jin-an.kr/", "https://pay.jin-an.kr/"]
        for vp_name, vp in LOCAL_VPS.items():
            ctx = browser.new_context(viewport=vp, device_scale_factor=1, locale="ko-KR")
            page = ctx.new_page()
            console_errors, failed = [], []
            page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
            page.on("pageerror", lambda e: console_errors.append("pageerror: " + str(e)))
            page.on("requestfailed", lambda r: failed.append(r.url))
            resp = page.goto(f"{base}/local.html", wait_until="load", timeout=45000)
            try:
                page.evaluate("() => document.fonts && document.fonts.ready")
            except Exception:
                pass
            page.wait_for_timeout(600)
            scroll_through(page)
            D = page.evaluate(LOCAL_JS)
            orphans = page.evaluate(ORPHAN_JS)
            local["viewports"][vp_name] = {
                "status": resp.status if resp else None,
                "scrollWidth": D["scrollWidth"], "innerWidth": D["innerWidth"],
                "appTiles": D["appTiles"], "solveCards": D["solveCards"], "trustCards": D["trustCards"],
                "reportBoxes": D["reportBoxes"], "trust3Links": D["trust3Links"], "trustContactLinks": D["trustContactLinks"],
                "appGridCols": D["appGridCols"], "flowDir": D["flowDir"],
                "console_errors": console_errors, "failed_requests": failed, "orphans": orphans,
            }
            lc(f"{vp_name} HTTP 200", resp is not None and resp.status == 200, resp.status if resp else None)
            lc(f"{vp_name} 가로 넘침 0px", D["scrollWidth"] <= D["innerWidth"] + 1, f"{D['scrollWidth']} vs {D['innerWidth']}")
            lc(f"{vp_name} 콘솔 오류 0건", not console_errors, console_errors)
            lc(f"{vp_name} 실패 요청 0건", not failed, failed)
            lc(f"{vp_name} 고아 줄 0건", not orphans, orphans)
            icons_bad = [i for i in D["icons"] if not i[1] or i[2] == 0]
            lc(f"{vp_name} 클레이 아이콘 11개 정상 로드", len(D["icons"]) == 11 and not icons_bad, f"{len(D['icons'])}개, 불량 {icons_bad}")
            lc(f"{vp_name} 앱 바로가기 카드 5개", D["appTiles"] == 5, D["appTiles"])
            lc(f"{vp_name} 문제 → 해결 카드 5개", D["solveCards"] == 5, D["solveCards"])
            lc(f"{vp_name} 신뢰 원칙 카드 3개", D["trustCards"] == 3, D["trustCards"])
            lc(f"{vp_name} 중복 제보 박스(.report-box) 삭제됨", D["reportBoxes"] == 0, D["reportBoxes"])
            t3 = {(l["href"], l["text"]) for l in D["trust3Links"]}
            lc(f"{vp_name} 03 카드에 이메일 링크(mailto:haebollag@gmail.com)", ("mailto:haebollag@gmail.com", "haebollag@gmail.com") in t3, D["trust3Links"])
            lc(f"{vp_name} 03 카드에 전화 링크(tel:0634332882 · 063-433-2882)", ("tel:0634332882", "063-433-2882") in t3, D["trust3Links"])
            lc(f"{vp_name} 03 카드 밖에는 제보 연락처 링크 없음", sorted(D["trustContactLinks"]) == ["mailto:haebollag@gmail.com", "tel:0634332882"], D["trustContactLinks"])
            expect_cols = 2 if vp_name == "mobile390" else 5
            lc(f"{vp_name} 앱 그리드 {expect_cols}열", D["appGridCols"] == expect_cols, D["appGridCols"])
            expect_flow = 1 if vp_name == "mobile390" else 3
            lc(f"{vp_name} 문제 → 해결 도식 방향 {'세로' if expect_flow == 1 else '가로'}", D["flowDir"] == expect_flow, D["flowDir"])
            ext = [l for l in D["links"] if l["href"].startswith("http")]
            bad_links = [l for l in ext if l["target"] != "_blank" or "noopener" not in l["rel"].split()]
            lc(f"{vp_name} 외부 링크 {len(ext)}개 모두 target=_blank + rel=noopener", len(ext) >= 13 and not bad_links, bad_links[:3])
            for href in LOCAL_HREFS:
                n = sum(1 for l in D["links"] if l["href"] == href)
                expect_min = 3 if href == "https://jin-an.kr/" else 2
                lc(f"{vp_name} 링크 {href} {expect_min}개 이상", n >= expect_min, f"{n}개")
            for bad_txt in LOCAL_FORBIDDEN:
                lc(f"{vp_name} 금지 문구 없음: {bad_txt}", bad_txt not in D["text"] and bad_txt not in D["html"], "발견!")
            missing = [t for t in LOCAL_REQUIRED if t not in D["text"]]
            lc(f"{vp_name} 확정 문구 {len(LOCAL_REQUIRED)}종 모두 표시", not missing, missing[:4])
            # 스크린샷 (요소 단위 · 스티키 헤더 가리지 않게 헤더 숨김 처리)
            page.evaluate("() => { const h = document.getElementById('site-header'); if (h) h.style.visibility = 'hidden'; }")
            page.locator("#solve").screenshot(path=str(PREVIEW / f"{vp_name}-local-solve.png"))
            page.locator("#trust").screenshot(path=str(PREVIEW / f"{vp_name}-local-trust.png"))
            page.evaluate("() => { const h = document.getElementById('site-header'); if (h) h.style.visibility = ''; }")
            ctx.close()

        report["local_revamp"] = local
        print(f"LOCAL REVAMP: {local['pass']} PASS / {local['fail']} FAIL")
        for c in local["checks"]:
            if not c["ok"]:
                print("  FAIL", c["name"], "|", c["detail"])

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
    lr = report.get("local_revamp")
    if lr:
        print(f"LOCAL REVAMP: {lr['pass']} PASS / {lr['fail']} FAIL")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
