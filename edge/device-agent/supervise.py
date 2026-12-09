"""Run device and ContextForge processes with separate operating-system identities."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
from urllib.parse import urlsplit

AGENT = Path("/opt/edgez-agent")
UI = "/opt/edgez-console"
DATA = "/var/lib/contextforge"
CONFIG = Path("/etc/edgez/contextforge.json")
stopping = False


def stop(_signum, _frame):
    global stopping
    stopping = True


def launch(argv, directory, environment, uid=None):
    if uid is not None:
        argv = [sys.executable, str(AGENT / "unprivileged.py"), *argv]
    return subprocess.Popen(
        argv, cwd=directory, env=environment, start_new_session=True,
        user=uid, group=uid, extra_groups=() if uid is not None else None,
    )


def main():
    if len(sys.argv) > 1:
        os.execv(AGENT / "agent", [str(AGENT / "agent"), *sys.argv[1:]])
    config = json.loads(CONFIG.read_text())
    console_origin = os.environ["EDGEZ_CONSOLE_ORIGIN"]
    if urlsplit(console_origin).hostname == urlsplit(config["gateway"]["APP_DOMAIN"]).hostname:
        raise ValueError("The device console and ERP require separate hostnames for cookie isolation")
    worker_env = {key: os.environ[key] for key in ("PATH", "LANG", "PYTHONPATH", "PYTHONUNBUFFERED") if key in os.environ}
    gateway = worker_env | config["gateway"] | {
        "HOME": DATA, "HOST": "127.0.0.1", "PORT": "4446",
        "DATABASE_URL": f"sqlite:///{DATA}/contextforge.db",
        "EDGEZ_CONTEXTFORGE_DATA": DATA, "FORWARDED_ALLOW_IPS": "127.0.0.1",
    }
    console = worker_env | {
        "HOST": "127.0.0.1", "PORT": "3000", "NODE_ENV": "production",
        "CONTEXTFORGE_URL": "http://127.0.0.1:4446", "COOKIE_SECURE": "true",
        "PUBLIC_ORIGIN": console_origin, "LOG_LEVEL": "warn",
        "REDIS_URL": config["redis_url"], "REDIS_KEY_PREFIX": "edgez-device-console",
        "SESSION_TTL_SECONDS": "3600", "SSO_ENABLED": "false", "TRUST_PROXY": "false",
    }
    children = {}
    workers = {
        "ContextForge": ([sys.executable, "/app/edgez-entrypoint.py"], "/app", gateway, 10001),
        "ContextForge UI": (["/usr/local/bin/node", "dist/index.js"], UI, console, 10002),
    }
    try:
        children["agent"] = launch([str(AGENT / "agent")], AGENT, os.environ.copy())
        retry_after = dict.fromkeys(workers, 0.0)
        while not stopping and children["agent"].poll() is None:
            now = time.monotonic()
            for name, settings in workers.items():
                worker = children.get(name)
                if worker is not None and worker.poll() is not None:
                    print(f"{name} exited with status {worker.returncode}; retrying in 10 seconds", flush=True)
                    del children[name]
                    retry_after[name] = now + 10
                if name not in children and now >= retry_after[name]:
                    children[name] = launch(*settings)
            time.sleep(0.5)
        return 0 if stopping else (children["agent"].returncode or 1)
    finally:
        for child in children.values():
            if child.poll() is None:
                try:
                    os.killpg(child.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
        deadline = time.monotonic() + 8
        for child in children.values():
            try:
                child.wait(timeout=max(0.1, deadline - time.monotonic()))
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(child.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                child.wait()


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    sys.exit(main())
