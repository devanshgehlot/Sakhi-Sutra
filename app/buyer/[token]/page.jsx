'use client';
// Buyer progress page. ORDER-LEVEL DATA ONLY: nothing about individual members or wages is ever shown.
import { useEffect, useState } from 'react';
import { useParams } from 'next/navigation';
import { Banner, Button, Card, StatusChip } from '@/components/ui';
import { api, USE_MOCK } from '@/services/api.js';
import { findPrivateKeys } from '@/services/buyerView.js';

export default function BuyerOrder() {
  const { token } = useParams();
  const [order, setOrder] = useState(null); const [error, setError] = useState(''); const [busy, setBusy] = useState(false);

  const load = () => api.getBuyerOrder(token).then((o) => {
    const leaks = findPrivateKeys(o); if (leaks.length) console.error('Private fields reached the buyer view:', leaks); // should never happen
    setOrder(o);
  }).catch((e) => setError(e.message));
  useEffect(() => { load(); /* eslint-disable-next-line */ }, [token]);

  async function act(fn) { setBusy(true); setError(''); try { await fn(); await load(); } catch (e) { setError(e.message); } finally { setBusy(false); } }

  if (error && !order) return <main className="screen"><Banner tone="error">{error}</Banner></main>;
  if (!order) return <main className="screen"><p className="muted">Loading…</p></main>;
  const pct = order.progress?.percent ?? 0;

  return (
    <main className="screen">
      <h1>{order.item}</h1>
      <p className="muted">Order {order.order_id} · for {order.buyer}</p>
      {USE_MOCK && <Banner tone="mock">DEMO MODE (mock data).</Banner>}
      {error && <Banner tone="error">{error}</Banner>}

      <Card>
        <h2 style={{ marginTop: 0 }}>Progress</h2>
        {order.progress ? (<>
          <div className="progress" role="progressbar" aria-valuenow={pct} aria-valuemin={0} aria-valuemax={100}><div style={{ width: `${pct}%` }} /></div>
          <p><strong>{order.progress.done}</strong> of {order.progress.total} pieces done ({pct}%)</p></>) : <p className="muted">Piece-level progress is not available yet.</p>}
        <p>Day {order.current_day} of {order.deadline_day} · <StatusChip tone="ok">{order.batch_status}</StatusChip></p>
      </Card>

      <Card>
        <h2 style={{ marginTop: 0 }}>Price</h2>
        <p>Your offer: Rs {order.offer} per piece<br />Group quote: Rs {order.quote} per piece{order.counter_offer ? <><br />Counter-offer: Rs {order.counter_offer} per piece</> : null}</p>
      </Card>

      <Card>
        <h2 style={{ marginTop: 0 }}>Sample</h2>
        {order.sample_status === 'approved' ? <StatusChip tone="ok">Sample approved</StatusChip> : (
          order.sample_status === 'submitted' ? <><p>A sample is ready for your check.</p><Button variant="primary" disabled={busy} onClick={() => act(() => api.approveSample(token))}>Approve sample</Button></> : <p className="muted">Sample review is not available through this link yet.</p>)}
      </Card>

      <Card>
        <h2 style={{ marginTop: 0 }}>Delivery</h2>
        {order.delivery_status === 'confirmed' ? <StatusChip tone="ok">Delivery confirmed</StatusChip> : (
          order.delivery_status === 'pending' ? <><p>Confirm once you have received the full order.</p><Button disabled={busy} onClick={() => act(() => api.confirmDelivery(token))}>Confirm delivery</Button></> : <p className="muted">Delivery confirmation is not available through this link yet.</p>)}
      </Card>
      <p className="muted">You see order-level progress only. Individual member records stay private.</p>
    </main>
  );
}
