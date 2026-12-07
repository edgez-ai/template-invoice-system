#!/usr/bin/env python3
"""Configure a verified Sandbox application over HTTPS; never print credentials.

Requires cryptography in the operator's Python environment. The RSA key is sent
only to the assigned ERP's encrypted-password method, never to the bank API.
"""
import argparse
import base64
import http.cookiejar
import json
import os
from pathlib import Path
import re
import time
import urllib.error
import urllib.parse
import urllib.request

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--erp-url', required=True)
parser.add_argument('--application-id', default=os.environ.get('ENABLE_BANKING_APPLICATION_ID'))
parser.add_argument('--private-key-file', type=Path)
parser.add_argument('--erp-password-file', type=Path, required=True)
args = parser.parse_args()
origin = args.erp_url.rstrip('/')
parsed = urllib.parse.urlsplit(origin)
assert parsed.scheme == 'https' and parsed.hostname and not parsed.username and not parsed.password and not parsed.path and not parsed.query and not parsed.fragment
assert args.application_id and re.fullmatch(r'[a-f0-9-]{36}', args.application_id)
encoded_key = os.environ.get('ENABLE_BANKING_PRIVATE_KEY_B64')
escaped_key = os.environ.get('ENABLE_BANKING_PRIVATE_KEY')
assert sum(bool(v) for v in (args.private_key_file, encoded_key, escaped_key)) == 1, 'Supply exactly one private-key source'
if args.private_key_file:
    assert args.private_key_file.stat().st_size <= 65536
    private_key = args.private_key_file.read_text()
elif encoded_key:
    assert len(encoded_key) <= 90000
    private_key = base64.b64decode(encoded_key, validate=True).decode('utf-8')
else:
    private_key = escaped_key.replace('\\n', '\n')
assert len(private_key.encode()) <= 65536
key = serialization.load_pem_private_key(private_key.encode(), password=None)
def encoded(value):
    return base64.urlsafe_b64encode(json.dumps(value,separators=(',',':')).encode()).rstrip(b'=')
now = int(time.time())
unsigned = encoded({'typ':'JWT','alg':'RS256','kid':args.application_id}) + b'.' + encoded({'iss':'enablebanking.com','aud':'api.enablebanking.com','iat':now,'exp':now+300})
token = (unsigned + b'.' + base64.urlsafe_b64encode(key.sign(unsigned,padding.PKCS1v15(),hashes.SHA256())).rstrip(b'=')).decode()
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *values, **kwargs):
        raise RuntimeError('Unexpected integration redirect refused')
plain = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
with plain.open(urllib.request.Request('https://api.enablebanking.com/application',headers={'Authorization':'Bearer '+token}),timeout=30) as response:
    application = json.load(response)
assert application.get('environment') == 'SANDBOX' and application.get('active') and 'AIS' in application.get('services',[]), 'Expected an active Sandbox AIS application'
callback = origin + '/api/method/enable_banking.onboarding.callback'
assert callback in application.get('redirect_urls',[]), 'Register the exact ERP callback in the Sandbox application first'
password = re.search(r'^Password:\s*(.+)$',args.erp_password_file.read_text(),re.M).group(1)
jar = http.cookiejar.CookieJar()
client = urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect(),urllib.request.HTTPCookieProcessor(jar))
csrf = None
settings = 'Enable Banking Settings'
def rpc(method, payload):
    headers = {'Origin':origin,'X-Requested-With':'XMLHttpRequest','Content-Type':'application/json'}
    if csrf:
        headers['X-Frappe-CSRF-Token'] = csrf
    request = urllib.request.Request(origin+'/api/method/'+method,data=json.dumps(payload).encode(),headers=headers)
    with client.open(request,timeout=30) as response:
        return json.load(response)
try:
    assert rpc('login',{'usr':'Administrator','pwd':password})['message'] == 'Logged In'
    with client.open(origin+'/desk',timeout=30) as response:
        csrf = re.search(r'frappe.csrf_token\s*=\s*["\x27]([^"\x27]+)',response.read().decode()).group(1)
    existing = rpc('frappe.client.get',{'doctype':settings,'name':settings})['message']
    assert not existing.get('app_id') or existing['app_id'] == args.application_id, 'Refusing to overwrite a different bank application'
    rpc('frappe.client.set_value',{'doctype':settings,'name':settings,'fieldname':{'app_id':args.application_id,'redirect_url':callback,'enabled':0,'automatic_sync':0}})
    rpc('run_doc_method',{'dt':settings,'dn':settings,'method':'set_private_key','args':{'private_key':private_key}})
    checked = rpc('run_doc_method',{'dt':settings,'dn':settings,'method':'test_configuration'})['message']
    assert checked['environment'] == 'SANDBOX' and checked['active']
    rpc('frappe.client.set_value',{'doctype':settings,'name':settings,'fieldname':{'enabled':1,'automatic_sync':0,'private_key_configured':1}})
    print('Sandbox application verified and configured using encrypted ERP storage; automatic synchronization remains disabled')
finally:
    try:
        if csrf:
            rpc('logout',{})
    finally:
        jar.clear()
