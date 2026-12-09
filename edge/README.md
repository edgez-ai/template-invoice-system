# ERPNext on Jetson ARM64

This adds an independent ERPNext installation beside the Appwrite CRM. Cloud
business data and login remain separate. No firmware, bank, tax-agency integration
or cloud/ERP synchronization is added. No Appwrite API key enters the ERP image.

## Source and build

`erpnext/` is a real submodule of [edgez-ai/erpnext](https://github.com/edgez-ai/erpnext).
It pins a published fork commit based on official ERPNext v16.62.0, upstream
`76df2a3f07707d8741862b28f2dfa18078763580`. All business modifications live in the
fork's `edgez/sweden`: domestic VAT/invoices and SIE 4i transaction export.

```sh
git submodule update --init --recursive
```

The fork's `.github/workflows/edgez-arm64.yml` uses a native `ubuntu-24.04-arm`
runner, runs the extension tests, builds the fork source, checks architecture,
starts MariaDB/Redis and installs the Frappe site/app before publishing. The
organization's existing Docker Hub publisher produces
`docker.io/jasonhao123/erpnext:sha-<full fork commit>`. The image is deployed by
digest. Image labels record source/version. Standard Docker archives and
SHA-256 checksums are retained as Actions artifacts; these are not mislabelled
as EdgeZ release-cache archives. Organization GHCR visibility policy is unchanged.

The template workflow recursively checks out and builds the exact submodule
using `prepare-build.sh`, with both template and fork revisions in image labels. The helper
requires Node.js and rejects metadata that does not match the gitlink. Managed
deployment also checks `infra/edge.json` source path/revision against the selected
commit, so moving a submodule on a branch requires building and pinning its image.
It can optionally publish `docker.io/jasonhao123/invoice-erpnext:sha-<fork commit>`.
The deployment tag follows the ERPNext source revision required by the platform;
the template revision remains in image labels, artifacts and the build summary.
A branch that has not built successfully does not imply an available image.

For a local native ARM64 build from the template root:

```sh
context=$(edge/prepare-build.sh)
docker buildx build --platform linux/arm64 --load -f "$context/edgez/Dockerfile" \
  --build-arg VCS_REF="$(git rev-parse HEAD)" \
  --build-arg ERPNEXT_REVISION="$(git -C edge/erpnext rev-parse HEAD)" \
  -t edgez-local/erpnext:dev "$context"
```

No CUDA or NVIDIA runtime is needed. Use Linux ARM64 Docker Engine/Compose v2,
not Swarm or AMD64 emulation. This is a full ERP stack: measure actual JetPack,
RAM and SSD capacity. An 8 GB or larger device and 20 GB free SSD are starting
points to measure, not a validated capacity guarantee.

## Declarative EdgeZ infrastructure

`infra/edge.json` declares the `erpnext` workload, the unique assigned Jetson
(known names `Jetson One`/`jetson1`), and a managed public domain targeting only
`frontend:8080`. `edge/stack.json` contains the bounded multi-service definition.
The platform supports it through capabilities `isolatedStackV1` and
`managedDomainsV1`; the installer refuses older backends before mutations.

```sh
cd infra
npm ci
# Supply the existing project's endpoint, project ID and infrastructure API key.
# EDGEZ_EDGE_API_KEY may be used for a separately scoped edge deployment key.
# ERPNEXT_IMAGE must be a successfully built ARM64 image pinned with @sha256:...
npm run deploy:edge
```

Alternatively `EDGEZ_DEPLOY_EDGE=1 npm run deploy` installs cloud resources then
edge resources in dependency order. Without this explicit flag the existing
cloud installer retains its original behavior. Credentials stay in the operator's
environment. Do not put keys in `.env.example`, Site variables or committed files.

The installer checks the assigned server's exact identity, applies one intact
stack and its shared volumes/dependencies, then reconciles the named domain.
Only the front end is reachable through the existing EdgeZ proxy. No DB/Redis
host ports are added. It derives a project-specific hostname beneath the
platform's edge suffix unless `ERPNEXT_DOMAIN` explicitly supplies a hostname.
The same HTTPS origin goes into Frappe's `host_name`. Outputs (URL, IDs, image,
DNS/TLS and local approval status) are saved to ignored `edge/outputs.json`.

