# Enable Banking account-information integration

The ERP image includes the community Frappe app from
https://github.com/david-loe/enable_banking at the commit in
`edge/erpnext/edgez/enable-banking/UPSTREAM.json`. This is not a ContextForge
plugin. Its AGPL-3.0 source, license and local changes are shipped in the public
ERP fork and inside the image. No runtime source download or manual pip install
is required. Local changes require POST for browser operations that mutate state.

Installation defaults to disabled, with automatic synchronization off and no
application credentials. Existing accounting, HR, CRM and gateway settings are
preserved. The app creates integration fields on Bank, Bank Account and Bank
Transaction. It does not initiate payments or automatically create GL vouchers.

## Configure a Sandbox application first

Open **Enable Banking** from the ERP home application grid as System Manager,
or search for **Enable Banking Settings**. Both the Apps screen and Desktop Icons
mode include this restricted entry, linking directly to the settings page.
It is not an anonymous/public administration endpoint. Enter the application ID
and register this exact URL in the provider application's Redirect URLs, while
retaining any existing URLs:

```
https://<ERP hostname>/api/method/enable_banking.onboarding.callback
```

For **Parent Bank GL Account**, reuse the BAS bank group rather than rebuilding
the chart. The bundled BAS 2024 numbered chart marks the 193 business-bank parent
as `Bank`. Image migrations also repair existing Sweden/SEK charts conservatively:
exactly one active Bank leaf 1930, its original BAS 193 parent with no existing
type, and only Bank leaf children. Custom names/types, mixed children and ambiguous
charts are left for an accountant to review. No accounts or GL entries are created.

Use the existing same-domain HTTPS origin on LAN and public access. A callback
is reachable without an ERP session, but requires a random, expiring, single-use
authorization state; all setup/sync/account mapping APIs retain their role checks.
Do not send keys to CI, repository settings, Compose environment or screenshots.
Use the app's managed private-key method: it encrypts the RSA key with Frappe's
site key in `__Auth`; protect that encryption key and its backups.

For operator/bootstrap automation, `banking/configure-sandbox.py` also accepts
`ENABLE_BANKING_APPLICATION_ID` and `ENABLE_BANKING_PRIVATE_KEY_B64` from its
process environment. The latter is the PEM file encoded as a single Base64 line.
Alternatively `ENABLE_BANKING_PRIVATE_KEY` accepts the PEM with literal `\n`
line separators. Exactly one key source is allowed. Base64 is transport encoding,
not encryption: keep any environment file owner-readable only and outside Git.
The helper validates active Sandbox AIS and the registered callback before
transferring the key over HTTPS to ERP's encrypted-password method. These are
bootstrap-process variables, not values committed to long-running Compose
services or sent to GitHub Actions. Automatic synchronization remains disabled.

**Test Configuration** must report the intended application environment and AIS
service before connecting. The provider API origin remains fixed to its official
HTTPS endpoint. This site stores one active application configuration. Keep
Sandbox credentials and records separate from production; use a separate site
when retaining both environments, or deliberately revoke/remove unmapped Sandbox
connections before changing the active application. Never relabel Sandbox records
as production or map them to a live bank account.

Sandbox bank coverage differs from production. The user's verified Swedish
Sandbox directory currently offers Mock ASPSP but not Lunar. Use the mock bank
for authorization/read tests; it does not prove a production Lunar connection.
No production credentials are needed for that test.

## Production Lunar workflow

Verify the production application's active AIS access and Swedish Lunar business
coverage using the provider directory. Restricted applications can access only
linked accounts; do not request broader availability unless actually needed.
The owner completes the provider/bank login and consent. The app discovers
accounts, which must be explicitly mapped to the correct company's Bank Account
and currency before import. Account matching and mapping are validated server-side.

**Sync Now** imports booked transactions as ERPNext Bank Transaction records for
reconciliation. It uses stable idempotency keys, account locks, overlap windows
and bounded pagination. Failed validation does not advance the successful-sync
watermark. Only after a successful manual import should an administrator opt into
the desired automatic schedule. Expired/revoked consent stops automatic sync and
requires deliberate reauthorization. Financial posting and reconciliation remain
separate ERP actions; public MCP financial tools are not enabled by this app.

## Validation boundaries

ARM64 CI uses generated disposable keys and mocked provider responses, with live
provider requests forbidden during the bank test suite. It checks installation,
private-key encryption and permissions as well as the upstream client,
authorization, sync/deduplication and recovery tests. A passing CI run does not
mean a real bank was authorized. Record actual Sandbox and production results
separately in `VALIDATION.md`, without keys, JWTs, account identifiers or balances.
