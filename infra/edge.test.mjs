import test from "node:test";
import assert from "node:assert/strict";
import { mkdtempSync, mkdirSync, copyFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { installEdge, edgeDomain } from "./edge.mjs";
const source = fileURLToPath(new URL("../", import.meta.url));
const image = `ghcr.io/edgez-ai/erpnext@sha256:${"a".repeat(64)}`;
function root() {
  const dir = mkdtempSync(path.join(tmpdir(), "invoice-edge-test-"));
  mkdirSync(path.join(dir, "infra")); mkdirSync(path.join(dir, "edge"));
  for (const file of ["infra/edge.json", "edge/stack.json"]) copyFileSync(path.join(source, file), path.join(dir, file));
  return dir;
}
test("declarative stack and frontend route use the same domain and project", async () => {
  const calls = [];
  const fetcher = async (url, options) => {
    calls.push({url, ...options, body: options.body && JSON.parse(options.body)});
    if (url.endsWith("/edge-servers")) return Response.json({servers:[{id:"4",name:"jetson1"}],domainSuffix:"edge.example.invalid",capabilities:{isolatedStackV1:true,isolatedStackNvidiaV1:true,managedDomainsV1:true}});
    if (url.endsWith("/workloads")) return Response.json({id:"11"});
    if (url.endsWith("/proxy/rules/edge")) return Response.json({$id:"rule",status:"verified",edgeConfig:JSON.stringify({definitionName:"erpnext",service:"frontend",ratePerMinute:1200,methods:JSON.parse(options.body).methods})});
    return Response.json({status:"pending"});
  };
  const result = await installEdge({endpoint:"https://api.example.invalid/v1",projectId:"project",apiKey:"synthetic-key",root:root(),image,fetcher,output:()=>{}});
  assert.equal(result.localApproval,"pending");
  assert.equal(result.mcpUrl,result.url+"/mcp/erp");
  assert.equal(calls[1].body.stack.services['create-site'].environment.ERPNEXT_PUBLIC_URL,result.url);
  assert.equal(calls[1].body.stack.services.contextforge.environment.APP_DOMAIN,result.url);
  assert.deepEqual(JSON.parse(calls[1].body.stack.services.contextforge.environment.ALLOWED_ORIGINS),[result.url]);
  assert.equal(calls[1].body.stack.services.contextforge.environment.APP_ROOT_PATH,'/contextforge');
  assert.equal(calls[1].body.stack.services['contextforge-ui'].environment.PUBLIC_ORIGIN,result.url);
  assert.equal(calls[2].body.domain,new URL(result.url).hostname);
  assert.equal(calls[2].body.service,"frontend");
  assert.equal(calls[2].body.definitionName,"erpnext");
  assert.equal(calls[2].body.ratePerMinute,1200);
  assert.ok(calls[2].body.methods.includes("QUERY"));
  assert.deepEqual(calls[1].body.serverIds,[4]);
  assert.ok(calls.every(c=>c.headers['X-Appwrite-Project']==='project'));
  assert.ok(!JSON.stringify(calls[1].body).includes('synthetic-key'));
});
test("old platform capabilities fail before any mutation", async()=>{
 let mutations=0;
 await assert.rejects(installEdge({endpoint:"https://api.example.invalid/v1",projectId:"project",apiKey:"key",root:root(),image,fetcher:async(url,options)=>{if(options.method!=="GET")mutations++;return Response.json({servers:[]});},output:()=>{}}),/updates first/);
 assert.equal(mutations,0);
});
test("ambiguous or foreign server never receives ERPNext",async()=>{
 let mutations=0;
 await assert.rejects(installEdge({endpoint:"https://api.example.invalid/v1",projectId:"project",apiKey:"key",root:root(),image,fetcher:async(url,options)=>{if(options.method!=="GET")mutations++;return Response.json({servers:[{id:"5",name:"other"}],capabilities:{isolatedStackV1:true,isolatedStackNvidiaV1:true,managedDomainsV1:true}});},output:()=>{}}),/unique assigned/);
 assert.equal(mutations,0);
});
test("default edge domain is stable and distinct after slug normalization",()=>{
 assert.equal(edgeDomain('project','edge.example'),edgeDomain('project','edge.example'));
 assert.notEqual(edgeDomain('a_b','edge.example'),edgeDomain('a-b','edge.example'));
});

test("silently dropped application limits never proceed to local approval",async()=>{
 let approvalRead=false;
 await assert.rejects(installEdge({endpoint:"https://api.example.invalid/v1",projectId:"project",apiKey:"key",root:root(),image,fetcher:async(url)=>{
  if(url.endsWith("/edge-servers"))return Response.json({servers:[{id:"4",name:"jetson1"}],domainSuffix:"edge.example.invalid",capabilities:{isolatedStackV1:true,isolatedStackNvidiaV1:true,managedDomainsV1:true}});
  if(url.endsWith("/workloads"))return Response.json({id:"12"});
  if(url.endsWith("/proxy/rules/edge"))return Response.json({$id:"rule",edgeConfig:JSON.stringify({definitionName:"erpnext",service:"frontend"})});
  approvalRead=true;return Response.json({status:"pending"});
 },output:()=>{}}),/reviewed application methods\/rate limit/);
 assert.equal(approvalRead,false);
});

test('ContextForge keeps its credentials and database isolated from ERP and host ports', async () => {
  const { readFileSync } = await import('node:fs');
  const stack = JSON.parse(readFileSync(path.join(source, 'edge/stack.json'), 'utf8'));
  const gateway = stack.services.contextforge;
  assert.match(gateway.image, /^ghcr\.io\/edgez-ai\/invoice-contextforge:sha-[a-f0-9]{40}@sha256:[a-f0-9]{64}$/);
  assert.equal(gateway.image, JSON.parse(readFileSync(path.join(source, 'edge/contextforge/image.json'), 'utf8')).image);
  assert.equal(gateway.environment.EDGEZ_EXECUTION_AUDIT_ENABLED, 'true');
  assert.equal(gateway.environment.OBSERVABILITY_ENABLED, 'true');
  assert.equal(gateway.environment.OBSERVABILITY_TRACE_RETENTION_DAYS, '7');
  assert.equal(gateway.environment.OBSERVABILITY_MAX_TRACES, '10000');
  assert.equal(gateway.environment.OBSERVABILITY_EVENTS_ENABLED, 'false');
  assert.equal(gateway.environment.OTEL_ENABLE_OBSERVABILITY, 'false');
  assert.equal(gateway.environment.OTEL_TRACES_EXPORTER, 'none');
  assert.equal(gateway.environment.OTEL_CAPTURE_INPUT_SPANS, '');
  assert.equal(gateway.environment.OTEL_CAPTURE_OUTPUT_SPANS, '');
  assert.equal(gateway.environment.SSRF_ALLOW_LOCALHOST, 'false');
  assert.equal(gateway.environment.SSRF_ALLOW_PRIVATE_NETWORKS, 'false');
  assert.equal(gateway.platform, 'linux/arm64');
  assert.equal(gateway.environment.AUTH_REQUIRED, 'true');
  assert.equal(gateway.environment.MCP_CLIENT_AUTH_ENABLED, 'true');
  assert.equal(gateway.environment.MCP_REQUIRE_AUTH, 'true');
  assert.equal(gateway.environment.PLUGINS_ENABLED, 'true');
  assert.equal(gateway.environment.PLUGINS_CONFIG_FILE, '/app/edgez-plugins.yaml');
  assert.equal(gateway.environment.PLUGINS_CAN_OVERRIDE_RBAC, 'false');
  assert.equal(gateway.environment.PLUGINS_CAN_OVERRIDE_AUTH_HEADERS, 'false');
  assert.deepEqual(gateway.volumes, ['contextforge-data:/data']);
  assert.ok(!('ports' in gateway));
  assert.ok(!JSON.stringify(gateway).includes('JWT_SECRET_KEY'));
  assert.ok(!stack.services.backend.depends_on.contextforge, 'Gateway outage must not prevent ERP startup');
});

test('successor UI uses a private BFF and isolated persisted session Redis',async()=>{
 const {readFileSync}=await import('node:fs');
 const stack=JSON.parse(readFileSync(path.join(source,'edge/stack.json'),'utf8'));
 const ui=stack.services['contextforge-ui'];
 assert.match(ui.image,/^ghcr\.io\/edgez-ai\/invoice-contextforge:web-ui-sha-[a-f0-9]{40}@sha256:[a-f0-9]{64}$/);
 assert.equal(ui.image,JSON.parse(readFileSync(path.join(source,'edge/contextforge-web-ui/image.json'),'utf8')).image);
 assert.equal(ui.platform,'linux/arm64');
 assert.equal(ui.environment.COOKIE_SECURE,'true');
 assert.equal(ui.environment.NODE_ENV,'production');
 assert.equal(ui.environment.CONTEXTFORGE_URL,'http://contextforge:4444');
 assert.equal(ui.environment.REDIS_URL,'redis://contextforge-ui-redis:6379/0');
 assert.ok(!ui.volumes&&!ui.ports);
 assert.deepEqual(stack.services['contextforge-ui-redis'].volumes,['contextforge-ui-redis-data:/data']);
 assert.ok(!stack.services['contextforge-ui-redis'].ports);
 assert.equal(stack.services.contextforge.environment.MCPGATEWAY_UI_ENABLED,'false');
 assert.ok(!stack.services.backend.depends_on['contextforge-ui']);
 assert.ok(!stack.services.frontend.depends_on['contextforge-ui']);
});


test('GPU contract must be advertised before any workload mutation',async()=>{
 let mutations=0;
 await assert.rejects(installEdge({endpoint:"https://api.example.invalid/v1",projectId:"project",apiKey:"key",root:root(),image,fetcher:async(url,options)=>{
  if(options.method!=="GET")mutations++;
  return Response.json({servers:[{id:"4",name:"jetson1"}],domainSuffix:"edge.example.invalid",capabilities:{isolatedStackV1:true,managedDomainsV1:true}});
 },output:()=>{}}),/NVIDIA stack/);
 assert.equal(mutations,0);
});
test('Ollama is GPU required, digest pinned, private and separate from ERP startup',async()=>{
 const {readFileSync}=await import('node:fs');
 const stack=JSON.parse(readFileSync(path.join(source,'edge/stack.json'),'utf8'));
 const runtime=stack.services.ollama;
 assert.equal(runtime.image,JSON.parse(readFileSync(path.join(source,'edge/ollama/image.json'),'utf8')).image);
 assert.match(runtime.image,/@sha256:[a-f0-9]{64}$/);
 assert.equal(runtime.runtime,'nvidia');assert.equal(runtime.platform,'linux/arm64');
 assert.ok(!runtime.ports&&!runtime.volumes&&!runtime.privileged&&!runtime.devices);
 assert.deepEqual(runtime.healthcheck.test,['CMD','python3','/opt/edgez/model.py','health']);
 assert.deepEqual(stack.services.contextforge.depends_on.ollama,{condition:'service_healthy'});
 assert.ok(!stack.services.backend.depends_on.ollama&&!stack.services.frontend.depends_on.ollama);
});

test('finance delegation passes only an opaque one-use context header from environment',async()=>{
 const {readFileSync}=await import('node:fs');
 const stack=JSON.parse(readFileSync(path.join(source,'edge/stack.json'),'utf8'));
 const environment=stack.services.contextforge.environment;
 assert.equal(environment.ENABLE_HEADER_PASSTHROUGH,'true');
 assert.equal(environment.PASSTHROUGH_HEADERS_SOURCE,'env');
 assert.deepEqual(JSON.parse(environment.DEFAULT_PASSTHROUGH_HEADERS),['X-ContextForge-Key']);
});
