#!/usr/bin/env python3
"""Run only on the assigned Docker host; never export credentials to the caller."""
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
    ids = subprocess.check_output(['docker','ps','-q','--filter','label=com.docker.compose.project='+args.compose_project,
                                  '--filter','label=com.docker.compose.service='+service]).decode().split()
    if len(ids) != 1:
        raise SystemExit('Expected one running '+service+' in the assigned project')
    containers[service] = ids[0]


def execute(service, code, payload=None):
    command = ['docker','exec','-i',containers[service],
               'env/bin/python' if service == 'backend' else 'python3','-c',code]
    result = subprocess.run(command, input=json.dumps(payload).encode(),capture_output=True)
    if result.returncode:
        raise RuntimeError(service+' managed UI setup failed; credential output was not logged')
    return json.loads(result.stdout)


# Values stay in captured pipes and process memory on this device. No shell
# arguments, local files, command output, ERP responses or audit records contain them.
credential = execute('contextforge', '''import os,json,pathlib,httpx
values=json.loads(pathlib.Path('/data/secrets.json').read_text())
email=os.environ.get('PLATFORM_ADMIN_EMAIL','admin@example.com')
password=values['PLATFORM_ADMIN_PASSWORD']
with httpx.Client(base_url='http://127.0.0.1:4444',trust_env=False,timeout=15,follow_redirects=False) as c:
 r=c.post('/auth/email/login',json={'email':email,'password':password});r.raise_for_status()
 c.post('/auth/email/logout',headers={'Authorization':'Bearer '+r.json()['access_token']}).raise_for_status()
print(json.dumps({'email':email,'password':password}))
''')
result = execute('backend', '''import sys,json,frappe
frappe.init(site='frontend',sites_path='sites');frappe.connect();frappe.set_user('Administrator')
try:
 payload=json.load(sys.stdin)
 doc=frappe.get_single('EdgeZ Control Settings')
 existing=doc.get_password('gateway_admin_password',raise_exception=False)
 if existing and (existing != payload['password'] or doc.gateway_admin_email != payload['email']):
  raise RuntimeError('Existing managed administrator differs; deliberate rotation required')
 doc.gateway_admin_email=payload['email'];doc.gateway_admin_password=payload['password'];doc.save()
 assert doc.get_password('gateway_admin_password')==payload['password']
 frappe.db.commit()
 print(json.dumps({'configured':True}))
except BaseException:
 frappe.db.rollback();raise
finally:frappe.destroy()
''', credential)
assert result == {'configured':True}
print('Native UI administrator configured in ERP encrypted Password storage; no credentials exported')
