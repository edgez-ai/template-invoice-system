#!/usr/bin/env python3
"""Build a private plugin archive containing endpoint metadata, never credentials."""
import argparse
import json
import re
from pathlib import Path
from urllib.parse import urlsplit
import zipfile

p=argparse.ArgumentParser()
p.add_argument('--origin',required=True)
p.add_argument('--output',required=True)
p.add_argument('--registered-app-id',help='Verified owned ChatGPT MCP connection App ID for a private web/desktop wrapper')
a=p.parse_args()
origin=a.origin.rstrip('/')
u=urlsplit(origin)
assert u.scheme=='https' and u.hostname and not u.path and not u.username and not u.password and not u.query and not u.fragment
assert u.port in (None,443)
root=Path(__file__).parent
manifest=json.loads((root/'plugin.json').read_text())
assert len(manifest['extensions']['com.openai']['interface']['shortDescription'])<=30
mcp={'$schema':'https://agent-plugins.org/schemas/1.0.0/mcp.schema.json','mcpServers':{
    'edgez-finance':{'type':'streamable-http','url':origin+'/mcp/erp','extensions':{'com.openai':{
        'auth':{'type':'oauth','authorizationUrl':origin+'/oauth/finance/authorize',
                'tokenUrl':origin+'/oauth/finance/token','baseScopes':['finance.read'],
                'authorizationServerBase':origin+'/oauth/finance','resource':origin+'/mcp/erp',
                'client':{'mode':'provided','clientId':'edgez-finance-chatgpt','tokenEndpointAuthMethod':'none'}}}}}}}
if a.registered_app_id:
    assert re.fullmatch(r'asdk_app_[a-f0-9]{32}',a.registered_app_id)
    manifest['extensions']['com.openai']['apps']='./.app.json'
out=Path(a.output)
assert out.is_absolute() and not out.is_relative_to(root.resolve())
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
    z.writestr('edgez-finance/plugin.json',json.dumps(manifest,indent=2)+'\n')
    if a.registered_app_id:
        z.writestr('edgez-finance/.app.json',json.dumps({'apps':{'edgez-finance':{'id':a.registered_app_id}}},indent=2)+'\n')
    else:
        z.writestr('edgez-finance/mcp.json',json.dumps(mcp,indent=2)+'\n')
        z.writestr('edgez-finance/.mcp.json',json.dumps({'mcpServers':mcp['mcpServers']},indent=2)+'\n')
    legacy={key:manifest[key] for key in ('name','version','description','author')}
    legacy.update(interface=manifest['extensions']['com.openai']['interface'],keywords=[],skills='./skills')
    if a.registered_app_id:legacy['apps']='./.app.json'
    else:legacy['mcpServers']='./.mcp.json'
    z.writestr('edgez-finance/.codex-plugin/plugin.json',json.dumps(legacy,indent=2)+'\n')
    for path in (root/'assets/finance.svg',root/'skills/finance-read/SKILL.md'):
        z.write(path,'edgez-finance/'+str(path.relative_to(root)))
with zipfile.ZipFile(out) as z:
    assert len(z.namelist())==(5 if a.registered_app_id else 6) and not z.testzip()
print('Private plugin archive created; includes no connection credentials')
