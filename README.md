# 해볼락(haebollag.com) 새 홈페이지

Google Sites로 운영 중인 `haebollag.com`을 **GitHub + Azure Static Web App**(무료 플랜) 정적 호스팅으로 옮기는 **새 홈페이지**입니다.
기존 사이트의 문구·이미지·구성을 옮기고, 디자인·줄바꿈·공유 미리보기(OG)를 새로 잡았습니다.

- 저장소: https://github.com/haebollag/haebollag-website (Public · `main`)
- 라이브(임시 주소): https://witty-wave-048b82e10.4.azurestaticapps.net/
- 배포: `main`에 푸시하면 GitHub Actions(`.github/workflows/azure-static-web-apps-witty-wave-048b82e10.yml`)가 Azure Static Web App `haebollag-website`(리소스 그룹 `haebollag-website-rg` · Free · centralus)에 자동 배포합니다.
- 도메인: `haebollag.com` / `www.haebollag.com` 연결은 아직 하지 않았습니다(Squarespace DNS 유지).

> `preview/`(검증 스크린샷·리포트)와 `reference/`(기존 Google Sites 대조 스냅샷)는 `.gitignore`로 저장소에서 제외한 로컬 보관 폴더입니다.

## 폴더 구조

```
haebollag-website/
├── index.html            홈
├── about.html            해볼락 소개
├── artworks.html         J:IN ArtWorks (보드게임 7종 + 3D·그림지도·굿즈 5종)
├── local.html            로컬 프로젝트 · 진안 버스
├── contact.html          문의하기 (연락처 + 지도)
├── build.py              data/content.json + src/templates → HTML 빌드 (Jinja2)
├── data/
│   └── content.json      모든 문구·포트폴리오·이미지 경로 (관리자 화면이 편집하는 원본)
├── src/templates/        base.html + 페이지별 템플릿
├── assets/
│   ├── css/style.css     공통 스타일 (한지 미색 · 딥 포레스트 그린 · 골드)
│   ├── js/main.js        모바일 메뉴 · 스크롤 상태 · 등장 모션
│   ├── favicon.svg
│   └── img/              기존 사이트 이미지 21종(webp 변환) + 로고·OG·파비콘
├── admin/
│   ├── index.html        팀원용 간단 수정 화면 (content.json 편집 → JSON 내려받기)
│   ├── config.yml        Decap CMS 설정 (저장소 연결 후 /admin/에서 사용)
│   └── README.md         관리자 화면 · Decap 전환 절차
├── tools/verify.py       로컬 서버 + Playwright 검증/스크린샷 스크립트
├── .github/workflows/    Azure Static Web Apps 자동 배포 워크플로 (Azure 포털이 추가)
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

1. `python3 -m http.server 8080` 실행 후 `http://127.0.0.1:8080/admin/` 열기
2. 섹션 선택 → 문구/이미지 경로 수정 → **JSON 내려받기**
3. 내려받은 `content.json`으로 `data/content.json` 덮어쓰기
4. `python3 build.py` 실행 (Jinja2 필요: `pip install jinja2`)

빌드 결과는 저장소 루트의 `index.html` · `about.html` · `artworks.html` · `local.html` · `contact.html` 입니다.
`data/content.json`이 단일 원본이므로, GitHub Actions에서 푸시마다 `python3 build.py`를 돌리면 Decap CMS 편집만으로 사이트가 갱신됩니다. (아직 미구성 — 아래 '남은 일' 참고)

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

## 디자인 메모

