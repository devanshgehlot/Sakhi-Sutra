const PUBLIC_FIELDS = new Set([
  'order_id', 'buyer', 'item', 'qty', 'deadline_day', 'current_day', 'status',
  'batch_status', 'offer', 'quote', 'counter_offer', 'progress',
  'sample_status', 'delivery_status',
]);
const PRIVATE_KEY = /cost|wage|material|floor|profit|surplus|payout|payment_terms|checklist|member|phone|pin|salary|rate/i;

export function sanitizeBuyerOrder(value = {}) {
  const safe = {};
  for (const key of PUBLIC_FIELDS) {
    if (Object.prototype.hasOwnProperty.call(value, key)) safe[key] = value[key];
  }
  if (safe.progress && typeof safe.progress === 'object') {
    const { done, total, percent } = safe.progress;
    safe.progress = { done, total, percent };
  }
  return safe;
}

export function findPrivateKeys(value, prefix = '') {
  if (!value || typeof value !== 'object') return [];
  return Object.entries(value).flatMap(([key, child]) => {
    const path = prefix ? `${prefix}.${key}` : key;
    return [...(PRIVATE_KEY.test(key) ? [path] : []), ...findPrivateKeys(child, path)];
  });
}
