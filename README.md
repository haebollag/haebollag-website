# 해볼락(haebollag.com) 새 홈페이지

Google Sites로 운영 중인 `haebollag.com`을 **GitHub + Azure Static Web App**(무료 플랜) 정적 호스팅으로 옮기는 **새 홈페이지**입니다.
기존 사이트의 문구·이미지·구성을 옮기고, 디자인·줄바꿈·공유 미리보기(OG)를 새로 잡았습니다.

- 저장소: https://github.com/haebollag/haebollag-website (Public · `main`)
- 라이브: **https://www.haebollag.com** (`haebollag.com`은 Squarespace 포워딩으로 www로 301) · 기본 주소 https://witty-wave-048b82e10.4.azurestaticapps.net/
- 배포: `main`에 푸시하면 GitHub Actions(`.github/workflows/azure-static-web-apps-witty-wave-048b82e10.yml`)가 `actions/setup-python` → `pip install jinja2` → `python3 build.py` 로 HTML을 빌드한 뒤 Azure Static Web App `haebollag-website`(리소스 그룹 `haebollag-website-rg` · Free · centralus)에 API(`api/`)와 함께 자동 배포합니다.
- 콘텐츠 관리: **https://www.haebollag.com/admin/** — Decap CMS + GitHub OAuth(Azure SWA 관리형 함수 `/api/auth`·`/api/callback`). 자세한 내용은 `admin/README.md`.

> `preview/`(검증 스크린샷·리포트)와 `reference/`(기존 Google Sites 대조 스냅샷)는 `.gitignore`로 저장소에서 제외한 로컬 보관 폴더입니다.

## 폴더 구조

```
haebollag-website/
├── index.html            홈
├── about.html            해볼락 소개
├── artworks.html         J:IN ArtWorks (보드게임 7종 + 3D·그림지도·굿즈 5종)
├── local.html            로컬 앱 · 진안 버스 · 빠망아 도와줘!
├── contact.html          문의하기 (연락처 + 지도)
├── build.py              data/content.json + src/templates → HTML 빌드 (Jinja2)
├── data/
│   └── content.json      모든 문구·포트폴리오·이미지 경로 (관리자 화면이 편집하는 원본)
├── src/templates/        base.html + 페이지별 템플릿
├── assets/
│   ├── css/style.css     공통 스타일 (한지 미색 · 딥 포레스트 그린 · 골드)
│   ├── js/main.js        모바일 메뉴 · 스크롤 상태 · 등장 모션
│   ├── favicon.png       주사위 로고 파비콘(64×64)
│   └── img/              포트폴리오·로컬 화면(webp) + logo-cube.webp·hero-visual.webp·OG·파비콘
├── admin/
│   ├── index.html        Decap CMS 진입점 (jsDelivr CDN decap-cms@3.20.0 · 한국어 UI)
│   ├── config.yml        Decap CMS 설정 (data/content.json 스키마와 1:1 · GitHub backend + /api/auth)
│   └── README.md         관리자 화면 · OAuth · 편집 방법
├── api/                  Azure Static Web Apps 관리형 Functions (Node 20 · v3 function.json)
│   ├── auth/             GET /api/auth — GitHub OAuth 시작 (서명 state)
│   ├── callback/         GET /api/callback — 토큰 교환 → Decap CMS postMessage 핸드셰이크
│   ├── host.json · package.json
├── staticwebapp.config.json  platform.apiRuntime node:20 · /api/* 익명 · /admin/* 캐시 금지
├── tools/verify.py       로컬 서버 + Playwright 검증/스크린샷 스크립트
├── .github/workflows/    Azure Static Web Apps 자동 배포 워크플로 (build.py 단계 포함)
├── preview/              (로컬 전용·git 제외) 검증 스크린샷(데스크톱 1440·모바일 390) + verification-report.json + live-2026-12-21/ 라이브 검증
└── reference/            (로컬 전용·git 제외) 원본 대조용 기존 haebollag.com HTML 스냅샷 + 이미지 URL manifest
```