The platform validates project/organization ownership and target assignment,
rejects host mounts, external networks/volumes, builds and privileged settings,
and preserves only the supported Compose fields. Stack images are digest-pinned
ARM64 images. Named volumes and the default network remain stack scoped. The
front-end service selector is checked against the owned stack. Reapplying the
same domain definition updates it; unchanged requests keep the binding ID.
Changed settings propose a fresh local approval and preserve same-domain TLS.

The Console displays the managed resource, its URL and DNS/TLS/local approval
status. The local agent remains the approval authority. A pending binding is not
a working public route. Approve the concrete proposal in the existing local
agent UI; deployment does not silently bypass that control. Domain policy
includes the reviewed application methods, 1,200 requests/minute, 50 MiB uploads
and a 120 s HTTP timeout. These limits are part of the locally approved binding. Frappe v16 also
uses explicit HTTP `QUERY` for list/chart reads. The platform and the device agent
must both support it; a standard-method-only agent cannot serve the full UI.
Jetson One's current agent has that support. This template does not replace the
agent image or expand background host-management permissions.
Use root base path `/`; subpath hosting is not enabled for this ERP site.

## Standalone Docker Compose

`docker-compose.yaml` preserves the official production topology: MariaDB, cache
Redis, AOF queue Redis, configurator, guarded site init, backend, Nginx front end,
socket.io, two workers and scheduler. All services explicitly use ARM64. The
platform normalized JSON is generated from this same Compose definition:

```sh
docker compose -f edge/docker-compose.yaml config --format json --no-interpolate \
  | python3 edge/render-stack.py > edge/stack.json
```

For direct local use on the Jetson, copy `edge/.env.example` to `edge/.env`, set
`ERPNEXT_IMAGE` and the intended external `ERPNEXT_PUBLIC_URL`, then run
`docker compose up -d` from `edge/`. The front end binds loopback:8080 by default;
set `ERPNEXT_BIND_ADDRESS` to a deliberate LAN IP for local testing. The managed
platform stack omits host ports and uses the existing agent route instead.

First boot generates random DB-root and ERP Administrator passwords **on the
edge** in the private `credentials` volume. It never writes secrets to the
Compose document, cloud domain rule or image. The bootstrap, init and DB containers mount that private volume; the DB
uses its root credential, and application workers receive
neither. The existing project-authorized Docker management terminal can retrieve
`admin_password` from `/run/erpnext-secrets/` using a one-off bootstrap image
container with only that volume mounted; protect it like an administrator
credential and do not print it to shared logs. `Administrator` is the initial
ERP user. The login form labels its identifier field "Email", but the built-in
account accepts `Administrator`; changing its profile email does not change that
login name. There is no shared `admin`/`admin` password. Changing a file does not
rotate existing DB/ERP passwords. Credential retrieval through a management
terminal requires the corresponding local owner approval; restore temporary
management/deployment permissions after use.

The fixed internal site name is `frontend`, independent of the public domain.
Initialization checks installed apps and writes its marker only after success;
it refuses to overwrite a partial site. Inspect/restore or finish a failed init
manually. Re-running initialization is not a schema migration.

## Proxy and acceptance

The route is EdgeZ HTTPS domain → existing gateway → approved Portainer/agent
binding → frontend:8080. No second internet entry point is created. Nginx sets
`X-Frappe-Site-Name: frontend`, forwards the trusted proxy's HTTPS scheme and
preserves the browser Origin for socket.io's Host/Origin checks. Only the trusted
agent should reach the managed front end. Do not disable CSRF or enable broad
CORS. The separate application origin retains its own CSP; the management
UI's CSP must not be inherited by Frappe's page. The signed application proxy
separates those response policies while keeping management-origin protections.
Assets remain `/assets`, files `/files`, realtime `/socket.io`.

