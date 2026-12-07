// Declarative, application-specific certificate and credential-gated sync route.
// This plan never reads or exports the platform wildcard certificate/private key.
import { createHash } from 'node:crypto';
import { pathToFileURL } from 'node:url';

export function lanTLSPlan({ domain, projectId, image, namespace = 'appwrite', email, acmeAccountSecret, certificatesOnly = false }) {
  if (!/^[a-z0-9][a-z0-9-]*\.edge\.edgez\.biz$/.test(domain) || !/^[a-z0-9][a-z0-9-]{0,40}$/.test(projectId) || !/^[a-z0-9][a-z0-9-]{0,62}$/.test(namespace) || !email || !/^[a-z0-9][a-z0-9-]{0,62}$/.test(acmeAccountSecret)) throw new Error('Use an exact managed application domain, project, namespace and existing ACME account reference.');
  const suffix = createHash('sha256').update(`${namespace}/${projectId}/${domain}`).digest('hex').slice(0, 12);
  const name = `edge-lan-tls-${suffix}`;
  const labels = { 'app.kubernetes.io/name': name, 'edgez.ai/project': projectId };
  const meta = { name, namespace, labels };
  const issuer = `${name}-http01`;
  const secret = `${name}-certificate`;
  const clientSecret = `${name}-client`;
  const route = `/edge-lan-tls/${suffix}/bundle`;
  const items = [
    { apiVersion: 'cert-manager.io/v1', kind: 'ClusterIssuer', metadata: { name: issuer, labels }, spec: { acme: {
      email, server: 'https://acme-v02.api.letsencrypt.org/directory', privateKeySecretRef: { name: acmeAccountSecret },
      solvers: [{ selector: { dnsNames: [domain] }, http01: { ingress: { ingressClassName: 'traefik', ingressTemplate: { metadata: { annotations: {
        // Existing web entrypoint redirects to HTTPS; follow it to the solver
        // on websecure without modifying the global redirect or wildcard TLS.
        'traefik.ingress.kubernetes.io/router.entrypoints': 'websecure', 'traefik.ingress.kubernetes.io/router.tls': 'true',
      } } } } } }],
    } } },
    { apiVersion: 'cert-manager.io/v1', kind: 'Certificate', metadata: meta, spec: {
      secretName: secret, dnsNames: [domain], issuerRef: { kind: 'ClusterIssuer', name: issuer },
      privateKey: { algorithm: 'ECDSA', size: 256, rotationPolicy: 'Always' }, renewBefore: '720h',
    } },
  ];
  if (!certificatesOnly) {
    if (!/^[a-z0-9][a-z0-9._:/-]*@sha256:[a-f0-9]{64}$/.test(image || '')) throw new Error('Use a tested, digest-pinned platform image containing edge-tls-broker.');
    items.push(
      { apiVersion: 'apps/v1', kind: 'Deployment', metadata: meta, spec: { replicas: 1, selector: { matchLabels: { 'app.kubernetes.io/name': name } }, template: { metadata: { labels }, spec: {
        automountServiceAccountToken: false, securityContext: { runAsNonRoot: true, runAsUser: 65532, runAsGroup: 65532, fsGroup: 65532 },
        containers: [{ name: 'broker', image, command: ['/edge-tls-broker'], env: [{ name: 'EDGE_TLS_DOMAIN', value: domain }], ports: [{ containerPort: 8080 }],
          securityContext: { allowPrivilegeEscalation: false, readOnlyRootFilesystem: true, capabilities: { drop: ['ALL'] } },
          resources: { requests: { cpu: '10m', memory: '32Mi' }, limits: { cpu: '200m', memory: '128Mi' } },
          readinessProbe: { httpGet: { path: '/healthz', port: 8080 }, periodSeconds: 10 },
          volumeMounts: [{ name: 'certificate', mountPath: '/run/edge-tls/certificate', readOnly: true }, { name: 'client', mountPath: '/run/edge-tls/client', readOnly: true }],
        }], volumes: [{ name: 'certificate', secret: { secretName: secret, defaultMode: 288 } }, { name: 'client', secret: { secretName: clientSecret, defaultMode: 288 } }],
      } } } },
      { apiVersion: 'v1', kind: 'Service', metadata: meta, spec: { selector: { 'app.kubernetes.io/name': name }, ports: [{ port: 8080, targetPort: 8080 }] } },
      { apiVersion: 'networking.k8s.io/v1', kind: 'NetworkPolicy', metadata: meta, spec: { podSelector: { matchLabels: { 'app.kubernetes.io/name': name } }, policyTypes: ['Ingress', 'Egress'], egress: [], ingress: [{ from: [{ namespaceSelector: { matchLabels: { 'kubernetes.io/metadata.name': 'traefik' } } }], ports: [{ protocol: 'TCP', port: 8080 }] }] } },
      { apiVersion: 'networking.k8s.io/v1', kind: 'Ingress', metadata: { ...meta, annotations: { 'traefik.ingress.kubernetes.io/router.entrypoints': 'websecure', 'traefik.ingress.kubernetes.io/router.tls': 'true', 'traefik.ingress.kubernetes.io/router.middlewares': `${namespace}-${name}-path@kubernetescrd` } }, spec: { ingressClassName: 'traefik', tls: [{ hosts: ['platform.edgez.ai'], secretName: 'platform-edgez-tls' }], rules: [{ host: 'platform.edgez.ai', http: { paths: [{ path: route, pathType: 'Exact', backend: { service: { name, port: { number: 8080 } } } }] } }] } },
      { apiVersion: 'traefik.io/v1alpha1', kind: 'Middleware', metadata: { ...meta, name: `${name}-path` }, spec: { replacePath: { path: '/bundle' } } },
    );
  }
  return { plan: { apiVersion: 'v1', kind: 'List', items }, outputs: { name, certificateSecret: secret, clientSecret, brokerUrl: `https://platform.edgez.ai${route}`, domain } };
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const result = lanTLSPlan({ domain: process.env.ERPNEXT_DOMAIN, projectId: process.env.EDGEZ_PROJECT_ID, image: process.env.EDGE_TLS_BROKER_IMAGE,
    email: process.env.EDGE_ACME_EMAIL, acmeAccountSecret: process.env.EDGE_ACME_ACCOUNT_SECRET, certificatesOnly: process.argv.includes('--certificates-only') });
  process.stdout.write(JSON.stringify(result.plan, null, 2) + '\n');
  process.stderr.write(JSON.stringify(result.outputs) + '\n');
}