## 로컬에서 보기

```bash
cd haebollag-website
python3 -m http.server 8080
# 브라우저에서 http://127.0.0.1:8080/  (관리자: /admin/)
```

## 문구·포트폴리오 수정

1. **https://www.haebollag.com/admin/** 에서 GitHub 로그인 → **홈페이지 콘텐츠** 편집 → **Publish**
2. GitHub `main`에 `data/content.json` 커밋 → GitHub Actions가 `python3 build.py` 실행 → 자동 배포(약 1~2분)
3. 이미지는 `assets/img/`에 업로드되고 `assets/img/...` 경로로 저장됩니다.

로컬에서 직접 고칠 때는 `data/content.json` 수정 후 `python3 build.py` (Jinja2 필요: `pip install jinja2`).
빌드 결과는 저장소 루트의 `index.html` · `about.html` · `artworks.html` · `local.html` · `contact.html` 이며, `data/content.json`이 단일 원본입니다.

## 검증

```bash
pip install playwright && python3 -m playwright install chromium   # 최초 1회
python3 tools/verify.py
```

- 로컬 정적 서버를 스크립트가 직접 띄우고 검증이 끝나면 즉시 종료합니다.
- 데스크톱 1440×900 / 모바일 390×844에서 5개 페이지 + 관리자 화면을 확인합니다.
- 항목: 이미지 로드(`naturalWidth>0`), 한글 한 글자 떨어짐(고아 줄) 0건, 가로 넘침 0, 콘솔 오류/실패 요청 0, 모바일 햄버거 메뉴 열기·닫기, 내비게이션 5개 링크 이동, 문의하기 지도 iframe 로드.
- 결과: `preview/verification-report.json` · 스크린샷 `preview/{desktop,mobile}-*.png`

