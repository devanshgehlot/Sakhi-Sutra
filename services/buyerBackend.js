// Maps GET /api/orders/{id} to the buyer's ORDER-LEVEL allowlist. The backend still includes costing in its response,
// so this server-side mapper drops it before it reaches the browser.
import { sanitizeBuyerOrder } from './buyerView.js';

export function mapBackendOrderToBuyer(order = {}) {
  return sanitizeBuyerOrder({
    order_id: order.id, buyer: order.buyer, item: order.item, qty: order.qty, deadline_day: order.deadline_day,
    current_day: order.current_day, status: order.status, offer: order.offer, quote: order.quote,
    batch_status: order.status,
    sample_status: order.sample_status || 'not_available',
    delivery_status: order.delivery_status || 'not_available',
  });
}
