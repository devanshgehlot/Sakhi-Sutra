'use client';

import { useEffect, useRef, useState } from 'react';

const startPath = '/api/worker-voice/session/start';
const endPath = '/api/worker-voice/session/end';

export default function WorkerVoiceApp({ privacyContact = '' }) {
  const roomRef = useRef(null);
  const sessionRef = useRef(null);
  const [consented, setConsented] = useState(false);
  const [status, setStatus] = useState('Ready when you are');
  const [active, setActive] = useState(false);
  const [mode, setMode] = useState('both');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [draft, setDraft] = useState('');
  const [messages, setMessages] = useState([]);
  const chatLogRef = useRef(null);
  const audioElementsRef = useRef([]);
  const [audioNeedsTap, setAudioNeedsTap] = useState(false);
  const [privacyMemberId, setPrivacyMemberId] = useState('');
  const [privacyPin, setPrivacyPin] = useState('');
  const [privacySession, setPrivacySession] = useState('');
  const [privacyData, setPrivacyData] = useState(null);
  const [privacyType, setPrivacyType] = useState('access');
  const [privacyDetails, setPrivacyDetails] = useState('');
  const [privacyBusy, setPrivacyBusy] = useState(false);
  const [privacyError, setPrivacyError] = useState('');
  const [privacyMessage, setPrivacyMessage] = useState('');

  useEffect(() => {
    if ('serviceWorker' in navigator) navigator.serviceWorker.register('/worker-sw.js').catch(() => {});
    return () => {
      const room = roomRef.current;
      const session = sessionRef.current;
      // Clear refs before disconnecting: LiveKit can emit Disconnected synchronously.
      roomRef.current = null;
      sessionRef.current = null;
      if (room) {
        room.localParticipant.setMicrophoneEnabled(false).catch(() => {});
        room.disconnect();
      }
      if (session?.roomName && session?.endToken) {
        fetch(endPath, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ roomName: session.roomName, endToken: session.endToken }),
          keepalive: true,
        }).catch(() => {});
      }
    };
  }, []);

  useEffect(() => {
    const chatLog = chatLogRef.current;
    if (!chatLog) return;

    // Keep the conversation panel following new messages without scrolling the whole page.
    const distanceFromBottom = chatLog.scrollHeight - chatLog.scrollTop - chatLog.clientHeight;
    if (distanceFromBottom < 120) {
      chatLog.scrollTo({ top: chatLog.scrollHeight, behavior: 'smooth' });
    }
  }, [messages]);

  async function endSession() {
    const room = roomRef.current;
    const session = sessionRef.current;
    let providerEndConfirmed = !session?.roomName || !session?.endToken;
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
      audioElementsRef.current.forEach((audio) => { audio.pause(); audio.remove(); });
      audioElementsRef.current = [];
      if (session?.roomName && session?.endToken) {
        const response = await fetch(endPath, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ roomName: session.roomName, endToken: session.endToken }),
        });
        providerEndConfirmed = response.ok;
      }
      setStatus(providerEndConfirmed
        ? 'Call ended.'
        : 'Disconnected on this device. The service could not confirm that the provider session ended.');
      setMessages([]);
      setConsented(false);
      return providerEndConfirmed;
    } catch {
      setStatus('Disconnected on this device. The service could not confirm that the provider session ended.');
      setConsented(false);
      return false;
    } finally {
      setBusy(false);
    }
  }

  async function startSession() {
    if (!consented || busy || active) return;
    setBusy(true);
    setError('');
    setMessages([]);
    setStatus('Connecting to the voice assistant...');
    let room;
    let session;
    try {
      const startResponse = await fetch(startPath, {
        method: 'POST', cache: 'no-store',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ accepted: true, notice_version: 'worker-voice-privacy-v1' }),
      });
      session = await startResponse.json();
      if (!startResponse.ok) throw new Error(session.detail || session.error || 'Could not start a voice session.');

      const { Room, RoomEvent, Track } = await import('livekit-client');
      room = new Room({ adaptiveStream: true, dynacast: true });
      // Keep the in-flight connection reachable so page exit can close it too.
      roomRef.current = room;
      sessionRef.current = session;
      setAudioNeedsTap(false);
      // LiveKit's converter combines interim/final transcription updates by segment ID.
      // Upsert those segments so revisions to one utterance don't appear as repeated messages.
      room.on(RoomEvent.TranscriptionReceived, (segments, participant) => {
        const participantIdentity = participant?.identity || 'unknown';
        const speaker = participantIdentity === room.localParticipant.identity ? 'You' : 'Sakhi Sutra';

        setMessages((current) => {
          let next = current;
          for (const segment of segments) {
            const content = segment.text.trim();
            if (!content) continue;

            const id = `transcription:${participantIdentity}:${segment.id}`;
            if (next === current) next = [...current];
            const existingIndex = next.findIndex((message) => message.id === id);
            if (existingIndex === -1) {
              next.push({ id, speaker, content });
            } else if (next[existingIndex].content !== content) {
              next[existingIndex] = { ...next[existingIndex], content };
            }
          }
          return next;
        });
      });
      room.on(RoomEvent.TrackSubscribed, (track) => {
        if (track.kind !== Track.Kind.Audio) return;
        const audio = track.attach();
        audio.autoplay = true;
        audio.setAttribute('playsinline', 'true');
        document.body.appendChild(audio);
        audioElementsRef.current.push(audio);
        audio.play().catch(() => setAudioNeedsTap(true));
      });
      room.on(RoomEvent.TrackUnsubscribed, (track) => track.detach().forEach((element) => {
        element.pause?.();
        element.remove();
        audioElementsRef.current = audioElementsRef.current.filter((audio) => audio !== element);
      }));
      room.on(RoomEvent.Disconnected, () => {
        audioElementsRef.current.forEach((audio) => { audio.pause(); audio.remove(); });
        audioElementsRef.current = [];
        if (roomRef.current === room) {
          const endedSession = sessionRef.current;
          roomRef.current = null;
          sessionRef.current = null;
          setActive(false);
          setConsented(false);
          setStatus('Call disconnected. Closing the provider session...');
          if (endedSession?.roomName && endedSession?.endToken) {
            fetch(endPath, {
              method: 'POST', headers: { 'Content-Type': 'application/json' },
              body: JSON.stringify({ roomName: endedSession.roomName, endToken: endedSession.endToken }),
              keepalive: true,
            }).then((response) => {
              setStatus(response.ok
                ? 'Call disconnected and provider session ended.'
                : 'Call disconnected on this device. The provider session could not be confirmed as ended.');
            }).catch(() => setStatus(
              'Call disconnected on this device. The provider session could not be confirmed as ended.',
            ));
          } else {
            setStatus('Call disconnected.');
          }
        }
      });

      await room.connect(session.livekitUrl, session.userToken);
      if (mode !== 'chat') await room.localParticipant.setMicrophoneEnabled(true);
      setActive(true);
      setStatus(mode === 'chat' ? 'Connected. Type a message to begin.' : mode === 'both' ? 'Connected. You can speak or type at any time.' : 'Connected. Speak to the assistant.');
    } catch (cause) {
      if (roomRef.current === room) roomRef.current = null;
      if (sessionRef.current === session) sessionRef.current = null;
      room?.disconnect();
      if (session?.roomName && session?.endToken) {
        fetch(endPath, {
          method: 'POST', headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ roomName: session.roomName, endToken: session.endToken }),
        }).catch(() => {});
      }
      setStatus('Not connected');
      setError(cause instanceof Error ? cause.message : 'Could not connect. Check your internet and microphone permission.');
      setConsented(false);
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
    const messageId = `${Date.now()}-${Math.random()}`;
    setMessages((current) => [...current, { id: messageId, speaker: 'You', content: text }]);
    try {
      await room.localParticipant.sendText(text, { topic: 'lk.chat' });
    } catch {
      setError('Message could not be sent. Check your connection and try again.');
      setMessages((current) => current.filter((message) => message.id !== messageId));
      setDraft(text);
    }
  }

  async function enableAssistantAudio() {
    const room = roomRef.current;
    if (!room) return;
    try {
      await room.startAudio();
      await Promise.all(audioElementsRef.current.map((audio) => audio.play()));
      setAudioNeedsTap(false);
    } catch {
      setError('Assistant audio is still blocked. Allow sound for this site, then tap Enable sound again.');
    }
  }

  async function privacyCall(payload) {
    const response = await fetch('/api/worker-voice/privacy', {
      method: 'POST', cache: 'no-store', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    const result = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(result.detail || result.error || `Request failed (${response.status})`);
    return result;
  }

  async function verifyPrivacyIdentity(event) {
    event.preventDefault();
    setPrivacyBusy(true); setPrivacyError(''); setPrivacyMessage(''); setPrivacyData(null);
    try {
      const verified = await privacyCall({ action: 'verify', member_id: privacyMemberId.trim(), pin: privacyPin });
      setPrivacySession(verified.session_token);
      setPrivacyPin('');
      const data = await privacyCall({ action: 'data', session_token: verified.session_token });
      setPrivacyData(data);
      setPrivacyMessage('Identity verified. This private view contains only your Sakhi Sutra records.');
    } catch (cause) {
      setPrivacySession('');
      setPrivacyError(cause instanceof Error ? cause.message : 'Could not verify your identity.');
    } finally { setPrivacyBusy(false); }
  }

  async function submitPrivacyRequest(event) {
    event.preventDefault();
    if (!privacySession) return;
    setPrivacyBusy(true); setPrivacyError(''); setPrivacyMessage('');
    try {
      const result = await privacyCall({ action: 'request', session_token: privacySession,
        request_type: privacyType, details: privacyDetails.trim() || undefined });
      let message = result.message || `Your ${privacyType} request was recorded.`;
      if ((privacyType === 'withdrawal' || privacyType === 'erasure') && (active || roomRef.current)) {
        const providerEnded = await endSession();
        message += providerEnded
          ? ' The active voice session was ended.'
          : ' Your Sakhi Sutra record access is paused, but provider session closure could not be confirmed. Close the call in this browser and contact your leader if it remains connected.';
      }
      if (privacyType === 'withdrawal' || privacyType === 'erasure') {
        message += ' This does not retract speech or text already sent to Lyzr or delete provider-held data.';
        setPrivacySession('');
        setPrivacyData(null);
        setPrivacyPin('');
      } else {
        const refreshed = await privacyCall({ action: 'data', session_token: privacySession });
        setPrivacyData(refreshed);
      }
      setPrivacyMessage(message);
      setPrivacyDetails('');
    } catch (cause) {
      setPrivacyError(cause instanceof Error ? cause.message : 'Could not submit the request.');
    } finally { setPrivacyBusy(false); }
  }

  function closePrivacyView() {
    setPrivacySession(''); setPrivacyData(null); setPrivacyPin('');
    setPrivacyMessage('Privacy session closed.'); setPrivacyError('');
  }

  function downloadPrivacyCopy() {
    if (!privacyData) return;
    const blob = new Blob([JSON.stringify(privacyData, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const link = document.createElement('a');
    link.href = url;
    link.download = 'sakhi-sutra-my-data-copy.json';
    document.body.appendChild(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 1000);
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
          <p>For this session, your speech and typed messages are sent to the Lyzr voice service to provide replies. Sakhi Sutra does not save call audio or chat transcripts in its application database; Lyzr may process data under its own service terms. This session consent is separate from permission to access your Sakhi Sutra member records. You may end the session at any time. Ending it stops future session use but cannot retract data already sent to Lyzr. Use staging demo accounts only.</p>
          <details>
            <summary>What Sakhi Sutra stores and why</summary>
            <p>Sakhi Sutra stores your profile and team assignment, a protected PIN hash and lockout state, reported work hours and team counts, disputes and callbacks, voice-consent and call-event metadata, and any related payout, vote, settlement, or audit history. This prototype uses those records to coordinate and review work, handle concerns, and calculate draft settlements. It does not store your PIN in readable form.</p>
            <p>You can use the separate "Your data and privacy choices" section below to view the available copy of your records or ask for access, correction, voice-consent withdrawal, account-erasure review, or grievance review. Some linked work, financial, audit, backup, and provider-held data may remain; an erasure request is reviewed and is not a promise of complete deletion.</p>
          </details>
        </div>
        {!active && <div className="worker-mode" role="group" aria-label="Choose how to communicate">
          <button type="button" className={mode === 'both' ? 'worker-mode-selected' : ''} disabled={busy} onClick={() => setMode('both')}>Voice + text</button>
          <button type="button" className={mode === 'voice' ? 'worker-mode-selected' : ''} disabled={busy} onClick={() => setMode('voice')}>Voice</button>
          <button type="button" className={mode === 'chat' ? 'worker-mode-selected' : ''} disabled={busy} onClick={() => setMode('chat')}>Text chat</button>
        </div>}
        <label className="worker-consent">
          <input type="checkbox" checked={consented} disabled={active || busy} onChange={(event) => setConsented(event.target.checked)} />
          <span>I have read this notice and agree to send my voice or typed messages to the Lyzr voice service for this session. I can end the session at any time.</span>
        </label>
        <button className={`worker-button ${active ? 'worker-button-stop' : ''}`} disabled={busy || (!active && !consented)} onClick={active ? endSession : startSession}>
          {busy ? 'Please wait...' : active ? 'End session' : mode === 'chat' ? 'Start text chat' : mode === 'both' ? 'Start voice + text' : 'Start voice call'}
        </button>
        <p className="worker-status" role="status">{status}</p>
        {error && <p className="worker-error" role="alert">{error}</p>}
        {active && <button type="button" className="worker-audio-button" onClick={enableAssistantAudio}>{audioNeedsTap ? 'Enable assistant sound' : 'Enable or restore assistant sound'}</button>}
        {active && mode !== 'voice' && <section className="worker-chat" aria-label="Conversation">
          <h2>Chat</h2>
          <div ref={chatLogRef} className="worker-chat-log" aria-live="polite" aria-relevant="additions text">
            {messages.length === 0 && <p className="worker-chat-empty">Messages and spoken replies will appear here. You can type your member ID and PIN when asked.</p>}
            {messages.map((message) => <article className={`worker-chat-message ${message.speaker === 'You' ? 'worker-chat-message-user' : ''}`} key={message.id}>
              <span>{message.speaker}</span><p>{message.content}</p>
            </article>)}
          </div>
          <form className="worker-chat-form" onSubmit={sendMessage}>
            <textarea aria-label="Type a message" placeholder="Type a message..." value={draft} onChange={(event) => setDraft(event.target.value)} onKeyDown={(event) => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); event.currentTarget.form?.requestSubmit(); } }} maxLength={2000} />
            <button type="submit" disabled={!draft.trim() || busy}>Send</button>
          </form>
          <p className="worker-chat-note">Typed messages are processed by the voice assistant service. Avoid sharing personal information beyond what is needed for this staging demo.</p>
        </section>}
      </section>
      <section className="worker-card" aria-labelledby="privacy-rights-title">
        <p className="worker-kicker">SAKHI SUTRA ACCOUNT CONTROLS</p>
        <h2 id="privacy-rights-title">Your data and privacy choices</h2>
        <p className="worker-copy">This is separate from the voice assistant. Verifying here does not give Lyzr access to your records. Your PIN is sent to the Sakhi Sutra backend over HTTPS and is not stored in this browser.</p>
        {!privacySession ? <form className="worker-privacy-form" onSubmit={verifyPrivacyIdentity}>
          <label>Member ID<input autoComplete="username" value={privacyMemberId} onChange={(event) => setPrivacyMemberId(event.target.value)} required maxLength={120} /></label>
          <label>Member PIN<input type="password" inputMode="numeric" autoComplete="current-password" value={privacyPin} onChange={(event) => setPrivacyPin(event.target.value.replace(/\D/g, '').slice(0, 8))} required minLength={4} maxLength={8} /></label>
          <button className="worker-button" type="submit" disabled={privacyBusy || !privacyMemberId.trim() || privacyPin.length < 4}>{privacyBusy ? 'Verifying...' : 'Verify and view my data'}</button>
        </form> : <>
          <div className="worker-privacy-request">
            <label>Privacy request<select value={privacyType} onChange={(event) => setPrivacyType(event.target.value)}>
              <option value="access">Request access / copy of my data</option>
              <option value="correction">Request correction</option>
              <option value="withdrawal">Withdraw Sakhi Sutra voice-record access</option>
              <option value="erasure">Request account erasure review</option>
              <option value="grievance">Raise a privacy concern</option>
            </select></label>
            <label>Details (optional)<textarea value={privacyDetails} onChange={(event) => setPrivacyDetails(event.target.value)} maxLength={500} placeholder="Describe the request. Do not include your PIN or any token." /></label>
            <div className="worker-privacy-actions"><button className="worker-button" type="button" disabled={privacyBusy} onClick={submitPrivacyRequest}>{privacyBusy ? 'Submitting...' : 'Submit request'}</button>
              <button className="worker-audio-button" type="button" disabled={privacyBusy} onClick={closePrivacyView}>Close privacy session</button></div>
          </div>
          {privacyData && <details className="worker-data-copy" open><summary>Your Sakhi Sutra data copy</summary>
            <p>This file is created in your browser. Keep it private and delete it from your device when you no longer need it.</p>
            <button className="worker-audio-button" type="button" onClick={downloadPrivacyCopy}>Download my data copy</button>
            <pre>{JSON.stringify(privacyData, null, 2)}</pre>
          </details>}
        </>}
        {privacyMessage && <p className="worker-status" role="status">{privacyMessage}</p>}
        {privacyError && <p className="worker-error" role="alert">{privacyError}</p>}
        <p className="worker-chat-note">Requests are routed to your group leader for review. Withdrawal or erasure review immediately pauses future access to Sakhi Sutra records and attempts to end an active assistant call. It cannot retract data already sent to Lyzr. Some work, settlement, dispute, vote, and tamper-evident audit records may be retained; see the privacy notice for details. This prototype is not a legal certification.</p>
        <p className="worker-chat-note">Privacy or grievance contact: {privacyContact || 'Ask your group leader for the organization’s privacy contact. A designated contact has not been configured for this service.'}</p>
      </section>
      <footer className="worker-footer">For prototype use. Work entries and requests are subject to leader review.</footer>
    </main>
  );
}