### 최근 검증 결과 (2026-12-21, 시안)
- 5개 페이지 + 관리자, 데스크톱·모바일 모두 **broken image 0 / orphan 0 / overflow 0 / console error 0 / failed request 0**
- 이미지: 홈 2 · 소개 3 · 아트웍스 12 · 로컬 4 (총 21종 로드 확인) + 문의하기 Google 지도 iframe 로드 확인
- 모바일 메뉴 열림(`aria-expanded=true`) · 닫힘 정상, 상단 내비게이션 5개 페이지 이동 정상
- 2026-12-21: 전체 `Paperlogy` 폰트 적용 후 재검증 — 5개 페이지 모바일(390×844)·데스크톱(1280×800) 모두 **broken image 0 / orphan 0 / overflow 0 / console error 0 / failed request 0**, Paperlogy 5개 굵기 모두 로드 확인. 스크린샷 `preview/paperlogy-{mobile,desktop}-*.png`
- 2026-12-21 (라이브 https://witty-wave-048b82e10.4.azurestaticapps.net/) — 5개 페이지 + `/admin/` 데스크톱(1440×900)·모바일(390×844) 모두 HTTP 200 · broken image 0 · overflow 0 · console error 0 · failed request 0 · Paperlogy 5굵기 로드 확인. 결과 `preview/live-2026-12-21/verify-results.json`, 스크린샷 `preview/live-2026-12-21/`
- 2026-12-21: `local.html` 3번째 기능 카드·홈 진안 버스 4컷을 현재 라이브 앱(3D 클레이 히어로 · 시간대 인사 · `큰 글씨` · `🗺️ 지도 보기` · `자주 찾는 정류장`) 기준으로 최신화.
- 2026-12-21: `J:IN ArtWorks` 포트폴리오를 **의뢰 제작 보드게임**(한 배를 탔다·나비의 숲) / **자체 제작·판매 보드게임**(포포팡·뾱뾱이 탐험대·진안, 어디까지 가봤니?·마이산이 아니야!·J's 여행 크리에이터스) / **3D 제품 · 그림지도 · 굿즈** 3개 섹션으로 재편성. 섹션별 구분 배지·부제(`badge`·`subtitle`, `/admin/` 스키마에 선택 필드로 추가) 반영 후 `tools/verify.py`: 5개 페이지+관리자 모두 **broken 0 / orphan 0 / overflow 0 / console 0 / failedReq 0** (`PROBLEMS 0`).
- 2026-12-23: `로컬 앱` 개편 — 히어로 서비스 카드 2개(진안 버스 · 빠망아 도와줘!), 빠망아 도와줘!(외부 제작 · 픽앤고) 섹션, 진안 버스 최신 라이브 캡처(`bus-shot-{1..4}`·`home-jinanbus`) 교체, `/admin/` 스키마·`content.json` 갱신 후 로컬 검증 6개 페이지 × 모바일(390×844)·PC(1280×800) **broken 0 / overflow 0 / console 0 / failedReq 0**.
- 2026-12-23 (로컬 앱 v2): 본문 섹션 순서를 **진안 버스 먼저 → 빠망아 도와줘! 나중**으로 재배치(`#pay` 섹션을 페이지 마지막으로, `section--pay` 상단 구분선 추가), `빠망아 도와줘!`에 `왜 필요한가요?`(문제 → 솔루션) `intro-grid`와 `/admin/` `local.pay.why` 스키마 추가, 출처 문구를 원 서비스(ppamang.netlify.app) 기준으로 보완(카카오 지도 참고 문구), `부귀면 90곳을 비롯해` 표현 제거. 로컬 검증 6개 페이지 × 모바일·PC **broken 0 / orphan 0 / overflow 0 / console 0 / failedReq 0**.
- 2026-12-21 (이전 개편): 주사위 로고(`assets/img/logo-cube.webp`)+파비콘, 홈 히어로 3D 오브제(`hero-visual.webp`)+`로컬 프로젝트` 버튼, `local.html` 전면 재구성(390×844@2x 새 스크린샷 4컷 `bus-shot-{1..4}.webp`·`home-jinanbus.webp`), `/admin/` Decap CMS+OAuth+자동 빌드 후 로컬 `tools/verify.py`: 5개 페이지+Decap 관리자 모두 **broken 0 / orphan 0 / overflow 0 / console 0 / failedReq 0**.

## 디자인 메모

- **톤**: 한지 미색 `#FAF7EF` · 딥 포레스트 그린 `#1E5631` · 따뜻한 골드 `#B58B4C` (진안 버스 앱의 한지/숲 톤과 연결)
- **타이포**: 전체 `Paperlogy`(페이퍼로지) 통일 — 본문 400, 리드·버튼·라벨 600, 제목 700–800, 제목·리드 자간 `-0.02em` (`assets/css/style.css` 상단 `@font-face`, jsDelivr CDN 5개 굵기; 웹폰트 실패 시 Pretendard → 시스템 한글 폰트로 폴백)
- **한글 줄바꿈**: `html, body { word-break: keep-all; overflow-wrap: break-word; }` 전역 적용, 제목류에는 `text-wrap: balance`로 줄 길이 균형
- **간격**: 섹션 간격 `clamp(64px, 8.5vw, 116px)`로 넉넉하게, 카드 이미지↔제목은 14px로 쫀쫀하게 통일
- **로고/파비콘**: 정식 주사위 로고(2026-12-21 `해볼락 로고3` jpg)를 흰 배경 투명화해 `assets/img/logo-cube.webp`(512²)로 헤더·푸터에, 같은 로고로 `assets/favicon.png`·`assets/img/favicon-32.png`·`favicon-192.png`·`apple-touch-icon.png`를 생성. 푸터의 어두운 배경에서는 한지색 둥근 타일 위에 표시.
- **홈 히어로**: 우측 임시 SVG 장식을 빼고 미니멀 3D 오브제(`downloads/haebollag-hero-4.png` → 배경 투명화 `assets/img/hero-visual.webp` 1000×720)를 데스크톱 2단/모바일 세로 배치로 넣었고, 버튼은 `해볼락 소개`·`J:IN ArtWorks`·`디자인·제작`·`로컬 앱` 4개.
- **OG/파비콘**: 모든 페이지에 `og:title` · `og:description` · `og:image`(1200×630 `assets/img/og-cover.png`) · `twitter:card` · canonical, 파비콘 PNG, 애플 터치 아이콘

## 원본 콘텐츠 출처

- 문구: 2026-12-20 기준 라이브 `haebollag.com` 5개 페이지 전체(스냅샷은 `reference/live-2026-12-20/`). 모든 문장을 그대로 옮겼으며 임의 창작 문구는 없습니다.
- 이미지 21종:
  - 홈 2종: J:IN ArtWorks 아이들 사진(기존 라이브 이미지 1280×919) / 진안 버스 4컷(2026-12-21 현재 라이브 진안 버스 앱 화면 4장을 다시 캡처해 1280×736 webp로 재구성)
  - 소개 3종: 사업 발굴·도전의 기회·지속 가능한 운영 아이콘(라이브 이미지에서 배경 투명 처리)
  - 아트웍스 12종: `downloads/jinartworks/`의 원본 제품 사진(기존 Google Sites에 올라간 사진과 동일, 웹용 webp로 축소)
  - 로컬 4종(2026-12-21 다시 촬영 · 390×844@2x = 780×1688): `bus-shot-1.webp`(출발·도착 우선 한지 홈) · `bus-shot-2.webp`(약국 장소검색 → 가장 가까운 정류장·도보 거리) · `bus-shot-3.webp`(진안터미널→동향면사무소 경유지 배지·통합 시간표) · `bus-shot-4.webp`(큰 글씨 모드). 홈 4컷 `home-jinanbus.webp`도 같은 4장으로 재구성.
- 주소: 브리프에 적힌 대로 **전북특별자치도 진안군 진안읍 진무로 1085, 2층 201호**로 푸터·문의하기에 통일했습니다. (기존 라이브 표기는 `전북특별자치도 진안군 진무로 1085, 201호`)
- 진안 버스 링크: `https://bus.jin-an.kr/`

## 남은 일 · 확인이 필요한 점

1. **로컬 앱 페이지 — 2026-12-23 개편**: `로컬 프로젝트`를 `로컬 앱`으로 바꾸고(URL `local.html` 유지), 히어로에 서비스 바로가기 카드 2개(진안 버스 · 빠망아 도와줘!)와 **빠망아 도와줘!(외부 제작 · 픽앤고)** 소개 섹션(`pay-shot-1.webp`·`pay-shot-2.webp`)을 추가했습니다. 진안 버스는 2026-12-23 라이브 화면(큰 3D 클레이 히어로 홈·약국 검색·1줄 압축 결과·큰 글씨)으로 `bus-shot-{1..4}.webp`·`home-jinanbus.webp`를 교체했습니다.
2. **산림문화페스티벌 3D 퍼즐 사진**: 기존 사이트와 동일하게 대체 이미지(카달로그 3D 프린트 사진)가 들어 있습니다. 사용자가 직접 교체하기로 한 항목입니다.
3. **도메인 연결 완료**: `www.haebollag.com`을 Azure SWA 사용자 지정 도메인으로 연결(Squarespace CNAME 교체)했고, `haebollag.com`은 기존 Squarespace 포워딩(301 → www)을 유지합니다.
4. **/admin/ Decap CMS — 완료**: Decap CMS 진입점(`admin/index.html`), 스키마(`nav`·`pages`·`local.stats`·`local.sources` 포함), GitHub OAuth App(`haebollag` 조직 · callback `/api/callback`), Azure SWA 환경변수(`GITHUB_CLIENT_ID`·`GITHUB_CLIENT_SECRET`), Actions `build.py` 자동 빌드 단계까지 연결했습니다. 자세한 절차는 `admin/README.md`.
5. (선택) 홈 히어로 우측 이미지는 2026-12-21 사용자가 고른 2번 시안(`downloads/haebollag-hero-4.png`)으로 반영했습니다.
