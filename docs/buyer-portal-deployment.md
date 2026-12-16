# Buyer portals: milestone review and new order intake

The Next.js worker service hosts two distinct private-link flows:

- **Existing order milestones:** `/buyer/<token>` displays an existing order's public-safe progress and supports sample approval and delivery confirmation. `SAKHI_BUYER_LINKS` on the Next.js service maps token to an existing order ID.
- **New order request:** `/buyer/new/<token>` lets a buyer submit a proposed item, quantity, deadline, optional per-piece offer, and note. `SAKHI_BUYER_ORDER_INTAKE_TOKENS` on the FastAPI service maps that token to the buyer name. The backend creates a pending request, not an accepted/contracted order. The leader can accept it into a draft order or send a negotiation response. Buyer can refresh the status using the same capability link.

Both links are bearer credentials: anyone with the full URL can use the scoped portal. Generate high-entropy tokens, share privately, and revoke by removing their mapping and redeploying. Do not place tokens in source control, screenshots, analytics, or public chat.

## Render configuration

### FastAPI staging service

In the **sakhi-sutra-api-staging Web Service** Environment (not the PostgreSQL resource), configure:

| Variable | Value |
| --- | --- |
| `SAKHI_BUYER_ORDER_INTAKE_TOKENS` | JSON map of random token to buyer display name, e.g. `{"<random-token>":"Little Scholars School"}` |

Keep the map private. The existing `SAKHI_API_KEY` must remain configured on this API service.

### Next.js worker service

In the **sakhi-sutra-worker-voice Web Service** Environment, configure:

| Variable | Value |
| --- | --- |
| `SAKHI_API_BASE` | `https://sakhi-sutra-api-staging.onrender.com` for staging |
| `SAKHI_API_KEY` | The API key from that same staging FastAPI service; secret, server-only |
| `NEXT_PUBLIC_USE_MOCK` | `false` |
| `SAKHI_BUYER_LINKS` | Optional JSON map for existing-order milestone links, e.g. `{"<other-random-token>":"lyzr-staging-test-order"}` |

The buyer intake token map does not go on the worker service; it is checked by FastAPI. Save settings and manually deploy/restart both services because the Render blueprints have auto-deploy disabled.

## Generate a private token in PowerShell

Run locally and do not paste the token or generated JSON into a public channel:

```powershell
$randomBytes = New-Object byte[] 32
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
try { $rng.GetBytes($randomBytes) } finally { $rng.Dispose() }
$buyerToken = [Convert]::ToBase64String($randomBytes).TrimEnd('=').Replace('+', '-').Replace('/', '_')
$buyerMap = @{ $buyerToken = 'Little Scholars School' } | ConvertTo-Json -Compress
$buyerUrl = 'https://<worker-service-host>/buyer/new/' + $buyerToken
$buyerMap
$buyerUrl
```

Put `$buyerMap` in the FastAPI service's `SAKHI_BUYER_ORDER_INTAKE_TOKENS`. Replace `<worker-service-host>` with the Render hostname for `sakhi-sutra-worker-voice`, then privately send `$buyerUrl` to the buyer. Use a separate random token for the old milestone link and its `SAKHI_BUYER_LINKS` map.

## Review and negotiation workflow

1. Buyer opens `/buyer/new/<token>` and submits the proposed order details. The portal says clearly that submission is a proposal only.
2. Leader signs in to the public dashboard and opens **Buyer orders**. Requests appear pending and identify the source buyer.
3. Leader can accept the request as a **draft** order or send a negotiation message and optional counter-offer. Acceptance does not finalize group rules, quote, or contract; leader/group continue through the normal quote and approval process.
4. Buyer refreshes the private intake link to see pending, accepted-as-draft, or negotiation response. When a leader sends a counter-offer, the buyer can accept it (creating a draft order at that amount for group review) or submit a whole-rupee counter-offer with an optional message. The leader sees that response under **Buyer orders** and can accept the buyer's amount into a draft or negotiate again. The intake link status and decision endpoints are scoped to the same capability token. Negotiations do not create a final contract or confirm final terms.
5. Existing-order sample and delivery milestones continue to use `/buyer/<token>` and are not the new-order intake flow.

The browser calls a Next.js server proxy. That proxy holds `SAKHI_API_KEY`, forwards the capability token as `X-Buyer-Intake-Token`, and never returns the API key to the browser. API writes are persisted and ledgered. Do not use real purchase commitments or personal data in this prototype without the required business, privacy, and security review.
