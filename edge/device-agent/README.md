# Jetson device console

The device image runs the Portainer agent, ContextForge and its React UI/BFF in
one container. ContextForge sessions use a private Redis service. Ollama stays on
the ERP workload network with its existing GPU runtime. The device console runs
at the agent's management HTTPS address on port 9081. Sign in with ContextForge,
then open **Device Access** to edit Docker access and HTTP rules, make domain
approval decisions and configure LAN HTTPS. The page uses the existing device
admin token for privileged operations and holds it only in memory. HTTP rules
retain the agent's existing JSON format and server-side validation.

The agent terminates device-console HTTPS and checks the actual socket peer.
Port 9081 must remain bound to the LAN and loopback. Use a valid TLS certificate
and a device hostname distinct from ERPNext, since browser cookies are scoped
by hostname across ports. Do not register this listener as a public EdgeZ route.

The agent alone runs as root. The gateway and UI run as separate unprivileged
users with no inherited supplementary groups and no privilege escalation.
Their launch fails if they can open the Docker socket. They still share the
container's kernel namespaces. The gateway admin API and BFF bind to loopback.
The internal port 4444 forwards only the existing authenticated finance virtual
server's MCP path. Keep port 4444 unpublished and on approved Docker networks.

## Build and cutover

The native ARM64 workflow builds the agent from a fixed revision of the EdgeZ
Portainer fork and ContextForge UI from a fixed upstream revision. It uses the
current digest-pinned gateway. The combined image must pass acceptance before
installing it on a device.

1. Prepare a device config and candidate ERP stack with
   `python3 edge/device-agent/prepare.py --erp-origin https://erp.example.invalid --output /path/to/empty-cutover`.
   Keep the active deployment manifest until the candidate is verified.
2. Build the ERP control image from the matching ERP source. It removes the two
   old Desk entries and management routes, retaining finance grants, settings,
   and MCP. Update the candidate stack's ERP image pin before deployment.
3. Save the original device container spec privately and arm its timed rollback.
   Preserve the enrollment, access policy, port binds, certificates, and data
   mounts. Stop the original gateway before taking an offline copy of its
   SQLite volume including any WAL/SHM files and its encrypted-state secrets.
   Never attach two live gateways to that database. Mount the copied volume at
   `/var/lib/contextforge` with its existing UID 10001 and owner-only permissions.
4. Run private Redis with the existing ContextForge Redis data volume and the
   DNS name `contextforge-ui-redis` on a device-owned bridge shared with the
   agent. The new session namespace prompts a fresh ContextForge login.
   Mount the generated config at `/etc/edgez/contextforge.json` read-only and
   set `EDGEZ_CONSOLE_ORIGIN` to the exact device HTTPS origin including :9081.
5. Apply the ERP stack without the three old gateway services. Attach the device
   agent to the actual project Docker network with the sole `contextforge` DNS
   alias, removing that alias from the old stopped container first. Keep the
   existing Ollama alias. Preserve the same ERP `/mcp/erp` URL and callback
   credentials. The device now owns ContextForge independently of ERP releases.
6. Verify agent enrollment, LAN TLS, device settings authentication, denied
   public/admin routes, retained gateway tools and policy, a live financial
   read, and absence of the ERP menu entries. Disarm rollback only after these
   checks pass. On rollback, restore the previous agent and stack and resume
   the original gateway volume. Preserve any post-cutover gateway updates before
   reverting if operators used the new console.

The candidate renderer preserves volumes. It does not stop containers, transfer
secrets, or edit the active project deployment.
