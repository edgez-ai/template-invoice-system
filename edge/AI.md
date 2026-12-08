# Finance MCP and private invoice matching

The ERP image adds an authenticated MCP endpoint at `https://<ERP hostname>/mcp/erp`.
It uses the existing managed domain, public reverse proxy and Agent-owned LAN
HTTPS listener. There is no new host port. ContextForge's management UI remains
behind the ERP System Manager session check. Merely deploying the image grants
no ChatGPT access: a device owner must explicitly provision the reader and private gateway key.

The private transaction widget additionally supports invoice matching with
separate consent, normal ERP permissions and explicit confirmation. See
[the matching guide](../docs/finance-matching.md) for payment drafts, posted
voucher reconciliation, privacy and limitations. The three ContextForge tools
below remain read-only; the widget actions execute inside ERP.

## Scope and authentication

The virtual server exposes exactly `list-invoices`, `get-invoice` and
`list-bank-transactions`. All are read-only and bound to one configured company.
Bank tools read imported ERP transactions; they do not call the bank or initiate
payments. There are no HR, generic document, arbitrary method or payment-initiation
tools. Model-facing tools do not write accounting records. Invoice queries support at most 366 days and pages of at most 100 records.

ChatGPT signs in through OAuth authorization code + mandatory S256 PKCE. The
pre-registered public client `edgez-finance-chatgpt` uses no client secret and
allows exactly `https://chatgpt.com/connector_platform_oauth_redirect`. The
server publishes RFC 9728 resource metadata, RFC 8414 issuer metadata and RFC
9207 `iss` in authorization responses. The canonical resource is the exact
site URL plus `/mcp/erp`; authorization and token requests must include it.

Enabled ERP users with read access to the configured company may consent;
each operation still requires its normal document permissions. The default
consent grants `finance.read` for up to 30 days. Matching separately requires
`finance.read finance.reconcile`; old grants are never silently upgraded. Access tokens last one hour;
refresh tokens rotate, and replay revokes the whole consent grant. Revocation,
user disablement, role removal, company changes and expiry block access. Codes
are single-use, five-minute and bound to the exact client, redirect and S256
challenge. Only SHA-256 token/code digests are persisted in the private EdgeZ
OAuth tables. These tokens do not belong to Frappe's general OAuth table and
cannot authenticate generic ERP APIs or its native MCP endpoint.

The cloud proxy carries an incoming application Bearer token in
`X-Application-Authorization`, independently of its reserved transport/service
credentials. It ignores visitor-supplied forwarding headers. The ERP frontend
validates OAuth on every MCP request before substituting the private scoped
ContextForge key. ERP cookies, original bearer tokens and identity headers do
not reach ContextForge. The private key is encrypted in ERP Password storage;
its validation response header is hidden globally by the frontend.

ContextForge's three REST tools use a separate `X-Auth-Token` credential.
It is encrypted in Frappe Password storage and ContextForge's tool authentication
storage. Its credential works only on the three fixed GET methods and expires
after 90 days. It additionally requires a one-use, exact-query capability issued
by the OAuth facade. Reads execute as the actual OAuth user, not as the internal
service account. ContextForge forwards only the opaque `X-ContextForge-Key`
capability; ERP resolves it inside its own Redis and rechecks the grant/user. It does not
grant access to ERP's generic API or admin UI. The upstream URL is the site's
configured public HTTPS origin, so production SSRF restrictions remain enabled;
no private-network or loopback exception is added.

## Owner provisioning after the image upgrade

Run the scripts from the exact pinned `edge/erpnext/edgez/` source on the assigned
Docker host. Docker-owner access is needed; output credentials stay local:

```sh
python3 provision-mcp.py \
  --compose-project '<assigned Compose project>' \
  --company '<existing company>' \
  --credential-output /root/edgez-chatgpt-finance.json
```

The helper refuses ambiguous service selection, conflicting company/reader
configuration, and an existing output file. It reuses the ERP secret rather than
silently rotating it, creates a private scoped gateway token and encrypts that
token in ERP settings for the OAuth-to-ContextForge bridge. The output file
is owner-readable only and contains a credential: do not commit, print or upload
it. Do not mount the gateway's bootstrap signing/encryption secrets into ERP or
copy the gateway administrator credential to ChatGPT. Revoke an OAuth grant through `/oauth/finance/revoke` with its access or refresh
token and public client ID; disable the internal ERP reader or expire its
credential to stop all tool reads. Rotate the private gateway and ERP reader credentials deliberately before their
90-day expiry. The gateway token is internal and must not be entered into ChatGPT.

## Build and connect a private ChatGPT plugin

```sh
python3 edge/chatgpt-plugin/package.py \
  --origin 'https://<ERP hostname>' \
  --output /private/tmp/edgez-finance-plugin.zip
```

