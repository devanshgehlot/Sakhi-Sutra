// SERVER-SIDE proxy for the buyer link. The browser never sees the service API key.
// Each request mints a short-lived order-scoped buyer session and exposes only allowlisted order-level data/actions.
// Needs SAKHI_API_BASE and SAKHI_API_KEY as SERVER environment variables (never NEXT_PUBLIC_*). Not tested against a running backend or Next.js.
import { NextResponse } from 'next/server';
import { mapBackendOrderToBuyer } from '@/services/buyerBackend.js';

export const dynamic = 'force-dynamic';
export const revalidate = 0;

function json(data, init = {}) {
  return NextResponse.json(data, {
    ...init,
    headers: {
      ...init.headers,
      'Cache-Control': 'private, no-store',
      'Referrer-Policy': 'no-referrer',
      'X-Robots-Tag': 'noindex, nofollow',
    },
  });
}

export async function GET(_request, { params }) {
  const base = process.env.SAKHI_API_BASE;
  const key = process.env.SAKHI_API_KEY;
  const linksRaw = process.env.SAKHI_BUYER_LINKS;
  if (!base || !key || !linksRaw) return json({ error: 'buyer_link_not_configured' }, { status: 503 });
  let links;
  try { links = JSON.parse(linksRaw); } catch { return json({ error: 'buyer_link_not_configured' }, { status: 503 }); }
  const { token } = await params;
  const id = links && typeof links === 'object' && !Array.isArray(links) ? links[token] : null;
  if (typeof token !== 'string' || !/^[A-Za-z0-9_-]{24,128}$/.test(token) || typeof id !== 'string' || !/^[A-Za-z0-9_-]{1,64}$/.test(id)) {
    return json({ error: 'link_not_found' }, { status: 404 });
  }
  try {
    const s = await fetch(`${base}/api/auth/buyer?order_id=${encodeURIComponent(id)}`, { method: 'POST', headers: { 'X-API-Key': key }, cache: 'no-store' });
    if (!s.ok) return json({ error: 'buyer_session_failed' }, { status: s.status === 401 ? 502 : s.status });
    const { session_token } = await s.json();
    const o = await fetch(`${base}/api/orders/${encodeURIComponent(id)}`, { headers: { 'X-API-Key': key, 'X-Sakhi-Session': session_token }, cache: 'no-store' });
    if (o.status === 404) return json({ error: 'link_not_found' }, { status: 404 });
    if (!o.ok) return json({ error: 'backend_error' }, { status: 502 });
    return json(mapBackendOrderToBuyer(await o.json()));
  } catch {
    return json({ error: 'backend_unreachable' }, { status: 502 });
  }
}

export async function POST(request, { params }) {
  const base = process.env.SAKHI_API_BASE;
  const key = process.env.SAKHI_API_KEY;
  const linksRaw = process.env.SAKHI_BUYER_LINKS;
  if (!base || !key || !linksRaw) return json({ error: 'buyer_link_not_configured' }, { status: 503 });
  let links;
  try { links = JSON.parse(linksRaw); } catch { return json({ error: 'buyer_link_not_configured' }, { status: 503 }); }
  const { token } = await params;
  const id = links && typeof links === 'object' && !Array.isArray(links) ? links[token] : null;
  if (typeof token !== 'string' || !/^[A-Za-z0-9_-]{24,128}$/.test(token) || typeof id !== 'string' || !/^[A-Za-z0-9_-]{1,64}$/.test(id)) {
    return json({ error: 'link_not_found' }, { status: 404 });
  }
  let action;
  try { ({ action } = await request.json()); } catch { return json({ error: 'invalid_request' }, { status: 400 }); }
  const actionPaths = {
    approve_sample: `/api/orders/${encodeURIComponent(id)}/buyer/sample/approve`,
    confirm_delivery: `/api/orders/${encodeURIComponent(id)}/buyer/delivery/confirm`,
  };
  const path = actionPaths[action];
  if (!path) return json({ error: 'unsupported_action' }, { status: 400 });
  try {
    const session = await fetch(`${base}/api/auth/buyer?order_id=${encodeURIComponent(id)}`, {
      method: 'POST', headers: { 'X-API-Key': key }, cache: 'no-store',
    });
    if (!session.ok) return json({ error: 'buyer_session_failed' }, { status: session.status === 401 ? 502 : session.status });
    const { session_token } = await session.json();
    const result = await fetch(`${base}${path}`, {
      method: 'POST', headers: { 'X-API-Key': key, 'X-Sakhi-Session': session_token }, cache: 'no-store',
    });
    const data = await result.json().catch(() => ({}));
    return json(data, { status: result.status });
  } catch {
    return json({ error: 'backend_unreachable' }, { status: 502 });
  }
}
