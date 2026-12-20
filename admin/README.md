# 해볼락 홈페이지 관리자 화면 (`/admin/`)

## 지금(시안 단계) — `admin/index.html`
- `../data/content.json` 을 불러와 **문구·포트폴리오·이미지 경로를 화면에서 고치고 `content.json` 으로 내려받을 수 있는 로컬 편집 화면**입니다.
- 내려받은 `content.json` 을 저장소의 `data/content.json` 에 덮어쓰고 `python3 build.py` 를 실행하면 사이트 HTML에 반영됩니다.
- 로컬 서버로 열어야 JSON을 불러옵니다. 예:
  ```bash
  cd haebollag-website
  python3 -m http.server 8080
  # 브라우저에서 http://127.0.0.1:8080/admin/ 열기
  ```

## GitHub 저장소를 만든 뒤 — Decap CMS로 전환
1. 저장소 `haebollag/haebollag-website` 에 올렸고, `admin/config.yml` 의 `backend.repo` 도 실제 저장소 이름으로 맞춰 두었습니다.
2. 남은 일: GitHub OAuth 중계 설정(Decap CMS 문서 기준: Netlify OAuth 앱 또는 자체 OAuth 서버 → `backend.base_url`).
3. `admin/index.html` 을 아래 두 줄로 교체하면 `/admin/` 이 Decap CMS 편집 화면이 됩니다.
   ```html
   <!doctype html>
   <html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
   <title>해볼락 홈페이지 관리자</title></head>
   <body><script src="https://unpkg.com/decap-cms@^3.0.0/dist/decap-cms.js"></script></body></html>
   ```
5. Decap CMS에서 저장(커밋)하면 저장소의 `data/content.json` 이 바뀝니다. 이때 HTML도 다시 빌드되도록 GitHub Actions 에서 `python3 build.py` 를 실행하는 단계를 추가합니다.

> 지금 `/admin/` 은 저장소 연결 전 로컬 편집 화면(시안) 그대로이며, Decap CMS 전환·OAuth 설정은 아직 하지 않았습니다.
