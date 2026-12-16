'use client';

import { useState } from 'react';
import { Banner, Button, Card } from '@/components/ui';

export default function BuyerOrderIntake({ token }) {
  const [form, setForm] = useState({ item: '', qty: '', deadline_day: '', offer: '', note: '' });
  const [responseForm, setResponseForm] = useState({ counter_offer: '', buyer_message: '' });
  const [request, setRequest] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  function update(event) {
    setForm((current) => ({ ...current, [event.target.name]: event.target.value }));
  }

  async function submit(event) {
    event.preventDefault();
    setBusy(true); setError('');
    try {
      const response = await fetch(`/api/buyer/new/${encodeURIComponent(token)}`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          item: form.item,
          qty: Number(form.qty),
          deadline_day: Number(form.deadline_day),
          offer: form.offer === '' ? null : Number(form.offer),
          note: form.note,
        }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.error || `Request failed (${response.status}).`);
      setRequest(data);
    } catch (cause) { setError(cause.message || 'Could not submit the order request.'); }
    finally { setBusy(false); }
  }

  async function refreshStatus() {
    if (!request?.id) return;
    setBusy(true); setError('');
    try {
      const response = await fetch(`/api/buyer/new/${encodeURIComponent(token)}?request_id=${encodeURIComponent(request.id)}`, { cache: 'no-store' });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.error || `Could not refresh status (${response.status}).`);
      setRequest(data);
    } catch (cause) { setError(cause.message || 'Could not refresh status.'); }
    finally { setBusy(false); }
  }

  async function respond(decision) {
    if (!request?.id) return;
    setBusy(true); setError('');
    try {
      const response = await fetch(`/api/buyer/new/${encodeURIComponent(token)}`, {
        method: 'PATCH', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          request_id: request.id,
          decision,
          counter_offer: responseForm.counter_offer === '' ? null : Number(responseForm.counter_offer),
          buyer_message: responseForm.buyer_message,
        }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) throw new Error(data.error || `Response failed (${response.status}).`);
      await refreshStatus();
    } catch (cause) { setError(cause.message || 'Could not send your response.'); }
    finally { setBusy(false); }
  }

  const statusCopy = {
    pending: 'Your request is with the SHG leader for review. It is not an accepted order yet.',
    accepted: 'The SHG leader accepted this request as a draft order. Final price and terms still need group review.',
    negotiation_sent: 'The SHG leader sent a proposal. Accept the leader counter-offer or send a counter-offer below.',
    buyer_countered: 'Your counter-offer has been sent to the SHG leader. Refresh this page to see their response.',
  };

  return (
    <main className="screen">
      <h1>Request an order</h1>
      <p className="muted">Send a proposed order to the Sakhi Sutra group for review.</p>
      <Banner tone="mock">Submitting this form sends a proposal only. The SHG leader must accept it or negotiate; no contract or final price is created by this submission.</Banner>
      {error && <Banner tone="error">{error}</Banner>}

      {!request ? <Card>
        <form className="buyer-intake-form" onSubmit={submit}>
          <label>Product or item
            <input name="item" required minLength={2} maxLength={160} value={form.item} onChange={update} autoComplete="off" />
          </label>
          <label>Quantity (pieces)
            <input name="qty" type="number" required min="1" max="100000" step="1" value={form.qty} onChange={update} />
          </label>
          <label>Requested deadline (days from start)
            <input name="deadline_day" type="number" required min="1" max="365" step="1" value={form.deadline_day} onChange={update} />
          </label>
          <label>Offer per piece (Rs, optional)
            <input name="offer" type="number" min="0" max="10000000" step="1" value={form.offer} onChange={update} />
          </label>
          <label className="buyer-intake-wide">Notes for the group (optional)
            <textarea name="note" maxLength={1000} rows={4} value={form.note} onChange={update} />
          </label>
          <p className="muted buyer-intake-wide">Please do not include personal or sensitive information. Your order request will be visible to the authorized SHG leader.</p>
          <div className="buyer-intake-wide"><Button variant="primary" disabled={busy}>{busy ? 'Sending…' : 'Send order request'}</Button></div>
        </form>
      </Card> : <Card>
        <h2 style={{ marginTop: 0 }}>Request status</h2>
        <p><strong>{request.item}</strong> · {request.qty} pieces</p>
        <p>Status: <strong>{request.status?.replaceAll('_', ' ') || 'pending'}</strong></p>
        <p>{statusCopy[request.status] || 'Your request status has been updated.'}</p>
        {request.offer !== null && request.offer !== undefined && <p>Your proposed offer: Rs {request.offer} per piece</p>}
        {request.counter_offer !== null && request.counter_offer !== undefined && <p>Leader counter-offer: Rs {request.counter_offer} per piece</p>}
        {request.leader_message && <div className="buyer-intake-message"><strong>Message from the SHG leader</strong><p>{request.leader_message}</p></div>}
        {request.buyer_counter_offer !== null && request.buyer_counter_offer !== undefined && <p>Your counter-offer: Rs {request.buyer_counter_offer} per piece</p>}
        {request.buyer_message && <div className="buyer-intake-message"><strong>Your response</strong><p>{request.buyer_message}</p></div>}
        {request.status === 'negotiation_sent' && <section className="buyer-response-panel">
          <h3>Respond to the SHG leader</h3>
          {request.counter_offer !== null && request.counter_offer !== undefined && <Button variant="primary" disabled={busy} onClick={() => respond('accept_counter')}>
            {busy ? 'Sending…' : `Accept Rs ${request.counter_offer} per piece`}
          </Button>}
          <form className="buyer-response-form" onSubmit={(event) => { event.preventDefault(); respond('counter'); }}>
            <label>Your counter-offer per piece (Rs)
              <input type="number" required min="0" max="10000000" step="1" inputMode="numeric" value={responseForm.counter_offer}
                onChange={(event) => setResponseForm((current) => ({ ...current, counter_offer: event.target.value }))} />
            </label>
            <label>Message to the SHG leader (optional)
              <textarea maxLength={1000} rows={3} value={responseForm.buyer_message}
                onChange={(event) => setResponseForm((current) => ({ ...current, buyer_message: event.target.value }))} />
            </label>
            <Button disabled={busy}>{busy ? 'Sending…' : 'Send counter-offer'}</Button>
          </form>
        </section>}
        <Button disabled={busy} onClick={refreshStatus}>{busy ? 'Checking…' : 'Refresh request status'}</Button>
        <p className="muted small">Keep this page link private. It is used to check this request only.</p>
      </Card>}
      <p className="muted small">This private link is intended for order coordination. It does not show worker records or payment information.</p>
    </main>
  );
}
