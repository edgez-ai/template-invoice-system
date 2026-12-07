#!/usr/bin/env python3
"""Build a private plugin archive containing endpoint metadata, never credentials."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit
import zipfile

p=argparse.ArgumentParser()
p.add_argument('--origin',required=True)
p.add_argument('--output',required=True)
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
out=Path(a.output)
assert out.is_absolute() and not out.is_relative_to(root.resolve())
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
    z.writestr('edgez-finance/plugin.json',json.dumps(manifest,indent=2)+'\n')
    z.writestr('edgez-finance/mcp.json',json.dumps(mcp,indent=2)+'\n')
    z.writestr('edgez-finance/.mcp.json',json.dumps({'mcpServers':mcp['mcpServers']},indent=2)+'\n')
    legacy={key:manifest[key] for key in ('name','version','description','author')}
    legacy.update(interface=manifest['extensions']['com.openai']['interface'],keywords=[],skills='./skills',mcpServers='./.mcp.json')
    z.writestr('edgez-finance/.codex-plugin/plugin.json',json.dumps(legacy,indent=2)+'\n')
    for path in (root/'assets/finance.svg',root/'skills/finance-read/SKILL.md'):
        z.write(path,'edgez-finance/'+str(path.relative_to(root)))
with zipfile.ZipFile(out) as z:
    assert len(z.namelist())==6 and not z.testzip()
print('Private plugin archive created; includes no connection credentials')
