'use client';

import { useEffect, useRef, useState } from 'react';

const startPath = '/api/worker-voice/session/start';
const endPath = '/api/worker-voice/session/end';

export default function WorkerVoiceApp() {
  const roomRef = useRef(null);
  const sessionRef = useRef(null);
  const [consented, setConsented] = useState(false);
  const [status, setStatus] = useState('Ready when you are');
  const [active, setActive] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if ('serviceWorker' in navigator) navigator.serviceWorker.register('/worker-sw.js').catch(() => {});
    return () => {
      roomRef.current?.disconnect();
    };
  }, []);

  async function endSession() {
    const room = roomRef.current;
    const session = sessionRef.current;
    roomRef.current = null;
    sessionRef.current = null;
    setActive(false);
    setBusy(true);
    setStatus('Ending call...');
    try {
      if (room) {
        await room.localParticipant.setMicrophoneEnabled(false).catch(() => {});
        room.disconnect();
      }
      if (session?.roomName && session?.endToken) {
        await fetch(endPath, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ roomName: session.roomName, endToken: session.endToken }),
        });
      }
      setStatus('Call ended');
    } catch {
      setStatus('Disconnected. You can close this page.');
    } finally {
      setBusy(false);
    }
  }

  async function startSession() {
    if (!consented || busy || active) return;
    setBusy(true);
    setError('');
    setStatus('Connecting to the voice assistant...');
    let room;
    let session;
    try {
      const startResponse = await fetch(startPath, { method: 'POST', cache: 'no-store' });
      session = await startResponse.json();
      if (!startResponse.ok) throw new Error(session.detail || session.error || 'Could not start a voice session.');

      const { Room, RoomEvent, Track } = await import('livekit-client');
      room = new Room({ adaptiveStream: true, dynacast: true });
      room.on(RoomEvent.TrackSubscribed, (track) => {
        if (track.kind !== Track.Kind.Audio) return;
        const audio = track.attach();
        audio.autoplay = true;
        audio.setAttribute('playsinline', 'true');
        document.body.appendChild(audio);
      });
      room.on(RoomEvent.TrackUnsubscribed, (track) => track.detach().forEach((element) => element.remove()));
      room.on(RoomEvent.Disconnected, () => {
        if (roomRef.current === room) {
          roomRef.current = null;
          sessionRef.current = null;
          setActive(false);
          setStatus('Call disconnected');
        }
      });

      await room.connect(session.livekitUrl, session.userToken);
      await room.localParticipant.setMicrophoneEnabled(true);
      roomRef.current = room;
      sessionRef.current = session;
      setActive(true);
      setStatus('Connected. The assistant will speak first.');
    } catch (cause) {
      room?.disconnect();
      if (session?.roomName && session?.endToken) {
        fetch(endPath, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ roomName: session.roomName, endToken: session.endToken }),
        }).catch(() => {});
      }
      setStatus('Not connected');
      setError(cause instanceof Error ? cause.message : 'Could not connect. Check your internet and microphone permission.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="worker-screen">
      <header className="worker-brand"><span className="worker-mark">S</span><span>Sakhi Sutra <b>Worker Voice</b></span></header>
      <section className="worker-card">
        <p className="worker-kicker">VOICE ASSISTANT</p>
        <h1>Talk to Sakhi Sutra</h1>
        <p className="worker-copy">Ask about your hours, hear your information, or report work for your leader to review.</p>
        <div className="worker-privacy">
          <strong>Before you start</strong>
          <p>Your speech is sent to the voice service during the call. The assistant will separately ask your permission before accessing member records. You can end the call at any time.</p>
        </div>
        <label className="worker-consent">
          <input type="checkbox" checked={consented} disabled={active || busy} onChange={(event) => setConsented(event.target.checked)} />
          <span>I agree to send my voice to the assistant for this session.</span>
        </label>
        <button className={`worker-button ${active ? 'worker-button-stop' : ''}`} disabled={busy || (!active && !consented)} onClick={active ? endSession : startSession}>
          {busy ? 'Please wait...' : active ? 'End call' : 'Start voice call'}
        </button>
        <p className="worker-status" role="status">{status}</p>
        {error && <p className="worker-error" role="alert">{error}</p>}
      </section>
      <footer className="worker-footer">For prototype use. Work entries and requests are subject to leader review.</footer>
    </main>
  );
}
