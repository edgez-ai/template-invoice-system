import { createHash } from "node:crypto";
import { readFileSync, writeFileSync } from "node:fs";
import path from "node:path";

export function edgeDomain(projectId, suffix) {
  const slug = projectId.toLowerCase().replace(/[^a-z0-9-]/g, "-").slice(0, 32).replace(/^-+|-+$/g, "") || "project";
  const hash = createHash("sha256").update(projectId).digest("hex").slice(0, 8);
  if (!suffix || !/^[a-z0-9.-]+$/.test(suffix)) throw new Error("An EdgeZ edge domain suffix is required.");
  return `${slug}-${hash}-erpnext.${suffix}`;
}

export async function installEdge({ endpoint, projectId, apiKey, root, image, domain, fetcher = fetch, output = console.log }) {
  const url = new URL(endpoint);
  if (url.protocol !== "https:" || url.username || url.password || projectId === "console") throw new Error("Use an HTTPS project-scoped EdgeZ endpoint.");
  const definition = JSON.parse(readFileSync(path.join(root, "infra/edge.json"), "utf8"));
  image ||= definition.workload.image;
  if (!apiKey || !image || !/^[a-z0-9][a-z0-9._:/-]*@sha256:[a-f0-9]{64}$/.test(image)) throw new Error("Set a project API key and a built, digest-pinned ARM64 ERPNEXT_IMAGE.");
  const request = async (method, route, body) => {
    const response = await fetcher(endpoint.replace(/\/$/, "") + route, {
      method, redirect: "error", signal: AbortSignal.timeout(120000),
      headers: { "X-Appwrite-Project": projectId, "X-Appwrite-Key": apiKey, "Content-Type": "application/json" },
      ...(body === undefined ? {} : { body: JSON.stringify(body) }),
    });
    if (!response.ok) throw new Error(`Edge infrastructure ${method} ${route} failed (HTTP ${response.status}).`);
    return response.json();
  };
  const inventory = await request("GET", "/edge-servers");
  if (!inventory.capabilities?.isolatedStackV1 || !inventory.capabilities?.managedDomainsV1) throw new Error("Deploy the EdgeZ isolated-stack and managed-domain controller/API updates first; no resources were changed.");
  const targets = inventory.servers;
  if (targets.length !== 1 || !definition.workload.expectedServerNames.includes(targets[0].name)) throw new Error("Expected the unique assigned Jetson One (jetson1); refusing to select another server.");
  const serverId = Number(targets[0].id);
  if (!Number.isSafeInteger(serverId) || serverId < 1) throw new Error("Invalid target server ID.");
  const hostname = domain || edgeDomain(projectId, inventory.domainSuffix);
  const publicUrl = new URL(`https://${hostname}`);
  if (publicUrl.hostname !== hostname || publicUrl.pathname !== "/" || publicUrl.port || publicUrl.username) throw new Error("ERPNEXT_DOMAIN must be a hostname without a port/path.");
  const stack = JSON.parse(readFileSync(path.join(root, definition.workload.stack), "utf8")
    .replaceAll("{{ERPNEXT_IMAGE}}", image).replaceAll("{{ERPNEXT_PUBLIC_URL}}", publicUrl.origin));
  if (Object.values(stack.services).some(service => service.runtime === "nvidia") && !inventory.capabilities?.isolatedStackNvidiaV1) throw new Error("Deploy the EdgeZ NVIDIA stack controller/API updates first; no resources were changed.");
  output(`Applying ERPNext to ${targets[0].name} (server ${serverId})`);
  const workload = await request("POST", "/edge-servers/workloads", { name: definition.workload.name, serverIds: [serverId], stack });
  const workloadId = Number(workload.id);
  if (!Number.isSafeInteger(workloadId) || workloadId < 1) throw new Error("Invalid workload result; rerun to reconcile before binding a domain.");
  const rule = await request("POST", "/proxy/rules/edge", { ...definition.domain, domain: hostname, serverId, workloadId });
  const config = JSON.parse(rule.edgeConfig);
  if (config.definitionName !== definition.domain.definitionName || config.service !== "frontend") throw new Error("Backend did not preserve the managed frontend binding; stop and inspect before approving it.");
  if (config.ratePerMinute !== definition.domain.ratePerMinute || JSON.stringify(config.methods) !== JSON.stringify(definition.domain.methods)) throw new Error("Backend did not preserve the reviewed application methods/rate limit; update the platform before approving this binding.");
  const approval = await request("GET", `/edge-servers/domains/${encodeURIComponent(rule.$id)}/approval`);
  const result = { url: publicUrl.origin, mcpUrl: publicUrl.origin + "/mcp/erp", serverId, serverName: targets[0].name, workloadId, ruleId: rule.$id, dnsStatus: rule.status, localApproval: approval.status, image };
  writeFileSync(path.join(root, "edge/outputs.json"), JSON.stringify(result, null, 2) + "\n", { mode: 0o600 });
  output(`ERPNext URL: ${result.url}; DNS/TLS: ${result.dnsStatus}; local approval: ${result.localApproval}`);
  output("Workload acceptance is asynchronous. Verify agent/container status and bootstrap before treating the URL as ready.");
  return result;
}
