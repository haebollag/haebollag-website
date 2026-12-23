# 해볼락 홈페이지 관리자 (`/admin/`) — Decap CMS

`https://www.haebollag.com/admin/` 에서 **GitHub 계정으로 로그인**해 `data/content.json`(문구·포트폴리오·이미지)을 편집하면, GitHub에 커밋되고 GitHub Actions가 `python3 build.py`로 HTML 5장을 다시 빌드해 자동 배포합니다.

## 구조

| 파일 | 역할 |
|---|---|
| `admin/index.html` | Decap CMS 진입점 (jsDelivr CDN `decap-cms@3.20.0`, 한국어 UI) |
| `admin/config.yml` | Decap CMS 설정 — `data/content.json` 스키마와 1:1 |
| `api/auth/index.js` (+ `function.json`) | `/api/auth` — GitHub OAuth 시작 (GitHub 로그인 화면으로 리다이렉트, `GITHUB_CLIENT_SECRET`으로 서명한 state 발급) |
| `api/callback/index.js` (+ `function.json`) | `/api/callback` — code → access_token 교환 후 Decap CMS 팝업 핸드셰이크(`postMessage`)로 토큰 전달 |
| `staticwebapp.config.json` | Azure SWA 설정 — `platform.apiRuntime: node:20`, `/api/*` 익명 접근, `/admin/*` 캐시 금지 |
| `.github/workflows/azure-static-web-apps-witty-wave-048b82e10.yml` | 푸시마다 `actions/setup-python` → `pip install jinja2` → `python3 build.py` → Azure SWA 배포(API 포함) |

## GitHub OAuth App (조직 `haebollag` 소유)

- 위치: https://github.com/organizations/haebollag/settings/applications → **해볼락 홈페이지 관리자 (haebollag.com)** (`4133091`)
- Homepage URL: `https://www.haebollag.com`
- Authorization callback URL: `https://www.haebollag.com/api/callback`
- Client secrets: 1개 활성 (2026-12-21 생성 · Vault `GITHUB_OAUTH_CLIENT_SECRET`)
- 참고: "Expire user access tokens"는 꺼 둠(Decap CMS가 refresh token 갱신을 하지 않으므로 만료 없는 토큰 사용).

## Azure Static Web App 환경변수

Azure Portal → Static Web App `haebollag-website` → **설정 > 환경 변수(애플리케이션 설정)**:

| 이름 | 값 |
|---|---|
| `GITHUB_CLIENT_ID` | GitHub OAuth App의 Client ID |
| `GITHUB_CLIENT_SECRET` | GitHub OAuth App의 Client Secret |

## 로그인 흐름

1. `/admin/` → **GitHub 로그인** 클릭
2. 팝업이 `/api/auth` → `https://github.com/login/oauth/authorize` 로 이동
3. GitHub가 승인 후 `https://www.haebollag.com/api/callback?code=...&state=...` 로 리다이렉트
4. Functions가 `state` 서명·만료(10분) 확인 → `https://github.com/login/oauth/access_token` 으로 토큰 교환
   (Azure Static Web Apps가 함수 응답의 `Set-Cookie` 헤더를 전달하지 않아, 쿠키 대신 서명 state로 검증합니다.)
5. 콜백 페이지가 `authorizing:github` → `authorization:github:success:{"token":"...","provider":"github"}` 핸드셰이크로 토큰 전달 → Decap CMS 로그인 완료

## 편집 방법

1. `https://www.haebollag.com/admin/` 에서 GitHub 로그인 (저장소 쓰기 권한이 있는 `haebollag` 조직원 계정)
2. **홈페이지 콘텐츠** → **홈페이지 전체 콘텐츠 (data/content.json)** 열기
3. 섹션(상단 메뉴 · 페이지별 제목/설명 · 기본 정보 · 홈 · 해볼락 소개 · J:IN ArtWorks · 디자인·제작 · 로컬 웹앱 · 문의하기)을 고쳐 **Publish(게시)** → GitHub `main`에 `content: 'main' 수정` 커밋
4. Actions가 자동으로 `python3 build.py` 실행 → 약 1~2분 뒤 사이트 반영

> `paragraphs`(본문 문단)는 Decap list 위젯의 단수 `field`를 써서 `["문단1", "문단2"]` 같은 **문자열 배열**로 저장됩니다(템플릿과 호환). 이미지는 `assets/img/`에 업로드되고 `assets/img/...` 경로로 저장됩니다.

## 문제 해결

- **"GitHub 로그인" 팝업이 빈 화면/500**: Azure 환경변수 `GITHUB_CLIENT_ID`·`GITHUB_CLIENT_SECRET` 및 `staticwebapp.config.json`의 `platform.apiRuntime: node:20` 이 배포에 포함됐는지 확인.
- **redirect_uri mismatch**: GitHub OAuth App의 Callback URL이 정확히 `https://www.haebollag.com/api/callback` 인지 확인(주소는 환경변수 `PUBLIC_ORIGIN`으로 바꿀 수 있음, 기본값 `https://www.haebollag.com`).
- **저장 권한 오류**: 로그인한 GitHub 계정이 `haebollag/haebollag-website`에 쓰기 권한(또는 조직 소유 OAuth 승인)이 있어야 합니다.
- **로컬에서 편집 화면만 미리보기**: `python3 -m http.server 8080` 후 `http://127.0.0.1:8080/admin/` — 로그인은 실제 사이트에서만 동작합니다.
