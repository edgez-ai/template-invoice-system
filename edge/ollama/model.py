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

MODEL='qwen3:0.6b'
DIGEST='sha256:7df6b6e09427a769808717c0a93cadc4ae99ed4eb8bf5ca557c90846becea435'
BASE='http://127.0.0.1:11434'

def request(path,body=None,timeout=30):
    raw=json.dumps(body).encode() if body is not None else None
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(urllib.request.Request(BASE+path,data=raw,headers={'Content-Type':'application/json'}),timeout=timeout) as response:
        return json.load(response)

def verify():
    manifest=Path(os.environ['OLLAMA_MODELS'])/'manifests/registry.ollama.ai/library/qwen3/0.6b'
    assert 'sha256:'+hashlib.sha256(manifest.read_bytes()).hexdigest()==DIGEST,'Packaged model manifest mismatch'

def ready(gpu=True):
    verify()
    models=request('/api/ps')['models']
    assert any(row.get('name')==MODEL and row.get('digest')==DIGEST and (not gpu or row.get('size_vram',0)>0) for row in models),'Required GPU model is not resident'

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
            verify()
        elif command=='serve':
            verify()
            request('/api/generate',{'model':MODEL,'prompt':'Return only OK.','stream':False,'think':False,'keep_alive':-1,
                'options':{'num_ctx':1024,'num_predict':4,'num_thread':2,'num_gpu':99}},timeout=120)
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
