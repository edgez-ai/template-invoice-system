#!/usr/bin/env python3
"""Verify an independent OAuth MCP session without printing credentials or records."""
import argparse
import ipaddress
import json
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import urlsplit

p=argparse.ArgumentParser()
p.add_argument('--credential-file',required=True)
p.add_argument('--address',help='Optional LAN/public IP override; HTTPS SNI verification is retained')
a=p.parse_args()
credential_path=Path(a.credential_file)
assert credential_path.stat().st_mode & 0o077 == 0,'Credential file must be owner-readable only'
credential=json.loads(credential_path.read_text())
u=urlsplit(credential['url'])
assert u.scheme=='https' and u.hostname and u.path=='/mcp/erp' and not u.query and not u.fragment and not u.username and not u.password
assert re.fullmatch(r'[A-Za-z0-9._-]+',credential['token'])
if a.address:ipaddress.ip_address(a.address)
session=None


def request(payload,authenticated=True):
    settings={'url':credential['url'],'request':'POST','data':json.dumps(payload)}
    config=[key+' = '+json.dumps(value) for key,value in settings.items()]
    headers=['Content-Type: application/json','Accept: application/json, text/event-stream','MCP-Protocol-Version: 2025-11-25']
    if authenticated:headers.append('Authorization: Bearer '+credential['token'])
    if session:headers.append('Mcp-Session-Id: '+session)
    config += ['header = '+json.dumps(value) for value in headers]
    with tempfile.TemporaryDirectory(prefix='edgez-mcp-check-') as tmp:
        response_headers=Path(tmp)/'headers';body=Path(tmp)/'body'
        args=['curl','--silent','--show-error','--max-time','60','--noproxy','*','--proto','=https',
            '--dump-header',str(response_headers),'--output',str(body),'--write-out','%{http_code}','--config','-']
        if a.address:args += ['--resolve',u.hostname+':443:'+a.address]
        result=subprocess.run(args,input='\n'.join(config)+'\n',text=True,capture_output=True)
        if result.returncode:raise RuntimeError('HTTPS MCP request failed; no credential/error payload was printed')
        status=int(result.stdout)
        response=body.read_text()
        raw_headers=response_headers.read_text()
        if status==401:return status,None,None
        assert status in (200,202), 'Unexpected MCP HTTP status '+str(status)
        sid=re.search(r'^mcp-session-id:\s*([^\r\n]+)',raw_headers,re.I|re.M)
        if not response.strip():return status,None,sid.group(1) if sid else None
        if response.lstrip().startswith('{'):data=json.loads(response)
        else:data=[json.loads(line[5:].strip()) for line in response.splitlines() if line.startswith('data:')][-1]
        return status,data,sid.group(1) if sid else None


init={'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-11-25',
    'capabilities':{},'clientInfo':{'name':'edgez-acceptance','version':'1.0'}}}
assert request(init,False)[0]==401
_,message,session=request(init)
assert message is not None, 'Authenticated MCP initialize was rejected'
assert 'result' in message
request({'jsonrpc':'2.0','method':'notifications/initialized'})
_,message,_=request({'jsonrpc':'2.0','id':2,'method':'tools/list','params':{}})
tools=message['result']['tools']
assert {t['name'] for t in tools}=={'list-invoices','get-invoice','list-bank-transactions'}
assert all(t['annotations']['readOnlyHint'] for t in tools)
counts={}
for index,name in enumerate(('list-invoices','list-bank-transactions'),3):
    _,message,_=request({'jsonrpc':'2.0','id':index,'method':'tools/call','params':{'name':name,'arguments':{'limit':1}}})
    assert 'result' in message and not message['result'].get('isError'),'Finance read call failed'
    content=message['result'].get('structuredContent')
    if content is None:
        text=next(row['text'] for row in message['result']['content'] if row['type']=='text')
        content=json.loads(text)
    if 'message' in content:content=content['message']
    counts[name]=len(content['items'])
_,denied,_=request({'jsonrpc':'2.0','id':5,'method':'tools/call','params':{'name':'delete_document','arguments':{}}})
assert denied.get('error') or denied.get('result',{}).get('isError')
print(json.dumps({'url':credential['url'],'address':a.address or 'system DNS','anonymous_denied':True,
    'tool_names':sorted(t['name'] for t in tools),'read_sample_counts':counts,'write_tool_denied':True}))