The archive contains only the portable plugin manifest, real MCP endpoint,
authentication metadata, icon and read workflow. Save it as a private plugin and
connect it in ChatGPT. The OAuth flow opens ERP login and a read-only consent
page; no key is pasted into ChatGPT. Creation of a private plugin alone does not establish authentication;
verify discovery of exactly three tools and a read call after connecting.

Version 0.2 uses OAuth. The previous API-key manifest was accepted by the
package schema but the tested ChatGPT page had no key-entry flow. Do not select
No authentication or put the old key in the archive to work around that limit.

## Verification

The native ARM64 workflow runs company/permission/secret-storage tests, then
provisions synthetic credentials in its disposable stack. It checks the public
frontend path with MCP initialize, tools/list and real read calls; anonymous
requests, write-tool calls, HR access and attempts to use the MCP token for the
admin UI must fail. Its private-network exception exists only in the isolated
CI Compose file; it is absent from the deployment stack. No real bank/provider
is contacted by these tests.

## ChatGPT web connection

The private portable plugin keeps its identity and OAuth configuration, but a
web conversation also needs a registered MCP connection. In ChatGPT Plugins,
choose Add > Add custom MCP server, use the canonical `/mcp/erp` URL and OAuth,
and review the discovered **finance** issuer (not Frappe's general OAuth server).
Use User-Defined OAuth Client, client ID `edgez-finance-chatgpt`, auth method
`none`, no client secret, and base scope `finance.read`. Keep OIDC disabled.
The callback must exactly match the displayed stable ChatGPT callback above.
The user then approves the connection and the ERP read-only consent popup.
Never enter the private ContextForge key in ChatGPT or select No authentication.

The optional `mcp-probe.py` expects an independently obtained OAuth access-token
file (`url` and `token`, owner-only). The owner provisioning output is a private
gateway key and is deliberately no longer accepted by the public MCP route.
Do not extract ChatGPT-managed tokens to run a probe. CLI acceptance is not a
substitute for a real ChatGPT connection and tool call after user consent.

## Agent-owned OAuth callback approval

The Agent blocks external HTTP Location redirects by default. In addition to
approving the domain binding, its local owner must apply the endpoint-only rule
in `edge/local-oauth-return.example.json` to the ERP **frontend** binding. The
rule allows only POST `/oauth/finance/approve` to the exact registered ChatGPT
HTTPS callback; OAuth code/state/issuer query values may vary. Every other
external destination, source path or method remains denied. Never disable the
redirect guard globally. The Agent's LAN-only owner UI exposes this under
Approved external sign-in returns; its local policy API also accepts the rule.
Cloud binding proposals deliberately cannot grant external return rules. This
local approval persists across redeployments of the same domain binding; a new
binding needs a new owner approval. An older Agent without this feature returns
`local upstream unavailable` for a successful OAuth redirect.

For this private ChatGPT deployment, the registered connection App can be reused
by the original plugin with `package.py --registered-app-id <verified App ID>`.
This mode packages a private `.app.json` mapping plus the same skill and icon,
without a second direct MCP connection. Only use an App ID read from the owned
connection's source. Default packaging remains portable OAuth MCP for other
hosts. The private registered-App package is not a public-submission archive.

## In-chat connection prompts

The MCP finance tool descriptors declare OAuth `finance.read` in both
`securitySchemes` and `_meta.securitySchemes`. A tool call without a valid grant
returns a data-free error result with `_meta["mcp/www_authenticate"]`, allowing
ChatGPT to offer its native Connect / Sign in flow. Initialize/discovery requests
without authorization still return HTTP 401 and the protected-resource challenge.
A valid grant whose ERP role or company access has been removed returns 403
without an authentication challenge; signing in again cannot expand permissions.
The host controls how and when it renders the connection card.

POST requests use a finite JSON-RPC adapter while ContextForge executes the
three allowlisted tools. ERP cookies and OAuth tokens are never forwarded to
the private gateway. Finance tool reads run one at a time with a non-blocking
Redis lease, leaving ERP workers available for gateway callbacks; a concurrent
read receives an explicit retryable busy result. GET SSE and DELETE keep their
native authenticated ContextForge transport.

The consent page restricts `form-action` to its own origin and the exact
registered ChatGPT callback. Chromium enforces this policy across the form's
redirect, so a self-only policy blocks a successful approval. CI verifies the
real consent policy with a synthetic browser redirect, maps the callback to a
second local fixture origin, and confirms that other origins remain blocked. No user consent,
provider credentials or bank data are used by that browser regression.

For an unconfigured ChatGPT connection, tools may be absent from the chat
entirely, so the server has no request on which to return an authentication
challenge. In the tested host, start that first connection with the private
plugin page's Connect control. An inline card after tool authentication failure
still depends on the host. The plugin skill requires waiting for MCP consent
and forbids using Browser, an ERP web session, SSH or direct HTTP as a fallback.
