# ContextForge on Jetson
The combined Edge Agent, Caddy and ContextForge build moved to the
[Agent repository](https://github.com/edgez-ai/agent/tree/codex/contextforge-agent/contextforge). This directory retains the legacy project
image pin and ERP pairing helpers for compatibility. Use
`edge/prepare-device-contextforge.py` to prepare an Agent-owned deployment.

ContextForge v1.1.2 runs as a separate native ARM64 container named
`contextforge` in the ERP workload. `image.json` pins the tested wrapper image;
the Dockerfile pins IBM's exact ARM64 manifest and records the upstream source.
No AMD64 emulation is used. IBM's README still cautions against production
ARM64 support: acceptance here is specific to the tested Jetson, not a claim of
upstream production support on every ARM64 device.

The wrapper creates `/data/secrets.json` with independent random signing,
encryption and bootstrap passwords on first start, as UID 10001, mode 0600.
Restart reuses them; corruption or permissive permissions refuses startup rather
than silently resetting credentials. The image contains no deployed secret.
SQLite and secrets live in the independent `contextforge-data` volume. Back up
this entire volume together while the gateway is stopped, or use a consistent
SQLite backup; restoring only the database without its encryption/signing keys
can lose access to stored credentials. Never remove the volume to troubleshoot
an authentication failure.

This single-device deployment uses one Gunicorn worker and the supported database
cache. It is not a multi-node/HA gateway. For multiple workers or replicas, plan
PostgreSQL and shared Redis separately instead of scaling this SQLite container.

The gateway listens internally on `contextforge:4444`; it publishes no host
ports. ERP uses its backend connection through EdgeZ Control. The external ERP
HTTPS listener and certificates still belong to Agent. This change does not add
another HTTPS listener or export the platform wildcard private key. No independent public host port or ChatGPT MCP route is created by adding this container.

Authentication remains enabled for REST and MCP. The bootstrap admin is
`admin@example.com` with a generated password; there is no shared default
password. ERP receives a separate 90-day API token with `tools.read` scope,
stored using Frappe Password encryption. It checks `/health` and `/tools`;
`/version` is an admin diagnostics endpoint and is intentionally not required.
Rotate/revoke the integration credential using ContextForge token management
and update the new token in ERP's System Manager-only gateway form. Do not copy
the signing or encryption keys into that form.

Outbound SSRF protection remains enabled and private/loopback targets remain
blocked. Adding this container alone registers no ERP tools or financial/HR
permissions. The optional [finance MCP owner setup](../AI.md) registers three
company-bound read tools and a separate scoped ChatGPT key. It uses the assigned
ERP HTTPS origin; HR and write access remain excluded.

Builds run on GitHub's native ARM64 runner. The workflow tests first-boot secrets,
refuses corruption/weak file permissions, checks authenticated startup,
anonymous tool denial and restart persistence, then publishes to GHCR. The
organization's public-package creation setting was explicitly authorized and
enabled; invoice-contextforge was made public. The user separately authorized
publishing the ERP compatibility-fix package as public as well. Runtime
secrets and persisted data are not included in the public image.

Reference: [official v1.1.2 source](https://github.com/IBM/mcp-context-forge/tree/v1.1.2).

For initial ERP pairing, run `configure-erp.py --compose-project <assigned-project>`
on the assigned Docker host with Docker-owner access. It refuses ambiguous or
foreign service labels and an already configured ERP, creates a separate scoped
API token, verifies that it can read tools but cannot list API credentials, then
stores it encrypted in ERP. If ERP rejects the connection, the transaction is
rolled back and the new gateway token is revoked. Neither the bootstrap password
nor signing/encryption keys leave the gateway container. The script prints only
connection status and a tool count. Subsequent credential rotation is deliberate
through the ERP configuration form, rather than silently replacing a user's key.

### ContextForge Web UI in ERP

The maintained successor React Web UI/BFF is a separate ARM64 container; see
[its build and runtime guide](../contextforge-web-ui/README.md). The bundled
legacy admin UI is disabled rather than hiding its retirement banner. Open the
separate **ContextForge** application on the ERP homepage/app switcher, at
`/desk/contextforge`. The lightweight `edgez_contextforge` Frappe app owns that
first-level entry; EdgeZ Control remains a separate device/status application.
Both entries are restricted to **System Manager**, with backend checks as well.
The entry establishes the managed session and replaces the whole browser page
with `/contextforge/app/`. There is no outer ERP sidebar around the gateway UI;
browser Back returns to the preceding ERP page without a redirect loop.

The device owner provisions the managed native administrator with
`configure-ui.py --compose-project <assigned-project>`, run on the assigned
Docker host. It checks the native password, then transfers it entirely within
the device using captured pipes into Frappe's encrypted Password storage. This
is application-managed storage using the site's encryption key, not an external
Vault/KMS. Protect the site encryption key and its backups. The script refuses
conflicting existing credentials. If rotating the native administrator password,
update its managed encrypted ERP value through a controlled server-side
procedure as well; the bootstrap file is not a password reset mechanism.
No password is exported to the operator's computer, embedded in a URL, returned
in an ERP API response or logged. The default native email is `admin@example.com`
with an independently generated password, separate from the ERP login.

Opening the ERP entry exchanges those managed credentials with the private BFF.
The gateway API JWT stays server-side in the BFF's dedicated Redis; the browser
receives only opaque `bff_sid` and CSRF-secret cookies, Secure, HttpOnly and scoped
to `/contextforge/`. Session SameSite is Lax and CSRF-cookie SameSite is Strict,
following the maintained BFF. The SPA gets a derived CSRF token from the session
endpoint; it never reads the secret cookie. Redis/cookie lifetime follows the
upstream JWT expiry (currently the gateway's default 20 minutes); ERP's initial
cookie lifetime is capped at one hour and never exceeds the returned BFF expiry.
Reopen the ContextForge entry from ERP to re-establish an expired gateway session.
If the launch fails, its retry **Connect** button remains available.

Every proxied UI/API request still independently requires an authorized ERP
System Manager session. ERP logout/role revocation denies subsequent requests;
open streams retain the existing Agent timeout bound. Only BFF cookies reach
its server; ERP session cookies stay with ERP. The gateway publishes no host
ports, and the existing ERP frontend composes the authenticated path without
adding another TLS proxy container. Agent still owns device HTTPS/certificates.
The cloud management proxy preserves narrower application cookie scopes.

All ERP System Managers have native gateway administrator rights through a
shared managed account: ERP records who opens a session, while native actions
are attributed to that shared account. This is not per-user native SSO/audit.
External OIDC/SSO is not configured. Public finance MCP authorization uses the
separate optional OAuth workflow; this shared native UI login does not grant it.
The existing tools.read status token remains independent; no ERP tools are
registered or financial/HR API permissions granted by exposing the UI.

### Plugins

The plugin subsystem is enabled using `PLUGINS_ENABLED=true`, with the pinned
upstream catalog packaged into `/app/edgez-plugins.yaml`. The Plugins page lists
available plugins. Individual sample policies start disabled so merely enabling
the subsystem does not introduce PII filtering, request rewriting or external
services. Plugin activation/configuration is a separate deliberate operation.
Plugin overrides of RBAC and authentication headers remain explicitly disabled.
Custom plugin code/dependencies must be reviewed and packaged into the image;
the container does not download executable plugins at startup.

The direct device management listener remains LAN/loopback-only and requires
its existing administrator or paired project credential. Its source check uses
the actual TCP peer and ignores forwarded IP headers. Do not put an Internet
proxy/NAT that masks remote clients as private peers in front of this listener.
The signed cloud management tunnel retains its independent local policy checks.

## Virtual-server audit and statistics

The server details UI adds a protected **Audit and statistics** tab. Its read API
requires `servers.read`, `admin.metrics` and `audit:read`, then applies the native
server visibility and token server-binding checks before querying that server.
Statistics use ContextForge's combined raw/hourly-rollup query, preserving older
counts without counting overlapping raw records twice. Totals cover retained
history; the audit period selector filters only the paginated event list.

`EDGEZ_EXECUTION_AUDIT_ENABLED=true` records new virtual-server tool completions
in the existing native audit table. Only tool name, resolved gateway actor,
status (including cancellation), time and duration are supplied. Arguments,
results, raw error messages, credentials, forwarded IPs and ERP session data are
excluded. Old calls retain their aggregate metrics and are not backfilled with
invented actor identities. The finance bridge uses a shared native identity;
these records do not identify an ERP OAuth end user. Calls rejected before tool
dispatch, such as ERP OAuth denial, are outside this gateway execution audit.

The API projects a fixed safe schema, including any existing server-scoped
native audit entries; it never exposes native context, change values or errors.
Non-admin audit rows also retain native team/actor and restricted-classification
filtering. Execution audit cleanup removes up to 100 records older than 30 days
on each new audited call. With little traffic, expired rows may remain on disk
until subsequent calls, but the UI never queries beyond 30 days. Storage failures
emit a fixed warning and do not break tool reads. This is an operational audit,
not an immutable/compliance ledger. No external tracing service is configured,
and native global payload-rich audit remains disabled. The local metadata-only
observability capture is described below.

## MCP request-chain tracing

The dedicated Audit page lists captured MCP HTTP requests for a selected virtual
server and opens actual parent/child spans for request handling, tool invocation
and the outbound REST call. Trace IDs are generated inside this gateway; caller
traceparent/tracestate/baggage headers are discarded to prevent callers merging
unrelated server requests into a shared trace. The MCP SDK task boundary restores
only the trace context from the trusted ASGI request state. REST timings surround
the actual outgoing call and are not reconstructed from execution summaries.

This capture uses the native local observability tables with a metadata-only ORM
persistence boundary on inserts and updates. Query strings, headers, payloads,
results, raw errors, user-agent and IP address are discarded. Native span/event
attributes are reduced to a fixed metadata/numeric allowlist. OpenTelemetry
export remains disabled; no Jaeger/Zipkin collector or external telemetry service
is deployed. The waterfall is a local request-chain viewer, not a claim that the
cloud, Agent or ERP server internals are instrumented. Streaming HTTP header spans
can finish before tool spans; chain duration includes the latest captured child.

Detailed traces are queried for up to 7 days and native retention is configured
for 7 days / 10,000 traces. Audit events retain their separate 30-day policy.
Transaction search/detail additionally require the native `admin.system_config`
permission, then enforce the same server visibility and token binding as the
statistics endpoint. Historical executions without a captured trace remain in
the execution audit and retained statistics; no historical span chain is invented.

The transaction list and detail expose only the authenticated ContextForge user
ID. New tool execution audit rows capture that stable directory ID at execution
time, so a later account rename does not change it. Name, email, password hashes,
tokens and SSO metadata are not projected in the trace API. The finance OAuth
proxy currently exchanges authorized ERP grants for one gateway service
credential, so those connections share its user ID. Individual ERP grant owners
are not inferred or attributed by this capture.

## OpenAI conversation correlation

Tool-call `params._meta["openai/session"]` groups requests; optional
`openai/subject` identifies the client-reported anonymized user. These are opaque
client correlation hints, never authorization or verified ERP identities. Only
those two fields are read, as printable ASCII strings of 1–256 characters;
invalid/missing sessions stay ungrouped. MCP transport session IDs are not used
as conversation IDs. Other metadata, conversation text and tool contents are not
stored. The ERP OAuth proxy already preserves the original MCP parameters.

An additive `edgez_conversations` table holds the authenticated ContextForge user
ID once per group. The group key includes virtual server, authenticated gateway
user, client session and client subject (including absence). Equal client IDs
cannot merge different principals or servers. Grouped native audit records hold
a conversation reference in the required identity field and context; audit and
trace APIs resolve that reference without duplicating user profile information.
Each request still has its own trace ID, spans and independent authentication.

`GET /servers/{id}/conversations` lists groups with captured-request counts and
stable cursor pagination. `GET /servers/{id}/transactions?conversation=<key>`
filters a group; detail/list responses include its session/subject/user IDs.
Both reuse the same four audit/diagnostics permissions and server/token visibility
checks as transaction APIs. Trace queries cover up to 7 days. Conversation
identity records have a 30-day query window to match execution-audit references;
up to 100 expired records are cleaned on new grouped executions. Quiet gateways
can retain expired rows on disk until another grouped execution performs cleanup.

The metadata fields are documented at
https://developers.openai.com/plugins/reference#_meta-fields-the-client-provides.
Availability depends on the client; a working MCP connection does not guarantee
that these optional IDs are sent. Historical traces are not backfilled.

## Finance policy

`EdgeZFinancePolicy` is an enforced native pre/post-invoke plugin for the existing
Finance virtual server. It permits only `list-invoices`, `get-invoice` and
`list-bank-transactions`. It rejects extra arguments, invalid dates, explicit
bypass patterns, limits above 100, offsets above 10,000 and explicit date windows
over 366 days. It does not grant tool or data permissions; existing OAuth scopes,
ERP permissions and server bindings still apply. Other virtual servers retain
their existing behavior.

Before returning a result, it recursively masks bank/account identifiers,
personal IDs, emails and phone numbers in both structured content and JSON text.
It also removes upstream metadata and suppresses raw error diagnostics. Amounts,
currencies and dates are preserved; names and addresses are outside this first
policy's requested masking scope. Unsupported opaque result formats fail closed.
Free-text recognition uses defined patterns, not a claim that arbitrary PII in
all languages can be recognized.

A private, GPU-required Ollama/Qwen check then screens already-masked data. It
cannot rewrite results or override hard rules. Its sample is bounded; mandatory
masking traverses the full supported result. No cloud model is used. Model
failure, malformed decisions, a changed model digest or CPU-only execution reject
the request. ERP startup and ordinary ERP access do not depend on Ollama.

The Audit trace detail shows pre/post decisions, fixed rule identifiers, masking
occurrence counts, model identity and policy latency. These records link to the
existing MCP trace and conversation; they contain no original values, prompts or
model prose. Existing seven-day trace and thirty-day bounded audit retention
continue to apply.

The [GPU runtime guide](../ollama/README.md) records the JetPack version pin and
separates hosted CPU packaging checks from real Jetson GPU acceptance. Deploy the
NVIDIA-capable controller/API contract before this stack: infra checks
`isolatedStackNvidiaV1` before creating resources. GPU access still requires the
existing device deployment/admin approval. No host paths, privileged containers
or public Ollama port are introduced.

### Administrator policy configuration (finance-2)

Open **Plugins → EdgeZFinancePolicy → View**. The protected editor allows a subset
of the three existing read tools, tighter result/offset/date limits, additional
blocked terms, additional whole-value mask fields and up to 512 UTF-8 bytes of
supplementary model instructions. The fixed prompt is visible read-only. Mandatory
identifier/contact/secret masking, permissions and GPU availability checks cannot
be disabled there. Common financial amount/date/currency field names cannot be added to the
custom mask list.

Enforce is the default. Observe records a valid model rejection but returns the
already rule-masked result; rule violations, invalid model output and unavailable
model/GPU still block. Choosing Observe changes the semantic screening policy and
must be an intentional administrator decision.

Changes use `admin.system_config` plus server-read and scoped-binding checks,
normal BFF CSRF protection and optimistic revision numbers. They persist in the
native gateway database and take effect on new requests without restart. A post
hook reuses the pre hook's immutable configuration revision. The editor keeps up
to 30 saved revisions and can load a previous revision or defaults into a draft;
Save creates a new revision. Prompts are configuration data, not trace data: only
revision/mode and administrator identity metadata enter the configuration audit.
Do not put credentials, bank records or personal data into policy instructions.

Audit trace details show the revision, model mode, finite model category and
whether the bounded sample was partial. Categories are model assessments, not
proof of exposure. Historical finance-1 `model_rejected` events did not preserve
the category, so their precise reason cannot be reconstructed. Mask counts report
successful masking occurrences and are not rejection reasons.

Model screening now receives complete bounded JSON rather than a cut serialized
string. The GPU context is 2048 tokens to accommodate fixed instructions, bounded
administrator instructions and a bounded masked sample. Long values or excess
records are omitted from this secondary sample; mandatory masking still processes
the complete supported result.
