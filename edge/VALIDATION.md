# ERPNext edge validation record

Source and image are recorded in `image.json`; `edge/erpnext` is a real pinned
submodule of `edgez-ai/erpnext`. The GitHub Actions run linked there ran on a
native ARM64 runner, tested 20 Sweden cases, built the fork source, checked its
architecture/imports, initialized MariaDB and a Frappe site with ERPNext and the
Sweden app, and verified the HTTP ping endpoint. The expanded integration check
uses the official setup-wizard fixtures, creates the complete BAS chart, runs
VAT setup twice, posts a real balanced journal in the disposable database, and
checks the authenticated SIE download against its GL entries. The published digest is a Linux
ARM64 image. No emulation is involved. The optional template wrapper workflow
was checked for YAML/shell/source-tag consistency but has not been run remotely;
the deployed image comes from the fork workflow linked in `image.json`.

Template checks: Site typecheck/build, Function's seven tests and syntax check,
infrastructure's four tests and syntax check, Compose normalization comparison,
and shell/Python/Jinja syntax checks passed. The existing Next.js build reports
a dependency security advisory; this change does not update cloud dependencies.

Console checks: 416 unit tests, typecheck, lint and production build passed.
The existing dependency audit reports 14 findings (one critical, 13 high);
`package.json` and `bun.lock` are unchanged from the prior deployed baseline.
The complete `bun run tests` command passed its unit phase but the existing
Playwright preview server exceeded its two-minute startup timeout before any
E2E test ran. A subsequent attempt reached preview startup but the sandbox
refused the listener with `EPERM ::1:4173`. Neither is recorded as an E2E pass;
the actual production branch/selection/status/domain UI was checked separately.

The deployed Console branch selector was checked against both `main` and
`codex/jetson-erpnext`: each displayed the corresponding full commit and reloaded
configuration before allowing deployment. GitHub installation authorization is
still required for managed edge source reads and repository ownership checks.

The isolated CI bootstrap does not certify Swedish accounting compliance or
recipient-system SIE import compatibility. This version uses the complete
upstream **BAS 2024** chart and exports **SIE 4i transaction import files** only.
See the fork's `README.edgez.md` for supported VAT/invoice cases, explicit
rejections, export permissions and source references. Company-specific setup
and postings, recipient SIE import and production backup/restore require
validation with the company's accountant and target accounting system.

Device verification on 2026-12-06: the platform deployed template commit
`1ff5248213399563d14853fd250e841965d1a03f` to the assigned ARM64 Jetson using the
published fork image in `image.json`. All three initialization jobs exited zero;
the nine ongoing application/database/Redis containers remained running, with
the database and both Redis services healthy. The existing unrelated workloads
were preserved. The declared frontend domain was locally approved, obtained
working DNS/TLS, and returned HTTP 200 from `/api/method/ping`. All six actual
login-page assets returned HTTP 200. A nonfinancial runtime PDF probe produced
a valid PDF. The temporary agent background grant was restored to exactly
`inspect`; deploy/admin permissions are not left enabled.

The live checks found and fixed four proxy integration issues: split request
Cookie headers, missing application CSRF headers, Traefik's `wss` protocol,
and empty query markers (`/?`) missing from the signed URI. Browser writes also
needed the signed application's public Host preserved through the management
proxy so its Origin check could stay enabled. Cloud management cookies are still
excluded; no global CSRF/CORS relaxation was made.

Final public verification used
`https://invoice-52d6e3de-erpnext.edge.edgez.biz/` with certificate verification
and browser Origin headers enabled. The exact `GET /?` returned 200. Starting
with that page's Guest cookies, an exact `POST /?` login form returned 200
`Logged In`, retained the Administrator identity, and logged out successfully.
The ordinary login API also returned 200, with Secure/HttpOnly/SameSite=Lax
session cookies; the authenticated Desk and eight referenced assets returned
200. Socket.IO completed the WebSocket opening and authenticated `/frontend`
namespace connection. An invalid CSRF token returned 400 `CSRFTokenError`,
while the valid token allowed an authenticated POST and logout. A foreign Origin
was rejected with 403 by the management protection.

A unique nonfinancial private text file uploaded successfully, downloaded with
its authenticated session, and returned 403 without authentication. Its own
File record was deleted and a subsequent read confirmed 404. The nonfinancial
SEK Currency print endpoint returned a valid PDF (25,303 bytes). No company,
invoice, payment or production ledger entry was created. The existing cloud
site `https://invoice.edgez.ai/` still returned 200 with valid TLS.

Actual cloud rollout sources, all ready at verification:

| Component | Source | Build verification | Ready replicas |
| --- | --- | --- | --- |
| Native API | `c749dae7404c4d827f0e96903c6ae07edb945ea8` | [Full tests and image](https://github.com/edgez-ai/edge-platform/actions/runs/47678280777) | 2/2 |
| Gateway | `275167679d8e1eb71cd5e5f4edc6e676fefebd9b` | [Full tests and image](https://github.com/edgez-ai/edge-platform/actions/runs/47681389604) | 4/4 |
| Console | `e616c450db84099c5d1bf7501f4a09f8a7892706` | [Image build](https://github.com/edgez-ai/console/actions/runs/47679366467), local checks above | 1/1 |

Only gateway source changed after the Native API release. Its final rollout
preserved the running API, Jetson containers and data. Deployment status and
domain/local-approval status were verified in the production Console. The final
resource-select-all control was checked using its visible button, including its
unchecked indicator and disabled Deploy action. No cloud resources were selected
for the actual edge deployment.

Real-company setup, accountant review of invoices/current BAS changes, recipient
SIE import, business-load capacity and production backup/restore remain operator
acceptance steps. This record does not claim those have run. A successful image
build or accepted stack request alone is not public-login verification.
