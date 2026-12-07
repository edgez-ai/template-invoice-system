import test from 'node:test';
import assert from 'node:assert/strict';
import { lanTLSPlan } from './lan-tls.mjs';
const config = { domain: 'invoice-52d6e3de-erpnext.edge.edgez.biz', projectId: 'invoice', email: 'operator@example.invalid', acmeAccountSecret: 'existing-account', image: 'example/broker@sha256:' + 'a'.repeat(64) };
test('single-host HTTP issuance preserves wildcard and sync broker has one fixed Secret', () => {
  const {plan, outputs} = lanTLSPlan(config);
  const certificate = plan.items.find(x => x.kind === 'Certificate');
  assert.deepEqual(certificate.spec.dnsNames, [config.domain]);
  const issuer = plan.items.find(x => x.kind === 'ClusterIssuer');
  assert.equal(issuer.spec.acme.privateKeySecretRef.name, 'existing-account');
  assert.deepEqual(issuer.spec.acme.solvers[0].selector.dnsNames, [config.domain]);
  assert.equal(issuer.spec.acme.solvers[0].http01.ingress.ingressClassName, 'traefik');
  const pod = plan.items.find(x => x.kind === 'Deployment').spec.template.spec;
  assert.equal(pod.automountServiceAccountToken, false);
  assert.deepEqual(pod.volumes.map(x => x.secret.secretName), [outputs.certificateSecret, outputs.clientSecret]);
  assert(!JSON.stringify(plan).includes('appwrite-wildcard'));
  assert.deepEqual(lanTLSPlan(config), lanTLSPlan(config));
});
test('wildcards, foreign domains and floating broker images are rejected', () => {
  for (const change of [{domain:'*.edge.edgez.biz'}, {domain:'invoice.evil.test'}, {image:'example/broker:latest'}]) assert.throws(() => lanTLSPlan({...config,...change}));
});
