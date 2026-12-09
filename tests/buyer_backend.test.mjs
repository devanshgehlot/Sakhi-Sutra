import test from 'node:test';
import assert from 'node:assert/strict';
import { mapBackendOrderToBuyer } from '../services/buyerBackend.js';
import { findPrivateKeys } from '../services/buyerView.js';

// Shape copied from Person 1's GET /api/orders/{id} (app/routers/api.py get_order), values as in the demo seed.
const backendOrder = {
  id: 'order-school-shirts', buyer: 'Little Scholars School', item: 'school uniform shirts', qty: 200, deadline_day: 12, current_day: 6,
  status: 'draft', materials_unit: 145, offer: 230, quote: 280, payment_terms: 'A', checklist: ['collar stitching'],
  costing: { materials_total: 29000, wages_total: 19000, overhead_total: 2400, floor_price: 252, floor_total: 50400, wages_unit: 95, stitching_rate: 70 },
  offer_evaluation: { profit_unit: -22, loss: { unit: 22, total: 4400 } }, stub: false,
};

test('backend order is mapped to order-level fields only (costing, floor price, wage rates dropped)', () => {
  const v = mapBackendOrderToBuyer(backendOrder);
  assert.equal(v.order_id, 'order-school-shirts');
  assert.equal(v.quote, 280);
  assert.deepEqual(findPrivateKeys(v), []);
  const text = JSON.stringify(v);
  for (const secret of ['252', '50400', 'stitching_rate', 'wages_unit', 'costing', 'materials_unit', 'offer_evaluation']) assert.equal(text.includes(secret), false, secret);
});
test('missing progress is not invented', () => {
  const v = mapBackendOrderToBuyer(backendOrder);
  assert.equal('progress' in v, false);
  assert.equal(v.sample_status, 'not_available');
});
