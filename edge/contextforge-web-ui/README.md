# ContextForge successor Web UI

This packages the maintained [ContextForge Web UI](https://github.com/contextforge-org/contextforge-web-ui)
release **v0.3.2**, upstream commit `48fa90958f18655ec4a18ecfa3398308f7f69a2d`.
The gateway API remains the separately packaged current stable v1.1.2. The UI
upstream documents an API v1.1.1 schema; our real-gateway/browser checks validate
its password login, session, CSRF and basic read flows against v1.1.2, rather
than assuming every optional integration is configured.

`image.json` records the immutable native ARM64 image, upstream/root source
revisions and CI run. The workflow checks out that exact upstream source,
applies the reviewable `patch.py`, and uses the upstream multi-stage Dockerfile
with its digest-pinned Red Hat Node.js image. Production runtime contains the
built React SPA and Fastify BFF, not a development server. Apache license and
bundled third-party notices are retained. The existing public
`invoice-contextforge` package is reused with `web-ui-sha-*` tags; no additional
organization visibility setting or registry credential on Jetson is required.

The prefix patch keeps the public SPA, browser history/deep reloads, login and
API requests under `/contextforge/`, without weakening upstream session or CSRF
validation. The frontend and BFF retain their original logical routes after
the existing ERP Nginx frontend removes that prefix. Cookie paths and relative
redirects are rebased there; the server's OAuth callback URL reports the same
public prefix. External OAuth providers/SSO are not configured or accepted by
these basic read-flow tests.

The BFF listens only on `contextforge-ui:3000`; gateway API is
`contextforge:4444`. `contextforge-ui-redis` is an isolated Redis instance using
the pinned Redis >=6.2 commands supported by the upstream session store. Its
AOF data has its own persistent volume. Neither service publishes a host port
or mounts ERP credentials/site volumes. Set the deployment's exact HTTPS origin
(without a trailing slash) as `PUBLIC_ORIGIN`; production uses Secure cookies and
real Redis, so the upstream refuses an unsafe in-memory production fallback.
Back up the BFF session Redis as sensitive runtime data, or deliberately let
sessions expire; do not export active bearer tokens to an operator computer.

The independent `edgez_contextforge` app baked into the ERP image provides the
**first-level** System Manager-only launcher. Its server-side bridge reads the
native gateway administrator from encrypted Frappe Password storage and calls
BFF login internally. The browser receives opaque HttpOnly BFF cookies, not the
API JWT or the administrator password. The JWT remains in private session Redis.
The current native JWT expiry is 20 minutes; the BFF session cannot outlive it.
The original ERP login, paired device credential and read-only inventory token
are separate and unchanged. See [the authorization guide](../contextforge/README.md#contextforge-web-ui-in-erp)
for the deliberate shared-native-account audit boundary.

The CI runs on native ARM64, builds the real SPA/BFF and uses Chromium against a
real gateway and Redis to check login, prefixed API/assets/navigation, deep-link
reload, opaque sessions and missing-CSRF rejection. A second instance verifies
production Secure/HttpOnly cookies. The HTTP/non-Secure instance exists only for
disposable CI browser tests; deployment explicitly uses HTTPS and Secure cookies.
The ERP image CI separately checks migration from the old nested Page, retained
encrypted credentials, two distinct administrator app entries, prefixed assets,
ERP-session gating and BFF-cookie/forged-identity denial.

## Server audit and statistics

Open **Virtual Servers**, select a server, and choose **Audit and statistics**.
The tab shows that server's retained execution total, success rate, failures,
mean latency and last execution, followed by metadata-only audit events. The
24-hour/7-day/30-day selector filters audit events; totals include retained raw
and hourly history. Refresh after the gateway flushes its metrics buffer to see
new totals. Empty history and permission denial are displayed separately.

The UI uses the existing session-protected BFF and the gateway's server-scoped
`GET /servers/{id}/audit-statistics` API. It displays no API tokens, tool payloads,
results or native audit changes/context. The gateway enforces resource visibility,
server-bound token scopes and the audit/metrics/read permissions. Historical
calls have totals but no invented audit identity. New calls show the resolved
gateway service identity, which can be shared by multiple ERP OAuth users.
See the [gateway audit guide](../contextforge/README.md#virtual-server-audit-and-statistics)
for recording scope, retention and storage-failure behavior.

### Dedicated MCP Audit navigation

The first-level **Audit** sidebar entry lists MCP request transactions for a
selected accessible virtual server. Search by trace ID/tool, filter outcome and
period, and open a stable deep link to the request-chain waterfall. Select a span
for service, parent/span IDs and measured timing. Missing parents and partial
captures are labelled rather than fabricated. This is a local metadata viewer
in the style of trace explorers; no external Jaeger/Zipkin collector is required.
The original per-server **Audit and statistics** tab remains available.

The request list and trace detail show only the unique ContextForge user ID.
Connections using the same gateway account share its ID; this is not attribution
to the individual ERP OAuth grant owner. Tokens, arguments, financial results and
raw errors are absent from this trace view.

### Conversation grouping

Audit now has **Requests** and **Conversations** views. Conversations list the
OpenAI session, optional subject, one ContextForge user ID and the request count
within the selected period. Open a conversation to see its separate traces, then
open any waterfall. Deep links and Back to transactions retain the group filter.
The selected group's identity metadata appears once above its request table.
Client IDs are explicitly labelled as correlation metadata, not authentication;
missing metadata stays visible as ungrouped requests. Earlier traces are retained.
