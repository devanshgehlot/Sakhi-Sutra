const DEMO_ORDER = Object.freeze({
  order_id: 'order-school-shirts',
  buyer: 'Little Scholars School',
  item: 'School uniform shirts',
  qty: 200,
  deadline_day: 12,
  current_day: 6,
  status: 'in_production',
  offer: 230,
  quote: 280,
  sample_status: 'submitted',
  delivery_status: 'pending',
});

export function mockRawBuyerOrder(token) {
  return token === 'demo-buyer-token' ? { ...DEMO_ORDER } : null;
}
