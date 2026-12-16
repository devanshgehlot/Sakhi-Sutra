import { NextResponse } from 'next/server';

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

function configForToken(token) {
  const base = process.env.SAKHI_API_BASE?.replace(/\/$/, '');
  const key = process.env.SAKHI_API_KEY;
  if (!base || !key) return { error: json({ error: 'Buyer order intake is not configured.' }, { status: 503 }) };
  if (typeof token !== 'string' || !/^[A-Za-z0-9_-]{24,128}$/.test(token)) {
    return { error: json({ error: 'This buyer order link is invalid or expired.' }, { status: 404 }) };
  }
  return { base, key, token };
}

async function backendRequest(url, options) {
  try {
    const response = await fetch(url, { ...options, cache: 'no-store' });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const message = response.status === 401
        ? 'This buyer order link is invalid or expired.'
        : response.status >= 500
          ? 'The order service is temporarily unavailable. Please try again later.'
          : (typeof data.detail === 'string' ? data.detail : 'The order request could not be processed.');
      return json({ error: message }, { status: response.status === 401 ? 401 : response.status >= 500 ? 502 : response.status });
    }
    return json(data);
  } catch {
    return json({ error: 'Could not reach the order service. Please try again later.' }, { status: 502 });
  }
}

export async function POST(request, { params }) {
  const { token } = await params;
  const config = configForToken(token);
  if (config.error) return config.error;

  let input;
  try { input = await request.json(); } catch { return json({ error: 'Enter valid order details.' }, { status: 400 }); }
  const item = typeof input.item === 'string' ? input.item.trim() : '';
  const qty = input.qty;
  const deadlineDay = input.deadline_day;
  const offer = input.offer;
  const note = typeof input.note === 'string' ? input.note.trim() : '';
  if (item.length < 2 || item.length > 160) return json({ error: 'Item must be 2 to 160 characters.' }, { status: 422 });
  if (!Number.isInteger(qty) || qty < 1 || qty > 100000) return json({ error: 'Quantity must be a whole number from 1 to 100,000.' }, { status: 422 });
  if (!Number.isInteger(deadlineDay) || deadlineDay < 1 || deadlineDay > 365) return json({ error: 'Requested deadline must be 1 to 365 days.' }, { status: 422 });
  if (offer !== null && offer !== undefined && (!Number.isInteger(offer) || offer < 0 || offer > 10000000)) return json({ error: 'Offer must be a whole-rupee amount.' }, { status: 422 });
  if (note.length > 1000) return json({ error: 'Note must be at most 1,000 characters.' }, { status: 422 });

  return backendRequest(`${config.base}/api/buyer/order-requests`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-API-Key': config.key,
      'X-Buyer-Intake-Token': config.token,
    },
    body: JSON.stringify({ item, qty, deadline_day: deadlineDay, offer: offer ?? null, note: note || null }),
  });
}

export async function GET(request, { params }) {
  const { token } = await params;
  const config = configForToken(token);
  if (config.error) return config.error;
  const requestId = new URL(request.url).searchParams.get('request_id') || '';
  if (!/^[A-Za-z0-9-]{16,64}$/.test(requestId)) return json({ error: 'Order request not found.' }, { status: 404 });
  return backendRequest(`${config.base}/api/buyer/order-request-status/${encodeURIComponent(requestId)}`, {
    headers: { 'X-API-Key': config.key, 'X-Buyer-Intake-Token': config.token },
  });
}

export async function PATCH(request, { params }) {
  const { token } = await params;
  const config = configForToken(token);
  if (config.error) return config.error;

  let input;
  try { input = await request.json(); } catch { return json({ error: 'Choose a valid response.' }, { status: 400 }); }
  const requestId = typeof input.request_id === 'string' ? input.request_id : '';
  if (!/^[A-Za-z0-9-]{16,64}$/.test(requestId)) return json({ error: 'Order request not found.' }, { status: 404 });
  const decision = input.decision;
  if (decision === 'counter') {
    if (!Number.isInteger(input.counter_offer) || input.counter_offer < 0 || input.counter_offer > 10000000) {
      return json({ error: 'Enter a whole-rupee counter-offer from 0 to 10,000,000.' }, { status: 422 });
    }
    if (typeof input.buyer_message === 'string' && input.buyer_message.length > 1000) {
      return json({ error: 'Message must be at most 1,000 characters.' }, { status: 422 });
    }
  } else if (decision !== 'accept_counter') {
    return json({ error: 'Choose accept_counter or counter.' }, { status: 422 });
  }

  return backendRequest(`${config.base}/api/buyer/order-request-status/${encodeURIComponent(requestId)}/decision`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'X-API-Key': config.key,
      'X-Buyer-Intake-Token': config.token,
    },
    body: JSON.stringify({ data: {
      decision,
      counter_offer: input.counter_offer,
      buyer_message: typeof input.buyer_message === 'string' ? input.buyer_message.trim() : '',
    } }),
  });
}
