# Worker phone voice demo

The `/worker` page is an installable Progressive Web App (PWA). It opens the saved Lyzr Voice Agent over WebRTC/LiveKit. It is not an APK and does not create a phone number or PSTN call. The Lyzr and Sakhi service keys stay on the server.

## One-time Render setup

### 1. Configure the staging API service

In Render, open the **sakhi-sutra-api-staging Web Service** (not the PostgreSQL resource) and choose **Environment**. Add these variables:

| Variable | Value |
| --- | --- |
| `LYZR_VOICE_API_KEY` | The Lyzr organization API key from Account > API keys. Keep it secret. |
| `LYZR_VOICE_AGENT_ID` | The current voice agent ID from Lyzr Deploy. The screenshot supplied during setup showed `6b1bd924493709a478c89101`; confirm it is still current. |
| `LYZR_VOICE_API_BASE_URL` | `https://voice-livekit.studio.lyzr.ai/v1` |
| `LYZR_VOICE_END_SIGNING_SECRET` | A separate long random secret. Do not reuse either API key. |

Save the variables and manually deploy/restart the staging API service. Wait until Render reports **Live** and check `https://sakhi-sutra-api-staging.onrender.com/health`.

### 2. Deploy the phone web app

After the code is pushed to the `Devansh` branch, create a separate Render web service from the repository Blueprint `render-worker.yaml`. It sets `SAKHI_API_BASE` to the staging API. Wait for the new service's HTTPS URL, then open `<worker-service-url>/worker` on the phone.

The worker service keeps the Sakhi API key server-side for its buyer proxy; it must never be exposed as a `NEXT_PUBLIC_*` value. The FastAPI staging service calls Lyzr and holds `LYZR_VOICE_API_KEY`.

If the organization has approved a privacy/grievance contact, add `SAKHI_PRIVACY_CONTACT` to the worker web service environment (for example, a monitored email plus where to submit a concern), then redeploy. The worker page displays this value. Do not put private credentials in it.

## Install and use on a phone

### Android / Chrome

1. Open the Render worker URL ending in `/worker` in Chrome. HTTPS is required for microphone access.
2. Open Chrome's menu and tap **Install app** or **Add to Home screen**.
3. Launch **Sakhi Sutra Worker Voice** from the home screen.
4. Select **Voice + text**, read the privacy notice, check the session consent box, and tap **Start voice + text**. Allow microphone access when Chrome asks. This keeps the microphone and message box available in the same session.
5. Speak normally. The agent asks separately for consent before accessing member records. Give the staging member ID and PIN only during that test flow; do not use real worker credentials.
6. If the assistant's transcript appears but you hear no audio, tap **Enable assistant sound** and allow sound for the site.
7. Tap **End session** when finished.

### iPhone / Safari

1. Open the HTTPS worker URL ending in `/worker` in Safari.
2. Tap **Share > Add to Home Screen > Add**.
3. Open the new home-screen icon, select **Voice + text**, accept the session notice, and tap **Start voice + text**. Allow microphone access.
4. If the assistant's transcript appears but you hear no audio, tap **Enable assistant sound**.
5. End the session with **End session**.

Choose **Text chat** if you do not want to enable the microphone, or **Voice** for a voice-first session. The chat box remains available during an active session. The combined mode is the simplest way to speak and type without switching sessions.

If microphone access fails, open the HTTPS URL in Chrome on Android or Safari on iPhone and allow microphone access in browser/site settings. Local `http://` addresses on a phone are not secure microphone origins.

## Make phone submissions visible on the laptop dashboard

The worker app, Lyzr Voice Agent tools, and leader dashboard must use the **same staging API and database**. In the dashboard's **Connect** screen on the laptop, enter:

- API base URL: `https://sakhi-sutra-api-staging.onrender.com`
- Service API key: the `SAKHI_API_KEY` from the staging web service's Render Environment settings
- Order ID: `lyzr-staging-test-order`

Sign in as leader. After a phone call:

- Submitted work hours and team counts appear in **Today** as provisional items for the leader to approve or reject.
- A verified worker can ask the assistant where they are assigned. The backend `my_allocation` topic returns that member's recorded stage/team, order label, assignment type, and day range. To expose it in Lyzr, refresh the staging `get_message` tool from the current Voice OpenAPI spec and instruct the agent to call it with `topic: "my_allocation"`; do not hard-code an assignment in the prompt.
- Open disputes appear in **Today** for review.
- Callback requests appear in **Today**; mark one complete after the leader calls the member.
- Voice API activity (consent, verification, message reads, and submissions) appears in **Call log**.
- A question that only reads information does not create an approval item. The dashboard Call log stores event types/outcomes, not the spoken question text, audio, or a transcript.

Only staging/demo members and data belong in this walkthrough. Do not press **Reset demo data** on a shared service unless the team agrees; it clears prototype state.

## Local preview

In the FastAPI process's local `.env` (never commit `.env`):

```dotenv
LYZR_VOICE_API_KEY=your_lyzr_key
LYZR_VOICE_AGENT_ID=your_current_voice_agent_id
LYZR_VOICE_API_BASE_URL=https://voice-livekit.studio.lyzr.ai/v1
LYZR_VOICE_END_SIGNING_SECRET=use-a-separate-long-random-secret
```

Set `SAKHI_API_BASE=http://127.0.0.1:8000` for Next.js, start FastAPI and Next.js, then open `http://localhost:3000/worker`. For the laptop dashboard, serve `dashboard/` at `http://127.0.0.1:8080`, include that exact origin in the API's `SAKHI_CORS_ORIGINS`, and connect it to the same backend/order.

## Prototype limits

- This gives a home-screen app experience without an Android APK build. Voice and text messages use the same WebRTC session and Lyzr agent.
- It uses internet WebRTC audio; it does not provide a dialable phone number or PSTN telephony.
- The dashboard does not store call audio or raw transcript text. The voice API logs activity events, and backend submissions are shown as records for leader review.
- This demo does not authenticate workers before opening the voice session. Keep it limited to the staging environment and test account. A real worker rollout needs worker identity/authentication, abuse controls, privacy/retention policy, and consent review.
- Render's free service may sleep between demos; allow time for its first request to wake up.
