import { NextResponse } from 'next/server';

// Keeps the service key out of the browser. Privacy sessions are short-lived,
// member-scoped tokens; never log the submitted PIN or returned token.
export async function POST(request) {
  const base = process.env.SAKHI_API_BASE;
  const apiKey = process.env.SAKHI_API_KEY;
  if (!base || !apiKey) return NextResponse.json({ error: 'privacy_service_not_configured' }, { status: 503 });
  let body;
  try { body = await request.json(); } catch { return NextResponse.json({ error: 'invalid_request' }, { status: 400 }); }

  const action = body?.action;
  let path;
  let method = 'GET';
  let payload;
  const headers = { Accept: 'application/json', 'X-API-Key': apiKey };
  if (action === 'verify') {
    if (typeof body.member_id !== 'string' || typeof body.pin !== 'string') {
      return NextResponse.json({ error: 'member_id_and_pin_required' }, { status: 400 });
    }
    path = '/api/member/privacy/verify';
    method = 'POST';
    payload = { member_id: body.member_id, pin: body.pin };
  } else {
    if (typeof body.session_token !== 'string' || body.session_token.length < 20) {
      return NextResponse.json({ error: 'privacy_session_required' }, { status: 401 });
    }
    headers['X-Sakhi-Session'] = body.session_token;
    if (action === 'data') path = '/api/member/privacy/data';
    else if (action === 'request') {
      path = '/api/member/privacy/requests';
      method = 'POST';
      payload = { request_type: body.request_type, details: body.details };
    } else return NextResponse.json({ error: 'unsupported_action' }, { status: 400 });
  }

  try {
    const response = await fetch(`${base.replace(/\/$/, '')}${path}`, {
      method, cache: 'no-store', headers: { ...headers, ...(payload ? { 'Content-Type': 'application/json' } : {}) },
      ...(payload ? { body: JSON.stringify(payload) } : {}),
    });
    const result = await response.json().catch(() => ({ error: 'invalid_backend_response' }));
    return NextResponse.json(result, { status: response.status, headers: { 'Cache-Control': 'no-store' } });
  } catch {
    return NextResponse.json({ error: 'privacy_backend_unreachable' }, { status: 502 });
  }
}