On the actual public URL verify login POST, the secure sid cookie, refresh,
logout, a CSRF-protected write, private file access, PDF links and WebSocket 101
with an authenticated session. Do not treat a visible login page as full success.
No domain, certificate or device status should be claimed until those checks run.

## Persistence and Swedish setup

Keep stack/project name stable. Back up `db-data`, `sites`, `credentials`, queue
AOF and logs appropriately. `down -v` destroys local Compose data. Use
`bench --site frontend backup --with-files`, preserve `site_config.json`
(including encryption key), store encrypted copies off device, and test restore.
Before upgrades, stop frontend, backend, websocket, workers and scheduler while
keeping DB/Redis running. Select the reviewed image and run the Compose deployment:
the image-owned create-site job backs up an existing initialized site, installs
missing baked apps, migrates and clears caches before application services start.
A completed image revision is checked on rerun. Failure leaves maintenance enabled
and the original backup intact; retry that same image or restore a matching backup.
Restore matching DB/site/file and credential backups to roll back; older code over
a migrated schema is unsafe. Never run `bench get-app` on a deployed container.

On first login complete ERPNext's setup wizard with the real company's details,
Sweden, SEK, the numbered BAS 2024 chart and the intended business timezone
(normally `Europe/Stockholm`). Infrastructure does not invent a company name,
organization/VAT number or accounting entries.

