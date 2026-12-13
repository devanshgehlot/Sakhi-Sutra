# Buyer portal staging setup

The buyer portal is served by the existing Next.js worker service at `/buyer/<token>`. It uses a server-side proxy: the browser never receives `SAKHI_API_KEY`. The buyer URL is a bearer link, so anyone with the full URL can view and act on that one order. Use a random token and share it only with the intended reviewer.

## Render environment

In the Render **Next.js worker web service** (the Node service created from `render-worker.yaml`), set:

| Variable | Value |
| --- | --- |
| `SAKHI_API_BASE` | `https://sakhi-sutra-api-staging.onrender.com` |
| `SAKHI_API_KEY` | The staging API key from the staging FastAPI web service. Mark it secret; do not use a `NEXT_PUBLIC_` name. |
| `NEXT_PUBLIC_USE_MOCK` | `false` |
| `SAKHI_BUYER_LINKS` | JSON object mapping a random URL token to an order ID, for example `{"<random-token>":"lyzr-staging-test-order"}` with a real generated token in place of the placeholder. |

Save and manually deploy/restart the Next.js service. These settings are server environment values except `NEXT_PUBLIC_USE_MOCK`, which only selects the app's real API adapter. Never put the API key or link token in the repository.

## Generate a buyer link token in PowerShell

Run locally in PowerShell. Keep the generated token private and do not paste it into chat or commit it:

```powershell
$randomBytes = New-Object byte[] 32
$rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
try { $rng.GetBytes($randomBytes) } finally { $rng.Dispose() }
$buyerToken = [Convert]::ToBase64String($randomBytes).TrimEnd('=').Replace('+', '-').Replace('/', '_')
$links = @{}
$links[$buyerToken] = 'lyzr-staging-test-order'
$buyerLinksJson = $links | ConvertTo-Json -Compress
$buyerUrl = 'https://<worker-service-host>/buyer/' + $buyerToken
```

Copy `$buyerLinksJson` into the Render `SAKHI_BUYER_LINKS` value and replace `<worker-service-host>` with the existing Next.js Render hostname to form the buyer URL. Treat that URL as a credential. Use a new random token if access needs to be revoked; remove the old mapping from Render and redeploy.

## Staging workflow

1. Confirm the staging API and Next.js service both point to the staging environment.
2. On the leader dashboard, connect to the staging API/order and open **Order health**.
3. Select **Publish sample for buyer**. The backend records a submitted sample state and a ledger event.
4. Open the buyer URL. Confirm the buyer sees order-level information only and can approve the submitted sample. Refresh both views; the status should be `approved`.
5. After the actual delivery in the demo scenario, select **Request buyer delivery confirmation** in the leader dashboard.
6. On the buyer URL, confirm delivery. Refresh both views and inspect the ledger. The backend records the state and a ledger event.

The buyer link cannot create an order, change prices, view member records, or approve an unsubmitted sample. A buyer action is limited to the single order mapped to that token. This prototype records confirmation; it does not verify physical delivery or transfer money. Test on staging data only.