- **톤**: 한지 미색 `#FAF7EF` · 딥 포레스트 그린 `#1E5631` · 따뜻한 골드 `#B58B4C` (진안 버스 앱의 한지/숲 톤과 연결)
- **타이포**: 전체 `Paperlogy`(페이퍼로지) 통일 — 본문 400, 리드·버튼·라벨 600, 제목 700–800, 제목·리드 자간 `-0.02em` (`assets/css/style.css` 상단 `@font-face`, jsDelivr CDN 5개 굵기; 웹폰트 실패 시 Pretendard → 시스템 한글 폰트로 폴백)
- **한글 줄바꿈**: `html, body { word-break: keep-all; overflow-wrap: break-word; }` 전역 적용, 제목류에는 `text-wrap: balance`로 줄 길이 균형
- **간격**: 섹션 간격 `clamp(64px, 8.5vw, 116px)`로 넉넉하게, 카드 이미지↔제목은 14px로 쫀쫀하게 통일
- **OG/파비콘**: 모든 페이지에 `og:title` · `og:description` · `og:image`(1200×630 `assets/img/og-cover.png`) · `twitter:card` · canonical, 파비콘 SVG/PNG, 애플 터치 아이콘

## 원본 콘텐츠 출처

- 문구: 2026-12-20 기준 라이브 `haebollag.com` 5개 페이지 전체(스냅샷은 `reference/live-2026-12-20/`). 모든 문장을 그대로 옮겼으며 임의 창작 문구는 없습니다.
- 이미지 21종:
  - 홈 2종: J:IN ArtWorks 아이들 사진(기존 라이브 이미지 1280×919) / 진안 버스 4컷(2026-12-21 현재 라이브 진안 버스 앱 화면 4장을 다시 캡처해 1280×736 webp로 재구성)
  - 소개 3종: 사업 발굴·도전의 기회·지속 가능한 운영 아이콘(라이브 이미지에서 배경 투명 처리)
  - 아트웍스 12종: `downloads/jinartworks/`의 원본 제품 사진(기존 Google Sites에 올라간 사진과 동일, 웹용 webp로 축소)
  - 로컬 4종: `bus-shot-1.png`·`bus-shot-2.png`·`bus-shot-4.png`(390×390, 기존 라이브 이미지) + `bus-shot-3.webp`(2026-12-21 라이브 앱 첫 화면 780×780 캡처)
- 주소: 브리프에 적힌 대로 **전북특별자치도 진안군 진안읍 진무로 1085, 2층 201호**로 푸터·문의하기에 통일했습니다. (기존 라이브 표기는 `전북특별자치도 진안군 진무로 1085, 201호`)
- 진안 버스 링크: `https://jolly-plant-05e926610.8.azurestaticapps.net/`

## 남은 일 · 확인이 필요한 점

1. **진안 버스 '우리 동네' 문구·스크린샷 — 2026-12-21 최신화 완료**: 3번째 기능 카드를 `어르신 ‘큰 글씨’ · 즐겨찾기 첫 화면`(큰 글씨 모드 · 자주 찾는 정류장·구간 즐겨찾기 · 🗺️ 지도 보기 토글)으로 바꾸고, 스크린샷(`bus-shot-3.webp`)과 홈 4컷(`home-jinanbus.webp`), `local.why` 문단도 현재 라이브 앱 기준으로 고쳤습니다.
2. **산림문화페스티벌 3D 퍼즐 사진**: 기존 사이트와 동일하게 대체 이미지(카달로그 3D 프린트 사진)가 들어 있습니다. 사용자가 직접 교체하기로 한 항목입니다.
3. **도메인 연결**: Azure Static Web App 사용자 지정 도메인에 `www.haebollag.com`(및 `haebollag.com`)을 추가하고 Squarespace DNS(CNAME 등)를 바꾸면 됩니다. 아직 Squarespace DNS는 건드리지 않았습니다.
4. **/admin/ Decap CMS 전환**: `admin/config.yml`의 `backend.repo`는 `haebollag/haebollag-website`로 맞춰 두었습니다. 남은 일은 GitHub OAuth 중계 설정(`base_url`)과 `admin/index.html`을 Decap CMS 진입점으로 교체, 그리고 `data/content.json` 저장 시 `build.py`가 HTML을 다시 빌드하도록 Actions 단계 추가입니다.
5. **자동 빌드**: 현재는 로컬에서 `python3 build.py` 후 HTML 5장을 커밋해 푸시하는 방식입니다(워크플로 `output_location: "."`로 정적 파일 그대로 배포).
