# Isolated Lyzr voice staging

`render-staging.yaml` defines a separate `sakhi-sutra-api-staging` web service,
a dedicated Render Postgres database, and a separately generated
`SAKHI_API_KEY`. It does not point at the main service or its database. The
staging Blueprint disables automatic deploys so changes can be promoted only
after review.

## Create the Render resources

After merging the PR, create a Render Blueprint from this repository and select
`render-staging.yaml`. Review the resource names and plans before confirming.
The service URL is `https://sakhi-sutra-api-staging.onrender.com`; its Voice
OpenAPI document is `/openapi/voice.json`. Confirm `/health` and the OpenAPI
`servers` URL show the staging hostname before using any credentials.

Render's free Postgres databases currently expire after 30 days, and a workspace
can have only one active free Postgres database. Free web services also use an
ephemeral filesystem, which is why this staging service uses Postgres. If the
workspace already has its free Postgres database in use, do not change the main
service database: use another authorized workspace or choose a paid staging
database only if its owner approves the cost.

## Create a dedicated voice test member

Install project requirements in a trusted local checkout. In PowerShell, set
the staging environment marker and the **external** connection string copied
from the staging database's Render dashboard, then run:

```powershell
$env:SAKHI_ENVIRONMENT = "staging"
$env:SAKHI_DATABASE_URL = Read-Host "Paste the staging Postgres external URL"
py scripts/provision_staging_voice_member.py --confirm-staging
Remove-Item Env:SAKHI_DATABASE_URL
Remove-Item Env:SAKHI_ENVIRONMENT
```

The script refuses non-Render Postgres hosts, non-staging execution, and an
existing fixture. It creates only one member and its small voice-test order and
team; it does not reset or alter the shared demo database. The generated PIN is
printed once and stored only as a salted hash. Share it with the integration
tester through your team's agreed private channel. Keep the staging API key in
Lyzr's secret/header configuration, not in the OpenAPI document or source code.

Consent and voice requests will change the staging database by design. Use the
staging service URL and staging `X-API-Key` for every test; do not use the
shared service URL or its key.
