// SERVER-SIDE proxy for the buyer link (Next.js route handler). The browser never sees the service API key.
// Flow: POST /api/auth/buyer?order_id=... (order-scoped buyer session) -> GET /api/orders/{id} -> allowlisted order-level JSON.
// Needs SAKHI_API_BASE and SAKHI_API_KEY as SERVER environment variables (never NEXT_PUBLIC_*). Not tested against a running backend or Next.js.
import { NextResponse } from 'next/server';
import { mapBackendOrderToBuyer } from '@/services/buyerBackend.js';

export async function GET(_request, { params }) {
  const base = process.env.SAKHI_API_BASE;
  const key = process.env.SAKHI_API_KEY;
  const linksRaw = process.env.SAKHI_BUYER_LINKS;
  if (!base || !key || !linksRaw) return NextResponse.json({ error: 'buyer_link_not_configured' }, { status: 503 });
  let links;
  try { links = JSON.parse(linksRaw); } catch { return NextResponse.json({ error: 'buyer_link_not_configured' }, { status: 503 }); }
  const token = params.token;
  const id = links && typeof links === 'object' && !Array.isArray(links) ? links[token] : null;
  if (typeof token !== 'string' || !/^[A-Za-z0-9_-]{24,128}$/.test(token) || typeof id !== 'string' || !/^[A-Za-z0-9_-]{1,64}$/.test(id)) {
    return NextResponse.json({ error: 'link_not_found' }, { status: 404 });
  }
  try {
    const s = await fetch(`${base}/api/auth/buyer?order_id=${encodeURIComponent(id)}`, { method: 'POST', headers: { 'X-API-Key': key }, cache: 'no-store' });
    if (!s.ok) return NextResponse.json({ error: 'buyer_session_failed' }, { status: s.status === 401 ? 502 : s.status });
    const { session_token } = await s.json();
    const o = await fetch(`${base}/api/orders/${encodeURIComponent(id)}`, { headers: { 'X-API-Key': key, 'X-Sakhi-Session': session_token }, cache: 'no-store' });
    if (o.status === 404) return NextResponse.json({ error: 'link_not_found' }, { status: 404 });
    if (!o.ok) return NextResponse.json({ error: 'backend_error' }, { status: 502 });
    return NextResponse.json(mapBackendOrderToBuyer(await o.json()));
  } catch {
    return NextResponse.json({ error: 'backend_unreachable' }, { status: 502 });
  }
}
