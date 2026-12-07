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


Browser JavaScript follow-up: the HTTP form checks above did not execute the
page's JavaScript. An actual Chrome check subsequently found `frappe.ready is
not a function`: the management UI's CSP was inherited by the independent ERP
origin and blocked Frappe's inline bootstrap/login scripts. This was an
acceptance gap in the earlier HTTP-only login check.

The scoped fix is in management fork commit
`f3ac29e5d33583435b4a777e5e67a90b294c2178`, pinned by platform commit
`210054143dad9dc4945504ae5672d6e249837fa3`. Regression tests cover upstream CSP
and report-only preservation, framework responses without their own CSP,
forged-attestation rejection and the unchanged management-origin sandbox.
[The full release workflow](https://github.com/edgez-ai/edge-platform/actions/runs/47686955543)
passed management, gateway/platform and SQL integration checks. Its immutable image
`sha-210054143dad9dc4945504ae5672d6e249837fa3@sha256:a3e84c0a2478d16c299f64f5d0bff15f7f3d37db1b4f81e8f6a024008e1cc558`
was rolled out to all three management replicas. The ERP response no longer
inherits management CSP, while the management status response retains its CSP.
The management UI's CSP and CSRF controls are not globally disabled.

Actual Chrome verification then confirmed the user signed in under their email
and completed company setup. Read-only server checks found `setup_complete=1`,
one company, 1,894 accounts, one fiscal year and five warehouses. The email user
has read/write/create access to Company, Sales Invoice and Account. No roles,
passwords, company records or financial entries were changed during diagnosis.

The earlier generic permission popups were proxy-level denials, not missing
company roles. The installed Frappe source uses HTTP `QUERY` for list and number
card requests (`frappe/list/base_list.js`, `frappe/widgets/number_card_widget.js`).
The current Jetson agent supports QUERY and its binding explicitly includes it.
The platform/template whitelist update preserves that reviewed method.

Agent audit also confirmed 429 denials at the old 120-request limit. On 7 December
the user explicitly approved increasing only this application's limit to 1,200
requests/minute. The local policy read-back confirmed revision 27, limit 1,200,
QUERY retained and background permissions still exactly `inspect`. Actual Chrome
verification then loaded the company's Sweden/SEK row and the complete Home
charts/cards without the prior permission popup. No company or user was reset.

HR/CRM image follow-up: fork revision `7114833` locks official HRMS 16.60.2 and
Frappe CRM 16.7.0 archives by full commit and SHA-256. The native ARM64 build and
isolated upgrade tests in
[run 47789244270](https://github.com/edgez-ai/erpnext/actions/runs/47789244270)
have passed: an existing full-BAS company/accounts remain unchanged, database
backup is retained, HRMS/CRM doctypes and SPA assets exist, and a second initializer
run succeeds. That first check inspected built SPA HTML but did not request its
referenced resources through Nginx. Production browser acceptance caught missing
HRMS/CRM public-asset symlinks: CRM's entry script returned 404. The subsequent
image fix links both apps' public directories before building and adds HTTP
checks for every app script, module preload and stylesheet referenced by the
built pages. No manual app download or install has occurred on the Jetson.

## Declarative limits and GitHub connection follow-up (7 December)

Platform `f435d021da5bfc7075c0babc21638ef4fa87146a` adds generic optional domain
rate configuration (default 120, valid range 1–60,000) and explicitly accepts
QUERY. It does not hardcode an ERPNext domain or a 1,200-request platform default.
The invoice definition declares its own eight methods and 1,200 limit; the
installer checks the returned configuration and rejects silently dropped values.
The five infrastructure tests and syntax check passed.
[Release 47790526670](https://github.com/edgez-ai/edge-platform/actions/runs/47790526670)
passed all tests and published the image. All four gateway replicas run that
revision. The resulting local binding is approved with rate 1,200, QUERY, the
frontend service on port 8080, a 50 MiB body limit and a 120-second timeout.

Native API `7fde8b7c49e69b418866ab5997ba2478bd408ff6` also fixes refresh of
expiring GitHub App user tokens stored as non-personal installations. SQL-backed
tests cover concurrent rotation, refusal and transient failures for both OAuth
families. Refusal retains the family marker so repository reads cannot fall back
to broader App-only access.
[Release 47797467860](https://github.com/edgez-ai/edge-platform/actions/runs/47797467860)
passed, and the published image digest is
`sha256:ff3cfe09e2a2f6fb70ef2fbbafb5f48226727c524029cbd7374f38d35834fe89`.
Both production API replicas run this revision. An authenticated Chrome session
read the authorized repository, branch and exact template commit successfully;
an anonymous installations request still returned 401 `general_unauthorized_scope`.
Production credentials were not artificially expired to force refresh; that
failure path was exercised by the SQL integration tests.

## HR/CRM production acceptance (7 December)

The final fork source is `aba90b1a372a5d28e5f6c5ae42219888de6bd60e`, pinned by
template deployment commit `bc9ff9fd942a60ce5a7b7795e798860c1eb61c68` on
`codex/jetson-erpnext`. [ARM64 release 47801126187](https://github.com/edgez-ai/erpnext/actions/runs/47801126187)
passed the 20 Swedish export tests, existing-company upgrade/backup/rerun tests,
real GL-to-SIE integration and Nginx HTTP checks for the HRMS/CRM SPA resources.
Its published immutable image is
`docker.io/jasonhao123/erpnext:sha-aba90b1a372a5d28e5f6c5ae42219888de6bd60e@sha256:8c20012d25b78ecfd239d7988ab871f763d0b5d268b609221370e8107b46a5b6`.
Docker Hub advertises only `linux/arm64` for this image; the actual Jetson image
inspection also reports ARM64 and the exact fork revision. The registered Gitlink
and matching image/source metadata passed `edge/prepare-build.sh`; the five
infrastructure tests and syntax checks passed after updating the pin.

Deployment used the production Console's authorized repository/branch workflow,
the unique `jetson1` server (ID 4), and no selected cloud resources. Existing ERP
application processes were stopped before the image-owned init job backed up
the database and public/private files, then migrated the existing site. The job
exited 0, all application services started, and Console reported Running for the
exact template commit above. An earlier attempt was canceled by approving the
domain while Compose was still active: agent policy updates cancel active
operations. Initialization finished safely, and retry completed. Later upgrades
must reconcile/approve policy before starting Compose, then restore temporary
permissions after deployment has finished.

Read-only production checks after the final upgrade found the same company hash,
one company, 1,894 accounts, three users and zero GL entries, sales/purchase
invoices or payments. Frappe, ERPNext, Sweden, HRMS and CRM are installed;
maintenance mode is off and both image upgrades' database/files backups remain
in the existing private site volume. No production financial or HR/CRM business
records were created by these checks.

Actual authenticated Chrome acceptance loaded the HR employee list, CRM home,
lead list and deal list without permission popups or browser script errors.
The CRM's optional email onboarding was skipped with telemetry left unchecked;
no mailbox, import or team invitation was configured. The previously missing
CRM entry script now returns HTTP 200 `application/javascript` publicly. Cloud
`https://invoice.edgez.ai/` still returns HTTP 200. The application remains at
`https://invoice-52d6e3de-erpnext.edge.edgez.biz/`, with HR in the launcher and CRM
at `/crm`. The local domain binding retains QUERY and 1,200 requests/minute.
Temporary deploy/admin authority was restored to exactly `inspect` (revision 32),
and the durable fallback rollback timer was stopped and disabled.

