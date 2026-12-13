// API ADAPTER for the buyer link (the only Person 4 web screen kept after PDF 2).
// One place to switch between MOCK and the real FastAPI backend. Buyer actions run through the server-side order-scoped proxy.
import { mockRawBuyerOrder } from './mockData.js';
import { sanitizeBuyerOrder } from './buyerView.js';

export const USE_MOCK = (typeof process !== 'undefined' ? process.env.NEXT_PUBLIC_USE_MOCK : 'true') !== 'false';
export class ApiError extends Error { constructor(message, status) { super(message); this.status = status; } }
export class NotInContractError extends Error {
  constructor(what) { super(`${what}: this endpoint is not in the team contract yet. Ask Person 1 / Person 3. (mock mode works)`); this.name = 'NotInContractError'; }
}

// Status of each call, kept in sync with documentation/integration.md. Checked against the PDF v2 contract (Section 4.7).
export const INTEGRATION_STATUS = {
  'POST /api/orders': 'backend: leader session only. NOT callable from the buyer page (mock only)',
  'POST /api/orders/{id}/offer': 'not wired to the buyer page (mock only)',
  'GET /api/orders/{id}': 'REAL via server route app/api/buyer/[token] (buyer session; costing stripped by allowlist). Untested against the real backend',
  'GET /api/buyer/{token}, sample approval, delivery confirmation': 'REAL via server-side order-scoped proxy; the service API key never reaches the browser',
};

const delay = (ms = 150) => new Promise((r) => setTimeout(r, ms));
const mock = { sample: null, delivery: null };

export const api = {
  async createOrder(form) {
    if (USE_MOCK) { await delay(); return { order_id: 'ORD-001', token: 'demo-buyer-token' }; }
    // The backend only lets a LEADER session create orders, and the browser must never hold the API key.
    throw new NotInContractError('Buyer order creation (backend allows leader sessions only)');
  },
  async submitOffer(orderId, offerUnit) {
    if (USE_MOCK) { await delay(); return { ok: true, counter_offer: 285 }; }
    throw new NotInContractError('Buyer offer (needs a server-side session; not built)');
  },
  async getBuyerOrder(token) {
    if (USE_MOCK) {
      await delay(); const raw = mockRawBuyerOrder(token);
      if (!raw) throw new ApiError('Link not found', 404);
      const s = sanitizeBuyerOrder(raw);
      return { ...s, sample_status: mock.sample || s.sample_status, delivery_status: mock.delivery || s.delivery_status };
    }
    // Real mode goes through OUR server route (app/api/buyer/[token]/route.js), which holds the API key and returns only order-level fields.
    let res;
    try { res = await fetch(`/api/buyer/${encodeURIComponent(token)}`); } catch { throw new ApiError('Network error', undefined); }
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new ApiError(data.error || `HTTP ${res.status}`, res.status);
    return sanitizeBuyerOrder(data);
  },
  async buyerAction(token, action) {
    if (USE_MOCK) {
      await delay();
      if (action === 'approve_sample') mock.sample = 'approved';
      if (action === 'confirm_delivery') mock.delivery = 'confirmed';
      return { ok: true };
    }
    let res;
    try {
      res = await fetch(`/api/buyer/${encodeURIComponent(token)}`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action }),
      });
    } catch { throw new ApiError('Network error', undefined); }
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new ApiError(data.detail || data.error || `HTTP ${res.status}`, res.status);
    return data;
  },
  async approveSample(token) { return api.buyerAction(token, 'approve_sample'); },
  async confirmDelivery(token) { return api.buyerAction(token, 'confirm_delivery'); },
};
