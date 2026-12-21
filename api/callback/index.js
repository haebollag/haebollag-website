/**
 * /api/callback — GitHub OAuth 콜백 → Decap CMS 로그인 팝업으로 토큰 전달
 *
 * 1) GitHub가 보낸 code/state를 확인하고 (state = auth에서 서명한 시각+난수 토큰)
 * 2) code를 access_token으로 교환한 뒤
 * 3) Decap CMS가 기대하는 postMessage 핸드셰이크로 결과를 돌려줍니다.
 *    팝업: opener로 "authorizing:github" 전송 → opener가 같은 문자열을 되돌려 보내면
 *          "authorization:github:success:{...}" 또는 ":error:{...}" 전송
 *    (decap-cms-lib-auth netlify-auth.js handshakeCallback / authorizeCallback 참고)
 */
const crypto = require('crypto');

const PUBLIC_ORIGIN = (process.env.PUBLIC_ORIGIN || 'https://www.haebollag.com').replace(/\/+$/, '');
const CALLBACK_URL = `${PUBLIC_ORIGIN}/api/callback`;
const STATE_MAX_AGE_MS = 10 * 60 * 1000; // 10분

function b64url(buf) {
  return Buffer.from(buf).toString('base64').replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}

/** auth에서 만든 state(ts.nonce.sig) 검증: 서명 일치 + 10분 이내 */
function verifyState(state, secret) {
  if (!state || typeof state !== 'string') return false;
  const parts = state.split('.');
  if (parts.length !== 3) return false;
  const ts = parts[0];
  const nonce = parts[1];
  const sig = parts[2];
  if (!/^\d{10,}$/.test(ts) || !/^[0-9a-f]{16,}$/.test(nonce)) return false;
  const age = Math.abs(Date.now() - Number(ts));
  if (!isFinite(age) || age > STATE_MAX_AGE_MS) return false;
  const expected = b64url(crypto.createHmac('sha256', secret).update(`${ts}.${nonce}`).digest());
  const a = Buffer.from(sig);
  const b = Buffer.from(expected);
  if (a.length !== b.length) return false;
  return crypto.timingSafeEqual(a, b);
}

function page(message) {
  // <script> 안에 안전하게 넣기 위해 < 를 이스케이프
  const payload = JSON.stringify(message).replace(/</g, '\\u003c').replace(/\u2028/g, '\\u2028').replace(/\u2029/g, '\\u2029');
  return (
    '<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="robots" content="noindex,nofollow">' +
    '<title>GitHub 로그인</title></head><body style="font-family:sans-serif;padding:28px;color:#1F2A22">' +
    '<p id="msg">GitHub 로그인을 확인하는 중입니다…</p>' +
    '<script>\n' +
    '  (function () {\n' +
    '    var message = ' + payload + ';\n' +
    '    var opener = window.opener;\n' +
    '    if (!opener) {\n' +
    '      var el = document.getElementById("msg");\n' +
    '      el.textContent = ' + JSON.stringify(message.indexOf(":success:") > 0 ? "로그인이 완료되었습니다. 이 창을 닫고 관리자 화면을 새로고침해 주세요." : "로그인하지 못했습니다. 관리자 화면에서 다시 시도해 주세요.") + ';\n' +
    '      return;\n' +
    '    }\n' +
    '    function onMessage(e) {\n' +
    '      if (e.source !== opener) return;\n' +
    '      if (e.data !== "authorizing:github") return;\n' +
    '      window.removeEventListener("message", onMessage, false);\n' +
    '      opener.postMessage(message, e.origin || "*");\n' +
    '      var t = document.getElementById("msg");\n' +
    '      if (t) t.textContent = message.indexOf(":success:") > 0 ? "로그인이 완료되었습니다. 잠시 후 창이 닫힙니다." : "로그인에 실패했습니다.";\n' +
    '      setTimeout(function () { try { window.close(); } catch (err) {} }, 600);\n' +
    '    }\n' +
    '    window.addEventListener("message", onMessage, false);\n' +
    '    opener.postMessage("authorizing:github", "*");\n' +
    '  })();\n' +
    '</script></body></html>'
  );
}

module.exports = async function (context, req) {
  const q = (req && req.query) || {};
  const code = typeof q.code === 'string' ? q.code : '';
  const state = typeof q.state === 'string' ? q.state : '';
  const oauthError = typeof q.error === 'string' ? q.error : '';

  const clientId = process.env.GITHUB_CLIENT_ID;
  const clientSecret = process.env.GITHUB_CLIENT_SECRET;

  let status = 'error';
  let content = { message: '로그인에 실패했습니다.' };

  if (oauthError) {
    content = { message: q.error_description || oauthError };
  } else if (!clientId || !clientSecret) {
    content = { message: 'GITHUB_CLIENT_ID / GITHUB_CLIENT_SECRET 환경변수가 설정되지 않았습니다.' };
  } else if (!code) {
    content = { message: '인증 코드가 없습니다.' };
  } else if (!verifyState(state, clientSecret)) {
    content = { message: '로그인 상태 확인(state)에 실패했습니다. 관리자 화면에서 다시 시도해 주세요.' };
  } else {
    try {
      const res = await fetch('https://github.com/login/oauth/access_token', {
        method: 'POST',
        headers: {
          Accept: 'application/json',
          'Content-Type': 'application/json',
          'User-Agent': 'haebollag-cms-oauth',
        },
        body: JSON.stringify({
          client_id: clientId,
          client_secret: clientSecret,
          code,
          redirect_uri: CALLBACK_URL,
        }),
      });
      const data = await res.json().catch(function () { return {}; });
      if (res.ok && data && typeof data.access_token === 'string' && data.access_token) {
        status = 'success';
        content = { token: data.access_token, provider: 'github' };
      } else {
        content = { message: (data && (data.error_description || data.error)) || 'GitHub 토큰 교환 실패 (HTTP ' + res.status + ')' };
      }
    } catch (err) {
      content = { message: 'GitHub 토큰 요청 오류: ' + (err && err.message ? err.message : String(err)) };
    }
  }

  const message = 'authorization:github:' + status + ':' + JSON.stringify(content);
  context.res = {
    status: 200,
    headers: {
      'content-type': 'text/html; charset=utf-8',
      'cache-control': 'no-store',
    },
    body: page(message),
  };
};
