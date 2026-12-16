import { NextResponse } from 'next/server';

export async function POST(request) {
  const base = process.env.SAKHI_API_BASE;
  if (!base) return NextResponse.json({ error: 'voice_app_not_configured' }, { status: 503 });
  let body;
  try { body = await request.json(); } catch { return NextResponse.json({ error: 'invalid_request' }, { status: 400 }); }
  if (typeof body?.roomName !== 'string' || typeof body?.endToken !== 'string') {
    return NextResponse.json({ error: 'invalid_request' }, { status: 400 });
  }
  try {
    const response = await fetch(`${base.replace(/\/$/, '')}/voice-agent/sessions/end`, {
      method: 'POST', cache: 'no-store',
      headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
      body: JSON.stringify({ roomName: body.roomName, endToken: body.endToken }),
    });
    const payload = await response.json().catch(() => ({}));
    return NextResponse.json(payload, { status: response.status });
  } catch (error) {
    // Keep diagnostics in the server log only; never log room/end tokens.
    console.error('Worker voice end could not reach Sakhi API', {
      errorName: error?.name ?? 'Error',
      referenceError: error instanceof ReferenceError ? error.message : null,
      causeName: error?.cause?.name ?? null,
      causeCode: error?.cause?.code ?? null,
    });
    return NextResponse.json({ error: 'voice_backend_unreachable' }, { status: 502 });
  }
}
