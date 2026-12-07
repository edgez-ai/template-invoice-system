# Read-only finance MCP through ContextForge

The ERP image adds an authenticated MCP endpoint at `https://<ERP hostname>/mcp/erp`.
It uses the existing managed domain, public reverse proxy and Agent-owned LAN
HTTPS listener. There is no new host port. ContextForge's management UI remains
behind the ERP System Manager session check. Merely deploying the image grants
no ChatGPT access: a device owner must explicitly provision the reader and key.

## Scope and authentication

The virtual server exposes exactly `list-invoices`, `get-invoice` and
`list-bank-transactions`. All are read-only and bound to one configured company.
Bank tools read imported ERP transactions; they do not call the bank or initiate
payments. There are no HR, generic document, arbitrary method, posting or write
tools. Invoice queries support at most 366 days and pages of at most 100 records.

ChatGPT uses a dedicated, revocable ContextForge API token with 90-day expiry,
limited to this virtual server and `servers.use`, `tools.read`, `tools.execute`.
The plugin declares API-key authentication with the `X-ContextForge-Key` header.
This application-specific header is necessary because the platform reserves
`Authorization`, `X-API-Key` and `X-EdgeZ-*` for its own control plane. The ERP
frontend turns the app key into the normal Bearer header for ContextForge, which
verifies it. No platform header filtering or Agent authorization is weakened.
Credentials never belong in query strings, plugin archives, Compose or GitHub.

The cloud application proxy must preserve `X-ContextForge-Key`, `X-Auth-Token`,
`MCP-Protocol-Version`, `Mcp-Session-Id` and `Last-Event-ID`. The gateway-only
forwarding change is in Edge Platform branch `codex/application-mcp-forward`;
reserved platform authorization and tenancy attestations remain filtered. Run
`edge/mcp-probe.py` against the public IP as well as LAN: a LAN-only success
does not verify the cloud header path.

ContextForge's three REST tools use a separate `X-Auth-Token` credential.
It is encrypted in Frappe Password storage and ContextForge's tool authentication
storage. The corresponding internal ERP reader has only read permissions on
Sales Invoice and Bank Transaction, plus company User Permissions. Its credential
works only on the three fixed GET methods and expires after 90 days. It does not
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
silently rotating it and creates a separate scoped ChatGPT token. The output file
is owner-readable only and contains a credential: do not commit, print or upload
it. Do not mount the gateway's bootstrap signing/encryption secrets into ERP or
copy the gateway administrator credential to ChatGPT. Revoke a ChatGPT token
through ContextForge Tokens; disable the internal ERP reader or expire its
credential to stop all tool reads. Rotate both deliberately before expiry.

## Build and connect a private ChatGPT plugin

```sh
python3 edge/chatgpt-plugin/package.py \
  --origin 'https://<ERP hostname>' \
  --output /private/tmp/edgez-finance-plugin.zip
```

The archive contains only the portable plugin manifest, real MCP endpoint,
authentication metadata, icon and read workflow. Save it as a private plugin and
complete its supported API-key connection flow in ChatGPT. Enter the dedicated
scoped token through that credential form, never a gateway admin password or ERP
password. Creation of a private plugin alone does not establish authentication;
verify discovery of exactly three tools and a read call after connecting.

The first version uses API-key authentication, not OAuth SSO. Preserve this
distinction when configuring clients: an OAuth-only custom-server form cannot
use a pasted token in place of OAuth. Use the plugin's API-key connection flow.

## Verification

The native ARM64 workflow runs company/permission/secret-storage tests, then
provisions synthetic credentials in its disposable stack. It checks the public
frontend path with MCP initialize, tools/list and real read calls; anonymous
requests, write-tool calls, HR access and attempts to use the MCP token for the
admin UI must fail. Its private-network exception exists only in the isolated
CI Compose file; it is absent from the deployment stack. No real bank/provider
is contacted by these tests.
