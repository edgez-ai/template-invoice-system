# Private transaction detail viewer

The model continues to use the existing masked bank-list tool through
ContextForge and Qwen. `show-bank-transactions` accepts up to 20 IDs already
returned by that tool and renders a clickable MCP App. It returns IDs and app
links only; it does not fetch private transaction fields.

The existing bank-list result also carries a `transaction_links` map generated
from already-masked result IDs by the OAuth facade. Markdown IDs can therefore
be clickable even in a session that has not discovered the additional viewer
tool. No private ERP fields are added to the model-visible response.

After loading a transaction, the widget provides "Open in ERPNext" using the
native Frappe document-link helper. It opens through the host's external-link
bridge when available, with a normal browser link as the fallback. The URL
contains only the document path and ID, never a token, and ERPNext requires its
normal browser login. The versioned v2 resource avoids stale widget caching;
the previous v1 resource URI remains accepted for existing clients.

On a click, the component calls `widget-bank-transaction` through the host's
authenticated MCP bridge. This tool is app-only (`ui.visibility: ["app"]`, with
the ChatGPT compatibility private visibility flag). The ERP OAuth facade checks
the existing finance grant on every call: bound client/resource/scope, status,
access/refresh expiration, enabled user, System Manager role, company access and
the configured company. It then reads the one transaction as the grant's user,
checks document read permission and bank-account ownership/active status, and
rejects Pending and Cancelled records. No generic ERP API or native bearer token
access is introduced. Cookies and model-supplied company IDs cannot substitute
for the grant. Read details remain read-only; there are no posting/payment APIs.

This detail path does not call ContextForge, Ollama or Qwen. It uses no gateway
service credential and does not change model policy configuration. There is no
detail payload in the normal result `content` or `structuredContent`: only
`_meta["edgez/transaction"]` carries it to the component. The component does not
send messages, sampling requests or model-context updates, store data locally,
or fetch ERP APIs directly. All descriptions render as plain text. The bundle
removes the SDK's development console logging. The route has no payload logging
or raw-detail trace export. Existing model-facing finance audit remains unchanged;
widget-only reads do not create ContextForge execution traces.

The viewer may display otherwise masked bank/counterparty identifiers to the
authorized human. It never includes passwords, OAuth tokens, provider metadata,
HR records, arbitrary child documents or unrelated company data. Component-only
means outside model context, not outside the ChatGPT/host widget infrastructure.
Browser inspection and user copying remain possible. A user viewing details has
not authorized sending them back into the conversation.

`finance-transactions` is a global app entrypoint accepting `{}`. Supported
OpenAI hosts can open a returned transaction app link directly; the deep link
contains only the transaction ID. For clients without app deep links, click the
ID in the inline widget instead. The host must implement MCP Apps and enforce
app-only visibility; ordinary old Markdown responses cannot be retroactively
made interactive. Refresh the connection's tool definitions or start a new chat
after deployment if it still exposes only the original three tools.

Build the bundle before a direct fork image build:

```sh
cd edgez/finance-widget
npm ci --ignore-scripts
npm test
npm run build
```

The fork's ARM64 workflow and the template's `prepare-build.sh` build these exact
locked dependencies from the pinned fork revision. Both image recipes refuse a
missing generated HTML asset. Synthetic tests cover private-only results,
permission/company/status rejection, revocation, stale responses, safe rendering,
the actual SDK handshake and deep links in Chromium. Real Frappe/OAuth CI uses
only a disposable database and synthetic bank records.
