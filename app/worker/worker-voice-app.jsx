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
  const [mode, setMode] = useState('voice');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [draft, setDraft] = useState('');
  const [messages, setMessages] = useState([]);
  const chatEndRef = useRef(null);

  useEffect(() => {
    if ('serviceWorker' in navigator) navigator.serviceWorker.register('/worker-sw.js').catch(() => {});
    return () => {
      roomRef.current?.disconnect();
    };
  }, []);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages]);

  async function endSession() {
    const room = roomRef.current;
    const session = sessionRef.current;
    roomRef.current = null;
    sessionRef.current = null;
    setActive(false);
    setBusy(true);
    setDraft('');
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
      setMessages([]);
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
      room.registerTextStreamHandler('lk.transcription', (reader, participantInfo) => {
        reader.readAll().then((text) => {
          const content = text.trim();
          if (!content) return;
          const speaker = participantInfo.identity === room.localParticipant.identity ? 'You' : 'Sakhi Sutra';
          setMessages((current) => [...current, { id: `${Date.now()}-${Math.random()}`, speaker, content }]);
        }).catch(() => {});
      });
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
      if (mode === 'voice') await room.localParticipant.setMicrophoneEnabled(true);
      roomRef.current = room;
      sessionRef.current = session;
      setActive(true);
      setMessages([]);
      setStatus(mode === 'voice' ? 'Connected. The assistant will speak first.' : 'Connected. Type a message to begin.');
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

  async function sendMessage(event) {
    event.preventDefault();
    const text = draft.trim();
    const room = roomRef.current;
    if (!text || !room || !active || busy) return;
    setDraft('');
    setError('');
    setMessages((current) => [...current, { id: `${Date.now()}-${Math.random()}`, speaker: 'You', content: text }]);
    try {
      await room.localParticipant.sendText(text, { topic: 'lk.chat' });
    } catch {
      setError('Message could not be sent. Check your connection and try again.');
      setMessages((current) => current.filter((message) => message.content !== text || message.speaker !== 'You'));
      setDraft(text);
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
          <p>Your speech and typed messages are sent to the voice service during the session. The assistant will separately ask your permission before accessing member records. You can end the session at any time. Use staging demo credentials only.</p>
        </div>
        {!active && <div className="worker-mode" role="group" aria-label="Choose how to communicate">
          <button type="button" className={mode === 'voice' ? 'worker-mode-selected' : ''} disabled={busy} onClick={() => setMode('voice')}>Voice call</button>
          <button type="button" className={mode === 'chat' ? 'worker-mode-selected' : ''} disabled={busy} onClick={() => setMode('chat')}>Text chat</button>
        </div>}
        <label className="worker-consent">
          <input type="checkbox" checked={consented} disabled={active || busy} onChange={(event) => setConsented(event.target.checked)} />
          <span>I agree to send my voice or typed messages to the assistant for this session.</span>
        </label>
        <button className={`worker-button ${active ? 'worker-button-stop' : ''}`} disabled={busy || (!active && !consented)} onClick={active ? endSession : startSession}>
          {busy ? 'Please wait...' : active ? 'End session' : mode === 'voice' ? 'Start voice call' : 'Start text chat'}
        </button>
        <p className="worker-status" role="status">{status}</p>
        {error && <p className="worker-error" role="alert">{error}</p>}
        {active && <section className="worker-chat" aria-label="Conversation">
          <h2>Chat</h2>
          <div className="worker-chat-log" aria-live="polite" aria-relevant="additions text">
            {messages.length === 0 && <p className="worker-chat-empty">Messages and spoken replies will appear here. You can type your member ID and PIN when asked.</p>}
            {messages.map((message) => <article className={`worker-chat-message ${message.speaker === 'You' ? 'worker-chat-message-user' : ''}`} key={message.id}>
              <span>{message.speaker}</span><p>{message.content}</p>
            </article>)}
            <div ref={chatEndRef} />
          </div>
          <form className="worker-chat-form" onSubmit={sendMessage}>
            <textarea aria-label="Type a message" placeholder="Type a message…" value={draft} onChange={(event) => setDraft(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); event.currentTarget.form?.requestSubmit(); } }} maxLength={2000} />
            <button type="submit" disabled={!draft.trim() || busy}>Send</button>
          </form>
          <p className="worker-chat-note">Typed messages are processed by the voice assistant service. Avoid sharing personal information beyond what is needed for this staging demo.</p>
        </section>}
      </section>
      <footer className="worker-footer">For prototype use. Work entries and requests are subject to leader review.</footer>
    </main>
  );
}
