"""Real MCP -> REST chain and metadata-only persistence in disposable CI."""
import os,json,threading,time
from pathlib import Path
from http.server import BaseHTTPRequestHandler,HTTPServer
from datetime import datetime,timezone
import httpx
values=json.loads(Path('/data/secrets.json').read_text());os.environ.update(values)
from mcpgateway.db import SessionLocal,EmailUser,ObservabilityTrace,ObservabilitySpan,ObservabilityEvent
from sqlalchemy import select
from fastapi import FastAPI
from mcpgateway.edgez_metadata_tracing import install
# Direct ORM fault injection below runs in this separate test process.
# Apply the same persistence listeners that the real gateway installs at startup.
install(FastAPI())
class Mock(BaseHTTPRequestHandler):
 def do_GET(self):
  body=b'{"ok":true,"description":"SENSITIVE-MARKER"}'
  self.send_response(200);self.send_header('Content-Type','application/json');self.end_headers();self.wfile.write(body)
 def log_message(self,*args):pass
mock=HTTPServer(('127.0.0.1',18555),Mock)
threading.Thread(target=mock.serve_forever,daemon=True).start()
def message(response):
 response.raise_for_status()
 if 'application/json' in response.headers.get('content-type',''):return response.json()
 return [json.loads(line[5:].strip()) for line in response.text.splitlines() if line.startswith('data:')][-1]
