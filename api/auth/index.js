/**
 * /api/auth — Decap CMS GitHub OAuth 시작점
 *
 * Decap CMS(admin/)가 로그인 팝업으로 여는 주소:
 *   https://www.haebollag.com/api/auth?provider=github&site_id=...&scope=repo
 * GitHub OAuth App의 Authorization callback URL:
 *   https://www.haebollag.com/api/callback
 *
 * 필요한 App Settings (Azure Static Web App > 구성 > 애플리케이션 설정):
 *   GITHUB_CLIENT_ID, GITHUB_CLIENT_SECRET
 */
const crypto = require('crypto');

const PUBLIC_ORIGIN = (process.env.PUBLIC_ORIGIN || 'https://www.haebollag.com').replace(/\/+$/, '');
const CALLBACK_URL = `${PUBLIC_ORIGIN}/api/callback`;

module.exports = async function (context, req) {
  const clientId = process.env.GITHUB_CLIENT_ID;
  const q = (req && req.query) || {};
  const scope = typeof q.scope === 'string' && q.scope.trim() ? q.scope.trim() : 'repo';

  if (!clientId) {
    context.res = {
      status: 500,
      headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store' },
      body:
        '<!doctype html><html lang="ko"><meta charset="utf-8"><title>OAuth 설정 필요</title>' +
        '<body style="font-family:sans-serif;padding:32px;line-height:1.7">' +
        '<h1>GitHub OAuth 설정이 필요합니다</h1>' +
        '<p>Azure Static Web App <b>haebollag-website</b>의 애플리케이션 설정에 ' +
        '<code>GITHUB_CLIENT_ID</code>와 <code>GITHUB_CLIENT_SECRET</code>을 등록해 주세요.</p>' +
        '</body></html>',
    };
    return;
  }

  const state = crypto.randomBytes(16).toString('hex');
  const params = new URLSearchParams({
    client_id: clientId,
    redirect_uri: CALLBACK_URL,
    scope,
    state,
    allow_signup: 'false',
  });

  context.res = {
    status: 302,
    headers: {
      Location: `https://github.com/login/oauth/authorize?${params.toString()}`,
      'Cache-Control': 'no-store',
    },
    // Azure Functions(Node v3)은 headers의 Set-Cookie 대신 cookies 배열로 쿠키를 내보냅니다.
    // (Static Web Apps 프록시는 SameSite 속성이 붙은 Set-Cookie를 떨어뜨리므로 생략 → 브라우저 기본 Lax)
    cookies: [
      {
        name: 'haebollag_oauth_state',
        value: state,
        path: '/api/callback',
        maxAge: 600,
        httpOnly: true,
        secure: true,
      },
    ],
  };
};
