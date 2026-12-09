import { useState } from "react";
import type { FormEvent } from "react";

type Policy = {
  revision: number;
  remoteEnabled: boolean;
  cloudPublicKey: string;
  backgroundPermissions: string[] | null;
  grants: { principal: string; permissions: string[] }[] | null;
  endpoints: unknown[] | null;
};
type Binding = { id: string; domain: string; basePath: string; status: string; public: boolean; endpoint: unknown };
type LanRoute = { domain: string; bindingId: string; brokerUrl: string; enabled: boolean; ready: boolean };

const permissions = ["inspect", "logs", "deploy", "operate", "console", "files", "admin"];

function PermissionFields({ selected, change }: { selected: string[]; change: (value: string[]) => void }) {
  return <div className="flex flex-wrap gap-3">
    {permissions.map((permission) => <label key={permission} className="flex items-center gap-1">
      <input type="checkbox" checked={selected.includes(permission)} onChange={(event) =>
        change(event.target.checked ? [...selected, permission] : selected.filter((item) => item !== permission))} />
      {permission}
    </label>)}
  </div>;
}

export function DeviceAccess() {
  const [entry, setEntry] = useState("");
  const [token, setToken] = useState("");
  const [policy, setPolicy] = useState<Policy>();
  const [rules, setRules] = useState("[]");
  const [bindings, setBindings] = useState<Binding[]>([]);
  const [lan, setLan] = useState<LanRoute[]>([]);
  const [selection, setSelection] = useState<LanRoute>();
  const [tab, setTab] = useState<"docker" | "http">("docker");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const field = "rounded border bg-background p-2";
  const button = "rounded border px-3 py-2 disabled:opacity-50";

  async function request(path: string, method = "GET", data?: unknown, secret = token) {
    const response = await fetch(path, {
      method, redirect: "error", cache: "no-store", credentials: "omit",
      headers: { Authorization: "Bearer " + secret, "Content-Type": "application/json" },
      body: data === undefined ? undefined : JSON.stringify(data),
    });
    if (!response.ok) {
      const error = await response.text();
      throw new Error(error.length < 400 ? error.trim() : "Device access request failed.");
    }
    return response.status === 204 ? undefined : response.json();
  }

  function receive(next: Policy) {
    setPolicy(next);
    setRules(JSON.stringify(next.endpoints ?? [], null, 2));
  }

  async function load(secret = token) {
    const [next, domains, routes] = await Promise.all([
      request("/api/policy", "GET", undefined, secret),
      request("/api/bindings", "GET", undefined, secret),
      request("/api/lan", "GET", undefined, secret),
    ]);
    receive(next);
    setBindings(domains ?? []);
    setLan(routes ?? []);
  }

  async function perform(action: () => Promise<void>, success: string) {
    setBusy(true);
    setMessage("");
    try {
      await action();
      setMessage(success);
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "The device request failed.");
    } finally {
      setBusy(false);
    }
  }

  function unlock(event: FormEvent) {
    event.preventDefault();
    void perform(async () => {
      await request("/api/session", "POST", undefined, entry);
      await load(entry);
      setToken(entry);
      setEntry("");
    }, "Device settings unlocked.");
  }

  return <main className="mx-auto max-w-5xl space-y-5 p-6">
    <h1 className="text-2xl font-semibold">Device Access</h1>
    <p role="status">{message}</p>
    {!token || !policy ? <form onSubmit={unlock} className="flex max-w-md flex-col gap-3">
      <label className="flex flex-col gap-2">Device admin token
        <input className={field} type="password" autoComplete="off" value={entry}
          onChange={(event) => setEntry(event.target.value)} required />
      </label>
      <button className={button} disabled={busy}>Unlock settings</button>
    </form> : <fieldset disabled={busy} className="space-y-5">
      <div className="flex flex-wrap gap-2">
        <button className={button} aria-pressed={tab === "docker"} onClick={() => setTab("docker")}>Docker</button>
        <button className={button} aria-pressed={tab === "http"} onClick={() => setTab("http")}>HTTP and HTTPS</button>
        <button className={button} onClick={() => void perform(() => load(), "Saved settings reloaded.")}>Reload saved settings</button>
        <button className={button} onClick={() => {
          setToken(""); setPolicy(undefined); setRules("[]"); setBindings([]); setLan([]); setSelection(undefined); setMessage("");
        }}>Lock settings</button>
      </div>
      {tab === "docker" ? <section className="space-y-4">
        <label><input type="checkbox" checked={policy.remoteEnabled}
          onChange={(event) => setPolicy({ ...policy, remoteEnabled: event.target.checked })} /> Enable remote access</label>
        <label className="flex flex-col gap-2">Cloud public key
          <textarea className={field} value={policy.cloudPublicKey}
            onChange={(event) => setPolicy({ ...policy, cloudPublicKey: event.target.value })} />
        </label>
        <h2 className="font-semibold">Background permissions</h2>
        <PermissionFields selected={policy.backgroundPermissions ?? []}
          change={(backgroundPermissions) => setPolicy({ ...policy, backgroundPermissions })} />
        <h2 className="font-semibold">User and team grants</h2>
        {(policy.grants ?? []).map((grant, index) => {
          const grants = policy.grants ?? [];
          const edit = (value: typeof grant) => setPolicy({ ...policy, grants: grants.map((row, i) => i === index ? value : row) });
          return <div key={index} className="space-y-2 rounded border p-3">
            <label className="flex flex-col gap-2">Principal (user:12 or team:3)
              <input className={field} value={grant.principal} onChange={(event) => edit({ ...grant, principal: event.target.value })} />
            </label>
            <PermissionFields selected={grant.permissions} change={(values) => edit({ ...grant, permissions: values })} />
            <button className={button} onClick={() => setPolicy({ ...policy, grants: grants.filter((_, i) => i !== index) })}>Remove grant</button>
          </div>;
        })}
        <button className={button} onClick={() => setPolicy({ ...policy, grants: [...(policy.grants ?? []), { principal: "", permissions: [] }] })}>Add grant</button>
      </section> : <section className="space-y-4">
        <label className="flex flex-col gap-2">HTTP endpoint rules (JSON)
          <textarea className={field + " font-mono"} rows={12} spellCheck={false} value={rules} onChange={(event) => setRules(event.target.value)} />
        </label>
        <h2 className="font-semibold">Domain approvals</h2>
        {bindings.length === 0 && <p>No domain requests.</p>}
        {bindings.map((binding) => <div key={binding.id} className="space-y-2 rounded border p-3">
          <p>{binding.domain}{binding.basePath} · {binding.status} · {binding.public ? "Public" : "Organization sign-in"}</p>
          <details><summary>Review requested endpoint</summary><pre className="overflow-auto">{JSON.stringify(binding.endpoint, null, 2)}</pre></details>
          <button className={button} onClick={() => void perform(async () => {
            await request("/api/bindings", "PUT", { id: binding.id, approve: binding.status !== "approved", revision: policy.revision });
            await load();
          }, "Domain decision saved.")}>{binding.status === "approved" ? "Revoke access" : "Approve domain"}</button>
        </div>)}
        <h2 className="font-semibold">LAN HTTPS</h2>
        {lan.map((route) => <p key={route.domain}>
          {route.domain} · {route.ready ? "Certificate ready" : "Waiting for certificate or approval"}{" "}
          <button className={button} onClick={() => setSelection(route)}>Configure</button>
        </p>)}
        <button className={button} onClick={() => setSelection({ domain: "", bindingId: "", brokerUrl: "", enabled: false, ready: false })}>Add LAN route</button>
        {selection && <form className="flex max-w-xl flex-col gap-2" onSubmit={(event) => {
          event.preventDefault();
          const brokerToken = new FormData(event.currentTarget).get("brokerToken");
          void perform(async () => {
            const { domain, bindingId, brokerUrl, enabled } = selection;
            await request("/api/lan", "POST", { domain, bindingId, brokerUrl, enabled, brokerToken });
            setSelection(undefined);
            setLan((await request("/api/lan")) ?? []);
          }, "LAN route saved.");
        }}>
          {(["domain", "bindingId", "brokerUrl"] as const).map((name) =>
            <label key={name}>{({ domain: "Domain", bindingId: "Binding ID", brokerUrl: "Certificate broker URL" })[name]}
              <input className={field} required value={selection[name]} onChange={(event) => setSelection({ ...selection, [name]: event.target.value })} />
            </label>)}
          <label>Certificate broker token <input className={field} type="password" name="brokerToken" autoComplete="off" /></label>
          <label><input type="checkbox" checked={selection.enabled} onChange={(event) => setSelection({ ...selection, enabled: event.target.checked })} /> Enabled</label>
          <button className={button}>Save LAN route</button>
        </form>}
      </section>}
      <button className={button} onClick={() => void perform(async () => {
        const endpoints: unknown = JSON.parse(rules);
        if (!Array.isArray(endpoints)) throw new Error("HTTP endpoint rules must be a JSON array.");
        receive(await request("/api/policy", "PUT", { ...policy, endpoints }));
      }, "Policy saved. Existing remote sessions were disconnected.")}>Save access policy</button>
    </fieldset>}
  </main>;
}
