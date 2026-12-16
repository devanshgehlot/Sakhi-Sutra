import { NextResponse } from 'next/server';

// The FastAPI broker owns the Lyzr key. This route forwards no credentials from
// the browser and never sends a long-lived provider key to the client.
export async function POST(request) {
  const base = process.env.SAKHI_API_BASE;
  if (!base) return NextResponse.json({ error: 'voice_app_not_configured' }, { status: 503 });
  let payload;
  try {
    payload = await request.json();
  } catch {
    return NextResponse.json({ error: 'consent_required' }, { status: 400 });
  }
  if (payload?.accepted !== true || payload?.notice_version !== 'worker-voice-privacy-v1') {
    return NextResponse.json({ error: 'current_notice_consent_required' }, { status: 400 });
  }
  try {
    const response = await fetch(`${base.replace(/\/$/, '')}/voice-agent/sessions/start`, {
      method: 'POST', cache: 'no-store',
      headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const payload = await response.json().catch(() => ({}));
    return NextResponse.json(payload, { status: response.status });
  } catch (error) {
    // Keep diagnostics in the server log only; never log consent payloads,
    // provider credentials, or session tokens.
    console.error('Worker voice start could not reach Sakhi API', {
      errorName: error?.name ?? 'Error',
      referenceError: error instanceof ReferenceError ? error.message : null,
      causeName: error?.cause?.name ?? null,
      causeCode: error?.cause?.code ?? null,
    });
    return NextResponse.json({ error: 'voice_backend_unreachable' }, { status: 502 });
  }
}
