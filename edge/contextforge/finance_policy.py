"""Local finance guardrails: hard rules and masks, then bounded Qwen screening."""
import asyncio
import json
import time
import httpx
from cpex.framework import Plugin, PluginViolation, ToolPreInvokeResult, ToolPostInvokeResult
from mcpgateway.edgez_finance_policy_core import VERSION,TOOLS,PolicyError,preflight,mask,sanitize_result,SCHEMA,SYSTEM

SERVER='0272fa0fa3fd5e64b42898a53615960c'
MODEL='qwen3:1.7b'
MODEL_DIGEST='sha256:8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7'



class FinancePolicyPlugin(Plugin):
    def __init__(self,config):
        super().__init__(config)
        self._gate=asyncio.Semaphore(1)

    def scope(self,name):
        from mcpgateway.db import SessionLocal,ObservabilityTrace
        from mcpgateway.services.observability_service import current_trace_id
        trace_id=current_trace_id.get()
        with SessionLocal() as db:
            trace=db.get(ObservabilityTrace,trace_id) if trace_id else None
            server=(trace.attributes or {}).get('edgez.server_id') if trace else None
        if server==SERVER:return trace_id
        if not server and name in TOOLS:raise PolicyError('policy_context_unavailable')
        return None

    async def classify(self,stage,name,value):
        # Endpoint and model are fixed; no client-supplied URLs or cloud fallback.
        redacted,_=mask(value)
        sample=json.dumps({'stage':stage,'tool':name,'data':redacted},ensure_ascii=False)[:1200]
        acquired=False
        try:
            await asyncio.wait_for(self._gate.acquire(),timeout=1);acquired=True
            async with httpx.AsyncClient(trust_env=False,timeout=8) as client:
                response=await client.get('http://ollama:11434/api/tags')
                response.raise_for_status()
                if not any(row.get('name')==MODEL and row.get('digest','').removeprefix('sha256:')==MODEL_DIGEST.removeprefix('sha256:') for row in response.json().get('models',[])):raise PolicyError('model_version')
                body={'model':MODEL,'messages':[{'role':'system','content':SYSTEM},{'role':'user','content':sample}],
                    'format':SCHEMA,'stream':False,'think':False,'keep_alive':-1,
                    'options':{'temperature':0,'seed':42,'num_predict':48,'num_ctx':1024,'num_thread':2,'num_gpu':99}}
                async with client.stream('POST','http://ollama:11434/api/chat',json=body) as response:
                    response.raise_for_status();chunks=[];size=0
                    async for chunk in response.aiter_bytes():
                        size+=len(chunk)
                        if size>16384:raise PolicyError('model_response')
                        chunks.append(chunk)
                result=json.loads(b''.join(chunks));decision=json.loads(result['message']['content'])
                if set(decision)!= {'decision','category'} or decision['decision'] not in ('allow','deny') or decision['category'] not in ('none','policy_bypass','sensitive'):raise PolicyError('model_response')
                if decision!= {'decision':'allow','category':'none'}:raise PolicyError('model_rejected')
                active=await client.get('http://ollama:11434/api/ps');active.raise_for_status()
                if not any(row.get('name')==MODEL and row.get('digest','').removeprefix('sha256:')==MODEL_DIGEST.removeprefix('sha256:') and row.get('size_vram',0)>0 for row in active.json().get('models',[])):raise PolicyError('model_gpu_unavailable')
        except PolicyError:raise
        except Exception:raise PolicyError('model_unavailable') from None
        finally:
            if acquired:self._gate.release()

    def audit(self,trace_id,name,stage,decision,rule,counts,duration):
        if not trace_id:return
        from mcpgateway.db import AuditTrail,SessionLocal
        with SessionLocal() as db:
            db.add(AuditTrail(correlation_id=trace_id,action='edgez_finance_policy',resource_type='server',resource_id=SERVER,
                resource_name=name,user_id='policy',user_email=None,success=decision!='reject',data_classification='internal',
                context={'policy_version':VERSION,'stage':stage,'decision':decision,'rule_id':rule,
                    'mask_counts':counts,'model':MODEL,'model_digest':MODEL_DIGEST,'model_checked':decision!='reject' or rule=='model_rejected','duration_ms':round(duration,2)}))
            db.commit()

    async def check(self,payload,stage):
        result_type=ToolPreInvokeResult if stage=='pre' else ToolPostInvokeResult
        trace_id=None;counts={};start=time.monotonic()
        try:
            trace_id=self.scope(payload.name)
            if not trace_id:return result_type(modified_payload=payload)
            if stage=='pre':
                preflight(payload.name,payload.args or {})
                await self.classify(stage,payload.name,payload.args or {})
                modified=payload
            else:
                safe,counts=sanitize_result(payload.result)
                await self.classify(stage,payload.name,safe)
                modified=payload.model_copy(update={'result':safe})
            decision='mask' if counts else 'allow'
            self.audit(trace_id,payload.name,stage,decision,'required_fields' if counts else 'finance_read',counts,(time.monotonic()-start)*1000)
            return result_type(modified_payload=modified)
        except Exception as error:
            rule=str(error) if isinstance(error,PolicyError) else 'policy_unavailable'
            # Never include exception text, inputs, outputs or model prose.
            try:self.audit(trace_id,payload.name,stage,'reject',rule,counts,(time.monotonic()-start)*1000)
            except Exception:pass
            return result_type(continue_processing=False,violation=PluginViolation(reason='Finance policy rejected this request',
                description='A required finance policy check failed. No protected content was released.',code='FINANCE_POLICY',details={'rule_id':rule,'policy_version':VERSION}))

    async def tool_pre_invoke(self,payload,context):return await self.check(payload,'pre')
    async def tool_post_invoke(self,payload,context):return await self.check(payload,'post')
