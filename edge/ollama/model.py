"""Package immutable model files; GPU-required readiness, no cloud or host ports."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
import urllib.request

MODEL='qwen3:1.7b'
DIGEST='sha256:8f68893c685c3ddff2aa3fffce2aa60a30bb2da65ca488b61fff134a4d1730e7'
BASE='http://127.0.0.1:11434'

def request(path,body=None,timeout=30):
    raw=json.dumps(body).encode() if body is not None else None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(urllib.request.Request(BASE+path,data=raw,headers={'Content-Type':'application/json'}),timeout=timeout) as response:
        return json.load(response)

def verify(blobs=False):
    lock=json.loads(Path('/opt/edgez/model-lock.json').read_text())
    folder=Path(os.environ['OLLAMA_MODELS'])
    manifest=folder/'manifests/registry.ollama.ai/library/qwen3/1.7b'
    actual=json.loads(manifest.read_text());expected=lock['manifest']
    # Ollama 0.40.17 appends a provenance layer referencing the registry manifest.
    provenance={'mediaType':expected['mediaType'],'digest':lock['registryDigest'],'size':lock['registrySize']}
    extended={**expected,'layers':[*expected['layers'],provenance]}
    assert actual in (expected,extended),'Packaged model manifest mismatch'
    if blobs:
        for descriptor in [actual['config'],*actual['layers']]:
            path=folder/'blobs'/descriptor['digest'].replace(':','-')
            digest=hashlib.sha256()
            with path.open('rb') as stream:
                for chunk in iter(lambda:stream.read(1024*1024),b''):digest.update(chunk)
            assert path.stat().st_size==descriptor['size'] and 'sha256:'+digest.hexdigest()==descriptor['digest'],'Packaged model blob mismatch'

def ready(gpu=True):
    verify()
    models=request('/api/ps')['models']
    assert any(row.get('name')==MODEL and row.get('digest','').removeprefix('sha256:')==DIGEST.removeprefix('sha256:') and (not gpu or row.get('size_vram',0)>0) for row in models),'Required GPU model is not resident'

def main():
    command=sys.argv[1]
    if command=='health':ready();return
    child=subprocess.Popen(['ollama','serve'],stdout=sys.stderr,stderr=sys.stderr)
    signal.signal(signal.SIGTERM,lambda *_:child.terminate())
    signal.signal(signal.SIGINT,lambda *_:child.terminate())
    try:
        for _ in range(90):
            if child.poll() is not None:raise RuntimeError('Ollama exited during initialization')
            try:request('/api/version',timeout=2);break
            except Exception:time.sleep(1)
        else:raise RuntimeError('Ollama initialization timed out')
        if command=='package':
            request('/api/pull',{'model':MODEL,'stream':False},timeout=1200)
            verify(blobs=True)
        elif command=='serve':
            verify()
            request('/api/generate',{'model':MODEL,'prompt':'Return only OK.','stream':False,'think':False,'keep_alive':-1,
                'options':{'num_ctx':2048,'num_predict':4,'num_thread':2,'num_gpu':99}},timeout=120)
            ready()
            print('Pinned Qwen policy model ready on GPU',flush=True)
            child.wait()
        else:raise RuntimeError('Unknown model lifecycle operation')
    finally:
        if child.poll() is None:child.terminate()
        try:child.wait(timeout=15)
        except subprocess.TimeoutExpired:child.kill();child.wait()
        if command=='package':shutil.rmtree(os.environ.get('HOME','/root'),ignore_errors=True)

if __name__=='__main__':main()