See [the fork's Swedish setup guide](erpnext/README.edgez.md) for the complete
upstream BAS 2024 chart, explicit VAT categories, domestic invoice constraints
and SIE 4i usage. This is not a claim that BAS 2026 or SIE 4E annual balances are
implemented. No production financial transactions are created by infrastructure.

## Included HR and CRM

HRMS 16.60.2 and Frappe CRM 16.7.0 are compiled into the same native ARM64 image,
including Python dependencies and frontend assets. Their official commits and
archive hashes live in `edge/erpnext/edgez/apps.lock.json`. The deployment init job
installs/migrates these baked apps on the existing site; it downloads no app code.
Use the app launcher for HR/People and `/crm` for CRM. Existing Frappe roles govern
access; installation creates no extra user, employee, payroll or CRM business record.
Swedish payroll rules and bank/tax interfaces are not part of this localization.

The updated device Agent supports canonical escaped spaces and UTF-8 paths.
Authenticated checks through both LAN and cloud now return HTTP 200 for CRM's
`/crm/data-import/doctype/CRM%20Lead` link. Traversal, encoded separators,
double encoding, control bytes and invalid UTF-8 remain rejected.

## Verification

```sh
PYTHONPATH=edge/erpnext/edgez/sweden python3 -m unittest discover -s edge/erpnext/edgez/sweden/tests -v
npm --prefix infra test
ERPNEXT_IMAGE=edgez-local/erpnext:dev ERPNEXT_PUBLIC_URL=https://erp.example.invalid \
  docker compose -f edge/docker-compose.yaml config --quiet
```

ARM64 manifests were verified directly against Docker Hub on 2026-12-06:
ERPNext v16.62.0 (`d906cb…`), MariaDB 11.8.6 (`a7a644…`), Redis 6.2.21-alpine
(`d0d3a0…`). Base/dependency images use fixed ARM64 digests. Sources:
[official topology](https://github.com/frappe/frappe_docker/blob/main/compose.yaml),
[official sample](https://github.com/frappe/frappe_docker/blob/main/pwd.yml),
[ARM64 guide](https://github.com/frappe/frappe_docker/blob/main/docs/01-getting-started/03-arm64.md).
Actual build/deployment results must be recorded with their run URL and image
digest; local parsing/unit checks alone cannot prove device runtime.

## Device-owned LAN HTTPS and ERP management

The image now includes **EdgeZ Control**, available to System Managers at
`/desk/edgez-control`. ContextForge remains a separate service: this first UI
stores its credential encrypted on the ERP backend and exposes connection/tool
status. The stack now also includes the separately packaged ContextForge service;
see `contextforge/README.md` for authentication, persistence and access boundaries.
Adding the container does not publish a ChatGPT MCP endpoint by itself.
The fixed internal gateway origin is `http://contextforge:4444`.

Device management uses the ERP login. The device owner issues a five-minute,
single-use pairing code for this project's existing bindings, optionally granting
approval of that project's domains. Pair with the device's public TLS certificate;
ERP stores the resulting revocable 90-day project credential encrypted. It never
stores the device administrator token. Revoke/renew the integration in the local
Agent UI. Domain decisions are revision checked and cannot target other projects.
Pairing and device management require the deployment-owned backend address
`EDGEZ_DEVICE_ORIGIN`; changing it requires a deployment, not a browser URL field.

Local HTTPS belongs to the **Agent**, not this Compose stack. Enable the Agent's
LAN listener and approve this application's existing public root binding locally.
The device-wide listener routes by matching TLS SNI and HTTP Host; other projects
can join through their own approved bindings. The stack publishes no host ports
through the platform. Backend `FORWARDED_ALLOW_IPS=*` is intentional: it accepts
HTTPS asserted by the private stack frontend. Do not publish backend port 8000 or
attach untrusted services to this stack's internal network.

`infra/lan-tls.mjs` renders an exact-domain HTTP-01 Certificate, issuer, and
credential-gated certificate broker. The broker image must be digest pinned.
Supply the existing ACME account Secret reference, email and a separately
provisioned per-device client Secret; the renderer never embeds secret values.
The production cloud wildcard stays in the cloud. The Agent pulls only this
application's separate certificate/key over verified HTTPS, checks the exact SAN,
chain, matching key and validity, then atomically replaces its local certificate.
Failed refresh retains the previous valid certificate; Agent refresh runs hourly.

For LAN access, resolve the **same ERP hostname** to the Jetson LAN address in
local DNS or this Mac's hosts file; keep public DNS pointing at the cloud.
Use HTTPS on port 443 on both paths. Each path has its own valid certificate;
ERP cookies and application permissions still apply. The LAN path identifies the
actual local client and does not invent a cloud identity. The Agent enforces the
binding's QUERY permission, 1,200/minute limit, body limit and revocation on both
paths. A hosts mapping is machine specific and does not configure your router.

### Agent-owned ContextForge

The [Agent repository](https://github.com/edgez-ai/agent/tree/codex/contextforge-agent/contextforge) builds the combined ARM64 Edge Agent
and ContextForge console with native HTTPS. It also owns the pinned ContextForge fork.
To prepare the ERP workload for an Agent that already provides ContextForge,
run the following from the template checkout.

```sh
python3 edge/prepare-device-contextforge.py --erp-origin https://erp.example.invalid \
  --output /path/to/empty-cutover
```

The generated candidate uses the device-owned gateway and sets aside the existing
gateway and session data for migration. The standard template retains its pinned
legacy images for installations that still use the project-owned services.

### Legacy ERP launcher

The first-level **ContextForge** app entry opens the maintained React Web UI as
the full page for System Managers, with its own single navigation sidebar.
The ERP launch page establishes the protected session and redirects; it does
not wrap the UI in an iframe. Provision its managed administrator on the assigned
Docker host using `contextforge/configure-ui.py`; see
[the gateway access guide](contextforge/README.md#contextforge-web-ui-in-erp)
for encrypted storage, session lifetime and shared-account audit boundaries.
The legacy bundled admin UI is disabled. This administrator interface is distinct
from a ChatGPT MCP connection.
Agent's direct management UI/API is LAN-only and continues to require pairing
or administrator authentication; its signed cloud tunnel is independently gated.

### Bank transaction synchronization

The ERP image also packages the pinned Enable Banking Frappe app. Start with
Sandbox AIS authorization and keep automatic sync off until the account mapping
and initial booked-transaction import have been verified. See the
[banking setup and validation guide](BANKING.md). Bank credentials are configured
after deployment using encrypted site storage; they are never image build inputs.

### ChatGPT finance connection

The optional [finance MCP connection and private matching widget](AI.md) uses the existing public
ERP domain at `/mcp/erp`, with a dedicated scoped key and three company-bound
read tools. It grants no access until owner provisioning is completed. Gateway
administration and the Agent management API retain their existing restrictions.