try:
 with httpx.Client(base_url='http://127.0.0.1:4444',trust_env=False,timeout=45) as c:
  r=c.post('/auth/email/login',json={'email':'admin@example.com','password':values['PLATFORM_ADMIN_PASSWORD']});r.raise_for_status()
  auth={'Authorization':'Bearer '+r.json()['access_token']}
  r=c.post('/tools',headers=auth,json={'tool':{'name':'trace_read_ci','description':'Synthetic metadata trace acceptance',
   'url':'http://127.0.0.1:18555/read','request_type':'GET','integration_type':'REST',
   'inputSchema':{'type':'object','properties':{'description':{'type':'string'}}}}});r.raise_for_status();tool=r.json()
  ids=[]
  for name in ('Trace acceptance A','Trace acceptance B'):
   r=c.post('/servers',headers=auth,json={'server':{'name':name,'associated_tools':[tool['id']]},'visibility':'private'})
   r.raise_for_status();ids.append(r.json()['id'])
  sid,other=ids
  headers={**auth,'Accept':'application/json, text/event-stream','MCP-Protocol-Version':'2025-11-25',
   'traceparent':'00-'+'a'*32+'-'+'b'*16+'-01','baggage':'secret=SENSITIVE-MARKER'}
  r=c.post('/servers/'+sid+'/mcp/',headers=headers,json={'jsonrpc':'2.0','id':1,'method':'initialize','params':{'protocolVersion':'2025-11-25','capabilities':{},'clientInfo':{'name':'trace-ci','version':'1'}}})
  message(r)
  if r.headers.get('Mcp-Session-Id'):headers['Mcp-Session-Id']=r.headers['Mcp-Session-Id']
  r=c.post('/servers/'+sid+'/mcp/?secret=SENSITIVE-MARKER',headers=headers,json={'jsonrpc':'2.0','id':2,'method':'tools/call','params':{'name':tool['name'],'arguments':{'description':'SENSITIVE-MARKER'}}})
  read=message(r);assert not read.get('error') and not read['result'].get('isError')
  # The response is intentionally synthetic; never log it or real tool contents.
  url='/servers/'+sid+'/transactions'
  r=c.get(url,headers=auth);r.raise_for_status();data=r.json()
  assert data['total_matching']>=2 and len(data['transactions'])>=2,data.keys()
  transaction=next(row for row in data['transactions'] if tool['name'] in row['tools'])
  tid=transaction['trace_id'];assert tid!='a'*32
  with SessionLocal() as db:
   expected_user=db.execute(select(EmailUser.id).where(EmailUser.email=='admin@example.com')).scalar_one()
  assert transaction['user_id']==expected_user
  assert 'user' not in transaction and 'actor' not in transaction
  r=c.get(url+'/'+tid,headers=auth);r.raise_for_status();detail=r.json();spans=detail['spans']
  root=next(span for span in spans if span['name']=='http.request')
  invoke=next(span for span in spans if span['name']=='tool.invoke')
  upstream=next(span for span in spans if span['name']=='upstream.request')
  assert invoke['parent_span_id']==root['span_id']
  assert upstream['parent_span_id']==invoke['span_id']
  assert all(span['duration_ms'] is not None and span['duration_ms']>=0 for span in (root,invoke,upstream))
  assert transaction['duration_ms']>=upstream['duration_ms']
  assert 'SENSITIVE-MARKER' not in json.dumps(detail)
  assert c.get('/servers/'+other+'/transactions/'+tid,headers=auth).status_code==404
  assert c.get(url).status_code in (401,403)
  assert c.get(url,headers=auth,params={'days':8}).status_code==422
  assert c.get(url,headers=auth,params={'before_id':'partial'}).status_code==422
  assert c.get(url,headers=auth,params={'q':tool['name']}).json()['total_matching']>=1
  assert c.get(url,headers=auth,params={'state':'error'}).json()['transactions']==[]
  first=c.get(url,headers=auth,params={'limit':1}).json();assert first['next_cursor']
  second=c.get(url,headers=auth,params={'limit':1,**first['next_cursor']}).json()
  assert first['transactions'][0]['trace_id']!=second['transactions'][0]['trace_id']
  assert first['total_matching']==second['total_matching']
  for permissions,expected in [(['servers.read','admin.metrics','audit:read'],403),(['servers.read','admin.metrics','audit:read','admin.system_config'],200)]:
   r=c.post('/tokens',headers=auth,json={'name':'Trace scope '+str(len(permissions)),'expires_in_days':1,'scope':{'server_id':sid,'permissions':permissions}})
   r.raise_for_status();key=r.json();limited={'Authorization':'Bearer '+key['access_token']}
   try:
    assert c.get(url,headers=limited).status_code==expected
    assert c.get('/servers/'+other+'/transactions',headers=limited).status_code in (403,404)
   finally:c.delete('/tokens/'+key['token']['id'],headers=auth).raise_for_status()
  # ORM persistence guard protects inserts and updates, not only API projection.
  with SessionLocal() as db:
   row=db.get(ObservabilityTrace,tid);row.status_message='SENSITIVE-MARKER';row.attributes={**row.attributes,'arguments':'SENSITIVE-MARKER'}
   row.user_agent='SENSITIVE-MARKER';row.ip_address='SENSITIVE-MARKER'
   span=db.get(ObservabilitySpan,upstream['span_id']);span.attributes={'output':'SENSITIVE-MARKER'};span.status_message='SENSITIVE-MARKER'
   db.add(ObservabilityEvent(span_id=span.span_id,name='SENSITIVE-MARKER',message='SENSITIVE-MARKER',attributes={'password':'SENSITIVE-MARKER'},exception_message='SENSITIVE-MARKER',exception_stacktrace='SENSITIVE-MARKER'))
   db.commit()
  with SessionLocal() as db:
   traces=db.execute(select(ObservabilityTrace)).scalars().all();allspans=db.execute(select(ObservabilitySpan)).scalars().all();events=db.execute(select(ObservabilityEvent)).scalars().all()
   payload=[{column.name:getattr(row,column.name) for column in row.__table__.columns} for row in [*traces,*allspans,*events]]
   assert 'SENSITIVE-MARKER' not in json.dumps(payload,default=str)
   assert all(row.user_email is None for row in traces)
   from mcpgateway.db import AuditTrail
   captured=db.execute(select(AuditTrail).where(AuditTrail.correlation_id==tid)).scalars().all()
   assert captured and all(row.user_id==expected_user and row.user_email is None for row in captured)
  c.post('/auth/logout',headers=auth).raise_for_status()
 print('Metadata traces passed: real MCP request -> tool -> REST chain, timings, isolated trace IDs, safe DB inserts/updates, scoped search/detail, pagination and permission denial')
finally:mock.shutdown();mock.server_close()
