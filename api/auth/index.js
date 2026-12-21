/**
 * /api/auth — Decap CMS GitHub OAuth 시작점
 *
 * Decap CMS(admin/)가 로그인 팝업으로 여는 주소:
 *   https://www.haebollag.com/api/auth?provider=github&site_id=...&scope=repo
 * GitHub OAuth App의 Authorization callback URL:
 *   https://www.haebollag.com/api/callback
 *
 * 필요한 App Settings (Azure Static Web App > 구성 > 환경 변수):
 *   GITHUB_CLIENT_ID, GITHUB_CLIENT_SECRET
 *
 * state는 서버 비밀값(GITHUB_CLIENT_SECRET)으로 서명한 시각+난수 토큰입니다.
 * Azure Static Web Apps가 함수 응답의 Set-Cookie 헤더를 전달하지 않아 쿠키 대신 서명 검증을 씁니다.
 */
const crypto = require('crypto');

const PUBLIC_ORIGIN = (process.env.PUBLIC_ORIGIN || 'https://www.haebollag.com').replace(/\/+$/, '');
const CALLBACK_URL = `${PUBLIC_ORIGIN}/api/callback`;
const STATE_MAX_AGE_MS = 10 * 60 * 1000; // 10분

function b64url(buf) {
  return Buffer.from(buf).toString('base64').replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

function signState(secret) {
  const ts = Date.now().toString();
  const nonce = crypto.randomBytes(12).toString('hex');
  const sig = b64url(crypto.createHmac('sha256', secret).update(`${ts}.${nonce}`).digest());
  return `${ts}.${nonce}.${sig}`;
}

module.exports = async function (context, req) {
  const clientId = process.env.GITHUB_CLIENT_ID;
  const clientSecret = process.env.GITHUB_CLIENT_SECRET;
  const q = (req && req.query) || {};
  const scope = typeof q.scope === 'string' && q.scope.trim() ? q.scope.trim() : 'repo';

  if (!clientId || !clientSecret) {
    context.res = {
      status: 500,
      headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store' },
      body:
        '<!doctype html><html lang="ko"><meta charset="utf-8"><title>OAuth 설정 필요</title>' +
        '<body style="font-family:sans-serif;padding:32px;line-height:1.7">' +
        '<h1>GitHub OAuth 설정이 필요합니다</h1>' +
        '<p>Azure Static Web App <b>haebollag-website</b>의 환경 변수에 ' +
        '<code>GITHUB_CLIENT_ID</code>와 <code>GITHUB_CLIENT_SECRET</code>을 등록해 주세요.</p>' +
        '</body></html>',
    };
    return;
  }

  const params = new URLSearchParams({
    client_id: clientId,
    redirect_uri: CALLBACK_URL,
    scope,
    state: signState(clientSecret),
    allow_signup: 'false',
  });

  context.res = {
    status: 302,
    headers: {
      Location: `https://github.com/login/oauth/authorize?${params.toString()}`,
      'Cache-Control': 'no-store',
    },
  };
};
