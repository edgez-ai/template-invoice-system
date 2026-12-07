#!/usr/bin/env python3
"""Run on the assigned Docker host. Tokens travel only in captured pipes."""
import argparse
import json
import re
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument('--compose-project', required=True)
args = parser.parse_args()
if not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,127}', args.compose_project):
    parser.error('Invalid Compose project')
containers = {}
for service in ('contextforge', 'backend'):
    ids = subprocess.check_output(['docker', 'ps', '-q', '--filter', 'label=com.docker.compose.project='+args.compose_project,
                                   '--filter', 'label=com.docker.compose.service='+service]).decode().split()
    if len(ids) != 1:
        raise SystemExit('Expected one running '+service+' in the assigned project')
    containers[service] = ids[0]


def execute(service, code, payload=None):
    command = ['docker', 'exec', '-i', containers[service],
               'env/bin/python' if service == 'backend' else 'python3', '-c', code]
    result = subprocess.run(command, input=json.dumps(payload).encode(), capture_output=True)
    if result.returncode:
        raise RuntimeError(service+' integration operation failed; no credential output was retained')
    return json.loads(result.stdout)


ERP_PREFIX = '''import sys,json,frappe
from edgez_control import api
frappe.init(site="frontend",sites_path="sites");frappe.connect();frappe.set_user("Administrator")
'''
existing = execute('backend', ERP_PREFIX+'''try:
 print(json.dumps({"configured":api.configuration()["gateway_configured"]}))
finally:frappe.destroy()
''')
if existing['configured']:
    raise SystemExit('Gateway already configured; use the ERP UI for deliberate credential rotation')

GATEWAY_PREFIX = '''import json,pathlib,httpx,uuid
values=json.loads(pathlib.Path("/data/secrets.json").read_text())
c=httpx.Client(base_url="http://127.0.0.1:4444",trust_env=False,timeout=30)
r=c.post("/auth/email/login",json={"email":"admin@example.com","password":values["PLATFORM_ADMIN_PASSWORD"]});r.raise_for_status()
auth={"Authorization":"Bearer "+r.json()["access_token"]}
'''
credential = execute('contextforge', GATEWAY_PREFIX+'''try:
 r=c.post("/tokens",headers=auth,json={"name":"ERP inventory "+uuid.uuid4().hex[:8],"expires_in_days":90,"scope":{"permissions":["tools.read"]}});r.raise_for_status();data=r.json()
 headers={"Authorization":"Bearer "+data["access_token"]}
 try:
  assert c.get("/tools",headers=headers).status_code==200
  assert c.get("/tokens",headers=headers).status_code==403
 except BaseException:
  c.delete("/tokens/"+data["token"]["id"],headers=auth).raise_for_status();raise
 print(json.dumps({"token":data["access_token"],"id":data["token"]["id"]}))
finally:
 c.post("/auth/email/logout",headers=auth);c.close()
''')
try:
    result = execute('backend', ERP_PREFIX+'''try:
 payload=json.load(sys.stdin);api.save_gateway(enabled=1,token=payload["token"])
 state=api.gateway_status();assert state["connected"];frappe.db.commit()
 print(json.dumps({"connected":True,"tools":len(state["tools"])}))
except BaseException:
 frappe.db.rollback();raise
finally:frappe.destroy()
''', credential)
except BaseException:
    execute('contextforge', GATEWAY_PREFIX+'''import sys
try:
 payload=json.load(sys.stdin);c.delete("/tokens/"+payload["id"],headers=auth).raise_for_status();print("{}")
finally:
 c.post("/auth/email/logout",headers=auth);c.close()
''', {'id': credential['id']})
    raise
print('ERP gateway connected; tool count:', result['tools'])
print('Credential encrypted in ERP; 90-day tools.read scope; other token listing denied')
