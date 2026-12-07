# ContextForge on Jetson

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
another HTTPS listener or export the platform wildcard private key. No public
ContextForge/ChatGPT MCP route is created by adding this container.

Authentication remains enabled for REST and MCP. The bootstrap admin is
`admin@example.com` with a generated password; there is no shared default
password. ERP receives a separate 90-day API token with `tools.read` scope,
stored using Frappe Password encryption. It checks `/health` and `/tools`;
`/version` is an admin diagnostics endpoint and is intentionally not required.
Rotate/revoke the integration credential using ContextForge token management
and update the new token in ERP's System Manager-only gateway form. Do not copy
the signing or encryption keys into that form.

Outbound SSRF protection remains enabled and private/loopback targets remain
blocked. No ERP tools or broad financial/HR API permissions are registered by
this container addition. A future ERP MCP connection must allow only its assigned
upstream and use explicit ERP user permissions. ChatGPT authorization and public
MCP routing remain separate setup steps.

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
