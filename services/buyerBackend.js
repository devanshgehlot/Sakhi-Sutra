// Maps Person 1's GET /api/orders/{id} response to the buyer's ORDER-LEVEL view.
// The backend returns the full `costing` block (floor price, wage rates, materials) to a buyer session too, so this mapper uses an ALLOWLIST
// and drops everything else (also enforced by sanitizeBuyerOrder). The server must still stop sending it: see CHANGELOG, item for Person 1.
import { sanitizeBuyerOrder } from './buyerView.js';

export function mapBackendOrderToBuyer(order = {}) {
  return sanitizeBuyerOrder({
    order_id: order.id, buyer: order.buyer, item: order.item, qty: order.qty, deadline_day: order.deadline_day,
    current_day: order.current_day, status: order.status, offer: order.offer, quote: order.quote,
    batch_status: order.status,
    // The backend has no buyer-facing progress, sample or delivery fields yet.
    sample_status: 'not_available', delivery_status: 'not_available',
  });
}