This verifies deployment and module navigation, not Swedish payroll setup,
production business workflows, an accountant's acceptance or a restore drill.
Swedish localization remains the documented BAS 2024/VAT/invoice/SIE 4i scope;
bank/tax integrations and Swedish payroll rules are not configured.
At that earlier acceptance, the Jetson agent still rejected percent-encoded paths: a read-only
request to the CRM UI's `/crm/data-import/doctype/CRM%20Lead` link returned
HTTP 400 `noncanonical path`. Therefore CRM import/deep-link compatibility is a
remaining agent limitation; successful list navigation does not validate those
paths or every business workflow. No agent path-validation rules were weakened
as part of the image upgrade.


## Agent-owned LAN HTTPS and ERP Control acceptance (7 December)

Template deployment `6eec10aaa608f67dc038f484bc9a0092c6f7aa7d` pins ERP fork
`cc8674f8954d499381e9cb0ccae951e155416b03` and its immutable ARM64 image in
`image.json`. [ERP release](https://github.com/edgez-ai/erpnext/actions/runs/47816859736)
passed existing-site backup/upgrade/rerun, real GL-to-SIE, HR/CRM assets and the
new admin-only Control page checks. Compose normalization exactly matches
`stack.json`; the seven infrastructure tests and syntax checks pass.

The production Console deployed only the ERP workload to the unique Jetson
from that exact template commit and reported Running. Init backed up database,
public/private files and configuration, installed baked EdgeZ Control and migrated
successfully (exit 0). All six application processes are running, database and
Redis are healthy, maintenance is off. Counts remain one company, 1,894 accounts,
three users and zero GL entries, sales/purchase invoices or payments. Twelve
backup files remain in the private site volume. No production business records
were created by this acceptance.

Device Agent source `1c7fb6499eea3390a06f7d7237f5ffcfc98162b5` passed
[race/integration and dual-architecture CI](https://github.com/edgez-ai/agent/actions/runs/47817321596).
Its ARM64 binary was packaged over the device's existing runtime as
`edgez-agent:sha-1c7fb6499eea3390a06f7d7237f5ffcfc98162b5`, preserving Agent
identity, data and authorized Docker networks. The first container-create attempt
failed on the device's older Docker networking API and restored the old Agent;
the corrected install joined networks separately and passed. The stopped old
container is retained for rollback. The device-wide listener publishes only
`192.168.12.136:443` to its internal HTTPS port. No project TLS proxy was deployed.

The cloud broker's [tested release](https://github.com/edgez-ai/edge-platform/actions/runs/47812752244)
serves only the ERP-specific certificate Secret through authenticated HTTPS.
Anonymous fetch returns 401. HTTP-01 issuance succeeded for the exact ERP
hostname; the certificate expires 7 March 2027. The existing cloud wildcard was
not exported or replaced. Agent initial sync and trusted LAN TLS were verified;
hourly refresh and atomic renewal are implemented and covered by tests, but a
future live ACME renewal has not yet occurred.

The user executed the prepared Mac hosts helper with local sudo authorization.
It preserved the original file at
`/private/etc/hosts.edgez-backup-20261207-134333` and added only the ERP hostname
pointing at `192.168.12.136`. System resolver and a normal hostname TLS connection
both reach the Jetson with the exact-domain trusted certificate. `nslookup`
still returns the public address because it queries DNS directly, bypassing hosts.
Remove only the marked `# EdgeZ ERP LAN test` line with Mac administrator rights
to return this Mac to public DNS; flush the DNS cache afterward. Other LAN
clients need their own mapping or a router DNS override.

Authenticated acceptance through both the LAN IP and saved public cloud IP passed
login, Secure+HttpOnly session cookie, identity, CSRF rejection, QUERY list reads,
CRM's escaped-space import URL and authenticated Socket.IO WebSocket. Test
sessions logged out. Backend `FORWARDED_ALLOW_IPS=*` fixes Gunicorn's default
loopback-only trust for the private frontend; backend has no host port. This
supersedes the earlier encoded-path limitation above. Public cloud ERP and the
original cloud staff website both return 200 independently of the Mac hosts map.

The actual browser loaded `/desk/edgez-control` under the existing ERP account,
refreshed project-scoped device/domain status and reported no JavaScript errors.
A locally approved single-use code paired ERP with its assigned Agent over
pinned, hostname-verified device TLS. The revocable project credential is stored
using Frappe Password encryption; no global Agent admin token leaves the device.
Guest configuration access was denied. Device management remains System Manager
only and delegated approvals remain confined to this project's bindings.
The gateway configuration UI loads and correctly shows Not configured:
At that acceptance ContextForge itself was not deployed; the later container
acceptance below supersedes that runtime status. A ChatGPT MCP connection remains
unconfigured.

Both durable rollback timers are stopped/disabled after acceptance; background
permissions are restored to exactly inspect (revision 34). Routine ERP login and
device status need no deploy/admin grant. This is runtime acceptance, not a
business workflow certification or backup restore drill.


## ContextForge container acceptance (7 December)

Before adding the gateway, annotated baseline tag
`invoice-lan-control-2026.12.07` was pushed at
`c5e85c024e25388e93b5efa0fac944878a32b3ae`.

The gateway uses IBM ContextForge v1.1.2's exact ARM64 manifest
`sha256:89fef07ae5cda6f3e71f2c5d2fc3e9b003b63fd6f5f19f90912363a8afece126`
(upstream source `ddc60dad6a825646bfb149c72d9d835fac80fceb`). The wrapper adds only
a private persistent data directory and runtime-generated secrets, not live
credentials or an alternate application implementation.
[Native ARM64 build and runtime checks](https://github.com/edgez-ai/template-invoice-system/actions/runs/47831647701)
passed and published the digest pinned in `contextforge/image.json`:
`ghcr.io/edgez-ai/invoice-contextforge:sha-daddbc53bc52803c6a4b7472336e28f838eb3000@sha256:c1cb55961fb07a95ceb9bcab14e6934638127016a0375824cedbe5724eb2e79c`.
The first CI attempt exposed the upstream loopback-only listener default. Setting
HOST to the container network fixed it; no host port was published.

The device independently imported the official runtime natively on ARM64. The
wrapper ran as UID 10001, with owner-only secrets, HTTP health 200, anonymous
/tools and MCP requests denied with 401, and unchanged secrets after an actual
container restart. Its independent SQLite/secret volume also survived the later
platform stack recreation. This is acceptance on this Jetson; upstream README's
ARM64 production caveat and the single-worker/SQLite limits remain documented in
`contextforge/README.md`.

ERP's original prototype requested /version, which ContextForge protects as admin
diagnostics. A tools.read token correctly failed there. The rejected probe token
was revoked (zero active credentials left from that probe). The fork now checks
/health and /tools, preserving the narrow credential rather than granting admin
diagnostics. Fork `b87d6cdf1a7feebb66c281294bc5be8f43e623f0` and
[its ARM64 release](https://github.com/edgez-ai/erpnext/actions/runs/47833622495)
passed Sweden export, installed-app imports, real site bootstrap, backup,
existing-company upgrade/rerun, HR/CRM assets and GL-to-SIE integration. The
control-only recipe reuses the accepted cc8674f runtime and copies the fixed fork
and Control source; no application dependency or frontend build changed. Normal
full builds remain available through edgez/Dockerfile.
The published and deployed ERP image is
`ghcr.io/edgez-ai/erpnext:sha-b87d6cdf1a7feebb66c281294bc5be8f43e623f0@sha256:af3933ebfa1e9e1505692eabbbecba65a15bdfbf68b43eb84079c51a4d5e4fcd`.

The organization initially prohibited public packages. The user explicitly
approved enabling public-package creation and publishing invoice-contextforge,
then separately approved the new ERP fix package. Both package settings were
updated and anonymous pulls verified. No GitHub administrator credential was
stored on Jetson. Other package settings and existing private package visibility
were not changed. Published images contain no runtime-generated passwords/keys.

Production Console deployed template commit
`bb79b17371b9067083085a5d939f0fdf83a51737` to the unique assigned jetson1,
with all cloud resources unchecked. ERP was quiesced for image-owned backup and
migration; init exited 0 and Console reported Running. Actual inspection verifies
13 scoped containers: nine ERP init/process containers at the new immutable ERP
image, ContextForge at its own immutable image, and the unchanged MariaDB/Redis
services. Both application images inspect as ARM64. Gateway is healthy and has
no published host ports. Compose normalization, registered Gitlink/source-image
validation, eight infrastructure tests and syntax checks pass; the three gateway
secret lifecycle tests pass as well.

The reviewed configure-erp.py helper created a 90-day tools.read API credential,
verified tool reads succeed and API-credential listing is denied, and saved it
using Frappe Password encryption. A failed ERP connection rolls back settings and
revokes the new token. The helper does not transfer the bootstrap password or
signing/encryption keys out of the gateway. The actual browser under the existing
ERP account shows Connected and retains project-scoped device access at revision
38. A fresh management page has no script errors. An existing tab recorded
transient Socket.IO polling failures during rollout; fresh-page and authenticated
WebSocket acceptance passed after service recovery.

Final authenticated tests on both LAN and saved cloud IP passed login,
Secure+HttpOnly session, QUERY, escaped-space CRM links, invalid-CSRF rejection,
Socket.IO and logout. No business records were created. The original cloud staff
site remains HTTP 200. Production counts remain one company, 1,894 accounts,
three users and zero GL entries, sales/purchase invoices or payments; sixteen
private backup files remain. Existing users/passwords were not reset.

Agent still owns local HTTPS and certificates; the gateway remains internal at
contextforge:4444. No separate project TLS proxy or shared wildcard key was
introduced. Both rollback timers are inactive and the deployment timer is
disabled; temporary authority is restored to exactly inspect (revision 38).

**Container and ERP management integration are accepted. There are currently zero
registered tools: ERP tool registration, a public MCP binding and ChatGPT
connection/authorization are not configured by this change.**

## LAN-only Agent management API (7 December, subsequent update)

Agent source `b29353871d4148d9a10206e870066bf2b7480023` passed the local
race suite and [dual-architecture CI](https://github.com/edgez-ai/agent/actions/runs/47849481377).
The ARM64 artifact was SHA256-checked and installed on the assigned Jetson with
fenced rollback. An initial attempt omitted the loopback binding used by the
owner's local helper and automatically restored the previous Agent. The corrected
installation retains loopback and the device LAN address, with no wildcard
management binding: port 9081 is published only on `192.168.12.136` and `127.0.0.1`.
The existing Agent-owned LAN application HTTPS listener remains unchanged.

The local management handler rejects public, malformed and link-local TCP peers
before serving UI, pairing or integration APIs. Tests cover IPv4, IPv6 ULA,
IPv4-mapped addresses, valid/invalid authentication and forged forwarding headers.
Only the actual TCP peer grants LAN eligibility. A public proxy/NAT that masks
remote clients as local peers must never be placed in front of this listener.
This is separate from the signed cloud tunnel and its local authorization policy.

Device checks confirmed the new Agent image, exact port bindings, authenticated
owner access, and unauthenticated LAN API HTTP 401. ERP login, Secure/HttpOnly
session, QUERY, escaped CRM paths, CSRF rejection and authenticated WebSocket
passed independently through LAN and the saved public IP. No business records
were created. Background permissions remain exactly `inspect` at revision 38;
the Agent rollback timer was disabled after acceptance. Public-source denial is
covered by the handler tests, not a claimed test from an external Internet host.

## Maintained ContextForge Web UI and first-level app (7 December)

Production Console deployed template commit
`28eb379995fe9d8be428cd475598b71e9848ada4` to the assigned jetson1, with all
three cloud resources unchecked. The ERP image is pinned to fork commit
`49fe8acd7b130d06157934ff06619265ed0c26aa`, digest
`sha256:66b04c0d0eff44accbae51322c22f92901da1d7af612bb5e18f1ff562ab787d8`.
[ERP ARM64 integration CI](https://github.com/edgez-ai/erpnext/actions/runs/47867537353)
passed Swedish localization, HR/CRM upgrade, backup/migration, legacy Page
migration, encrypted credential retention, app permissions and BFF isolation.

The maintained successor UI is upstream v0.3.2 at
`48fa90958f18655ec4a18ecfa3398308f7f69a2d`, with our deterministic mount-prefix
adapter. The deployed UI image is `web-ui-sha-b13c1ff4f95d25f8551682a597595b889e7286a9`
in the existing invoice-contextforge package, digest
`sha256:bf4c92838743fcfb97b4b56fec1d6cbf37e6a16f704af9f14b8164c3e8b892a1`.
[UI ARM64 browser CI](https://github.com/edgez-ai/template-invoice-system/actions/runs/47868408404)
passed login, navigation, deep reload, assets, session and production cookie
checks. ERP integration CI used the preceding functionally identical UI image;
the final UI image adds license/third-party notices. The exact final ERP/UI pair
was subsequently accepted on Jetson. Both actual running images inspect as
linux/arm64. The legacy bundled UI is disabled; the gateway API remains v1.1.2.

There are now fifteen scoped services, including a separate Node UI/BFF and its
dedicated persistent Redis. Neither publishes host ports. The BFF keeps API JWTs
server-side; browser cookies are opaque, Secure, HttpOnly and scoped to
`/contextforge/`. Managed credentials remain encrypted in Frappe, not exported to
the Mac. Every UI/API request still requires an ERP System Manager session.

The cloud cookie fix is Portainer source
`1e95c48fda20823f195a922266d599d347d2d581`, parent build
`b70abc40974a04ab893cf53fc67d27e0410bfe73`.
[Targeted race/signature tests](https://github.com/edgez-ai/edge-platform/actions/runs/47867671776)
passed. The production **edge-management StatefulSet**, all three replicas,
runs the management-specific image at digest
`sha256:ce7b8d8ae4a4dfb6c4f30c743709eb2b716bb206605c5316ef92adfcc66ccce5`.
It replaces only the management binary over its exact existing runtime base.
An initial update targeted the outer gateway instead; that gateway was restored
to its original image before the correct management service was updated.
The resulting proxy preserves narrower application cookie paths and strips
upstream cookie domains while retaining Secure/HttpOnly/SameSite protections.

Image-owned backup/migration exited 0 and Console reported Running. Device
inspection confirms all seven apps installed, Page.module ContextForge, managed
password retained, one company, 1,894 accounts, three users and zero GL entries,
sales/purchase invoices or payments. Sixteen private backup files remain after
the upgrade. No business records were created or existing credentials reset.

Real Chrome shows **ContextForge as its own first-level ERP homepage app**,
separate from EdgeZ Control. `/desk/contextforge` opens the React v0.3.2 UI;
Tools navigation and `/contextforge/app/tools` refresh work without script errors
or the retired UI banner. Independently pinned LAN and public-IP HTTPS probes
passed managed launch, UI/assets/tools, session DTO without JWT, cookie path and
flags, CSRF rejection, private device status and denial after ERP logout.
An initial probe during UI startup returned 417; the ready-state repeat passed.
Both paths also passed ERP login, QUERY, escaped CRM paths, CSRF rejection and
authenticated WebSocket. The original cloud staff site remains HTTP 200.

Agent continues to own HTTPS/certificate routing. Management port 9081 remains
bound only to loopback and the Jetson LAN address. Temporary deployment authority
was restored to exactly inspect at revision 42; its rollback timer is inactive
and disabled. There are still zero registered ERP tools: public ChatGPT MCP
authorization and tool registration are not implied by this UI deployment.

## Full-page first-level navigation and Plugins (7 December, subsequent correction)

The owner's screenshot clarified that the outer ERP sidebar plus embedded
ContextForge sidebar was still a second navigation layer. The launch Page now
performs the same protected POST/session exchange and replaces the whole tab with
`/contextforge/app/`; it no longer creates an iframe or surrounding management
description/buttons. The existing first-level app entry remains the starting
point, and browser Back returns to ERP without re-entering the launch bridge.

Console deployed template `84388045ef3c7c78a8cef23fd89e7c3f57be7718` to jetson1,
with all cloud resources unchecked. ERP fork/submodule
`5d908d405ebc943d85b59538c3dd7337a279c608` passed
[native ARM64 and full integration CI](https://github.com/edgez-ai/erpnext/actions/runs/47874717629),
including Sweden, HR/CRM migration and BFF authorization. Its deployed image
digest is `sha256:ea282e59b7e89872e94c71607fc45a40bfb03b4b011f2ac4035f4c7b8572ac73`.

The plugin subsystem is now explicitly enabled. Gateway build
`c359d2395679c0e44ad2d88aa6851550711a2568`, digest
`sha256:8d433f8fa00ab8ea2483f1c04e89d7417ca1e0efc007d9a0ef63224c3c91af0d`,
passed [ARM64 runtime/restart/plugin checks](https://github.com/edgez-ai/template-invoice-system/actions/runs/47875043264).
The image packages the pinned upstream catalog with individual sample policies
disabled. RBAC/auth-header overrides remain disabled. This enables discovery and
plugin infrastructure, not all sample filters or arbitrary third-party code.
Seven infrastructure tests, syntax checks, source/gitlink consistency and three
gateway secret-lifecycle tests passed locally.

Image-owned backup/migration exited 0; Console reported Running. Real Chrome
opened the first-level ERP app and reached the full ContextForge page, with zero
iframes and no script errors. Plugins displayed 44 catalog entries instead of
the globally-disabled notice. Back navigation returned to the ERP homepage;
reopening the app worked. Device-local acceptance verified the subsystem is
enabled, catalog nonempty, no sample policies activated and anonymous API denied.
Separate LAN/public-IP probes passed managed login, assets/tools/plugins API,
opaque Secure HttpOnly scoped cookies, CSRF denial and ERP logout isolation.
ERP login, QUERY, CRM escaped paths, invalid-CSRF rejection and authenticated
WebSocket passed on both paths after deployment.

Counts remain one company, 1,894 accounts, three users and zero GL entries,
sales/purchase invoices or payments. Managed encrypted credentials remain present;
twenty private backup files exist after this upgrade. Temporary permissions were
restored to exactly inspect at revision 44 and the rollback timer is inactive
and disabled. Agent's LAN management and HTTPS ownership were not changed.

## Enable Banking package and Sandbox setup (7 December)

Template `915d553bad7471a2678cb410bb046cb69613ae6c` deployed ERP fork
`2774de50d1a273f61b0dfe26f336ccb51f53d291` to jetson1, with cloud resources
unchecked. The immutable ERP image digest is
`sha256:cc5ff691aeff2eca1aa918fe1fee41c1eefa75d002224f766cca2545eb6e6bb3`.
[Native ARM64 CI](https://github.com/edgez-ai/erpnext/actions/runs/47882285434)
passed 20 Sweden tests and 122 provider-mocked banking tests, app installation,
real Frappe RSA-key encryption/Guest denial, migration and the existing HR/CRM
and ContextForge acceptance. Provider network requests are forbidden inside the
banking suite; no user bank credentials were supplied to GitHub Actions.

The image vendors the community Enable Banking app at upstream
`3202ab039d13f87535fbaf51ba4b39a6e0bff324`, including AGPL source/license.
Browser mutation methods require POST. Installation defaults to disabled with no
key. Device backup/migration exited 0 and Console reported Running. Temporary
deployment authority was restored to exactly inspect at revision 46; the timer
is inactive/disabled. Both LAN and public ERP login, QUERY, escaped CRM paths,
CSRF rejection and authenticated WebSocket passed after upgrade.

The owner provided Sandbox credentials and approved adding this ERP's exact
callback to that Sandbox application, retaining the original callback. The
provider API verified active SANDBOX/AIS and the callback whitelist. The real
production application was not modified or used. Its console lists a Lunar
association, but this is not a production transaction-read acceptance result.

The owner also requested environment-string input. A private operator env file
was created outside Git with mode 0600; Base64 round-trip/RSA parsing passed.
The setup helper accepts Base64 or escaped-newline PEM from process environment,
verifies SANDBOX before configuring ERP, and transfers the key over HTTPS into
Frappe encrypted storage. The actual env-based setup and browser **Test
Configuration** both succeeded. Automatic sync remains off. No key/JWT is in
the image, Compose, repository, CI or these records.

The Swedish Sandbox directory does not list Lunar. A clearly named Mock ASPSP
test account and two wholly synthetic SEK booked transactions were created in
the provider's Sandbox. ERP's flow additionally requires a Bank-type group, so
an explicitly named temporary Sandbox group was created for the authorization
test. No Bank Transaction or GL Entry was created in ERP. The browser reached
the provider's Sandbox consent page; accepting its service terms requires the
owner's explicit confirmation. **End-to-end provider authorization and transaction
reads are still pending that confirmation.** The temporary group and pending
test authorization must be cleaned up after this test, without touching unrelated
accounts. See `BANKING.md` for the one-active-application/site boundary.

## Actual Sandbox authorization/read/import acceptance (subsequent approval)

After the owner explicitly accepted the Sandbox-only service terms, the older
provider request failed to update its authorization status. A fresh request with
the same Mock ASPSP/business/one-day scope completed: the browser returned to an
AUTHORIZED ERP connection with one discovered synthetic SEK account. Production
Lunar credentials and account access were not used.

Inside the existing ERP container, the packaged client rechecked SANDBOX and read
the two specifically identified synthetic booked entries from the provider. A
temporary mapping was exercised within a database transaction with commits
explicitly forbidden: first import created two Bank Transactions; the second
created zero and reported two duplicates. No GL Entry was generated. The entire
import/mapping transaction was rolled back and baseline counts were rechecked.
Thus this verifies actual provider reads and actual database deduplication,
without retaining test financial records in the business site.

The provider Sandbox session was then revoked through the app lifecycle action.
The scoped temporary connection, discovered account, authorization records and
Sandbox Bank group were removed. Counts returned to one company, 1,894 accounts,
three users and zero Bank Accounts, Bank Transactions, GL Entries, invoices and
payments. The provider's clearly named synthetic account/data remain in its
Sandbox for future tests. Encrypted Sandbox settings remain available in ERP;
automatic synchronization stays disabled. Config form GET/POST responses both
report the configured-key flag as integer 1; Frappe's read-only visual checkbox
uses the `disabled-selected` formatter class rather than a native checked input.

## Final synchronization-route protection and recovery acceptance

Fork `a6baca7efa76f14f54df7e8419c2ff194328c1b0` also requires POST on the
three refresh/sync wrappers in `enable_banking.sync`. Its
[ARM64 CI](https://github.com/edgez-ai/erpnext/actions/runs/47891463252)
passed the 20 Sweden and 122 banking tests plus real authenticated HTTP checks
that GET cannot start any of these three mutations. Console deployed template
`b31b46811fd34873c9bd4394991e783cf03c248b`; final ERP image digest is
`sha256:85fdac532a9e03c182799113f807aeac1e6b41b4cb85bcb818487cb62018b61d`.
Backup/migration exited 0 and Console reported Running.

The owner observed `approved container unavailable` during the deliberately
quiesced ERP rollout. Direct inspection confirmed the host and Agent had not
stopped: the host had been up for 23 days and Agent for four hours. ERP application
workers resumed after migration. Refreshing the owner's actual error tab restored
the Bank Account page, and the settings page opened normally. A subsequent
owner-requested browser click on Sync Now visibly returned `Queued 0 account(s).`:
the test connections had been revoked/removed, leaving no authorized mapped
accounts. This was not a completed production import.

Independent LAN/public-IP probes passed the three bank GET denials, configured-key
status and active Sandbox configuration after upgrade. ERP login, Secure/HttpOnly
session, QUERY, escaped CRM paths, CSRF rejection and authenticated WebSocket also
passed on both paths. Final counts remain one company, 1,894 accounts, three users
and zero Bank Accounts, Bank Transactions and GL Entries. Sandbox encryption is
retained and automatic sync is off. Twelve private backup files exist after the
latest backup/retention run. Temporary authority is exactly inspect at revision
48; the permission timer is inactive and disabled. No production application
callback, key, bank consent or account mapping was changed by this acceptance.

## Bank chart defaults and visible entry — image acceptance

ERP fork `98aeb200f00c9a9ea94934a33b0787c9d86804dc` passed native ARM64
workflow `47898077057` and published the digest pinned in `edge/image.json`.
24 Sweden unit tests and 122 provider-mocked banking tests passed. The disposable
Frappe stack verified that the fresh BAS chart exposes the 193 bank parent, an
old blank parent is repaired on repeated migration without creating accounts,
and the Enable Banking app/desktop entry is limited to System Manager. Its SVG
was fetched through the real frontend. Existing HR/CRM/ContextForge upgrade and
asset checks passed. These checks do not authorize a production bank or fetch
real transactions. The running site's existing parent was independently fixed;
this image acceptance does not claim that Jetson has upgraded to the new image.

### Jetson upgrade verified

Deployed template commit `114346c11f18154bd494a0ee3cd07981d476a7da` to
Jetson One through the existing platform, selecting only the edge workload.
The image-owned backup/migration task exited 0 and the platform reported Running.
Company/account/user, bank integration, transaction and GL record counts matched
the pre-upgrade snapshot; a hash of the bank configuration and encrypted key
matched as well. Four database backup archives were retained. LAN and public
HTTPS login, Secure/HttpOnly session cookies, QUERY, CSRF rejection and real-time
WebSocket probes passed. ContextForge managed launch, SPA assets, tools, device
access and logout isolation passed after service startup. The actual ERP home
showed the Enable Banking app entry after refresh; clicking it opened Settings.
Temporary deployment authority was restored to inspect-only (policy revision 50)
and its restoration timer disabled. SSH sessions were closed.

Production Test Configuration succeeded in the UI. The integration account list
was empty. An explicit Connect Bank flow reused the existing BAS parent and
selected Sweden/Lunar/business, one-day consent and automatic sync off. It reached
Lunar's own identity-verification page and was handed to the account holder;
this is not evidence that production bank authorization or transaction import
has completed.
