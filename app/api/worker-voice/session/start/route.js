import { NextResponse } from 'next/server';

// The FastAPI broker owns the Lyzr key. This route forwards no credentials from
// the browser and never sends a long-lived provider key to the client.
export async function POST() {
  const base = process.env.SAKHI_API_BASE;
  if (!base) return NextResponse.json({ error: 'voice_app_not_configured' }, { status: 503 });
  try {
    const response = await fetch(`${base.replace(/\/$/, '')}/voice-agent/sessions/start`, {
      method: 'POST', cache: 'no-store', headers: { Accept: 'application/json' },
    });
    const payload = await response.json().catch(() => ({}));
    return NextResponse.json(payload, { status: response.status });
  } catch {
    return NextResponse.json({ error: 'voice_backend_unreachable' }, { status: 502 });
  }
}
