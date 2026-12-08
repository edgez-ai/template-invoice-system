#!/usr/bin/env python3
"""Normalize `docker compose config --format json --no-interpolate` for EdgeZ.
Run from repo root; output is deterministic and contains no credentials.
"""
import json
from pathlib import Path
import sys

raw = json.load(sys.stdin)
allowed = {"image", "platform", "command", "entrypoint", "environment", "volumes", "depends_on",
           "restart", "healthcheck", "stop_signal", "stop_grace_period", "runtime"}
result = {"services": {}, "volumes": {name: {} for name in raw["volumes"]}}
for name, original in raw["services"].items():
    unknown = set(original) - allowed - {"networks", "ports"}
    if unknown:
        raise ValueError(f"Unsupported service settings in {name}: {sorted(unknown)}")
    if set(original.get("networks", {})) - {"default"}:
        raise ValueError("External/custom networks require an explicit platform contract")
    if original.get("ports") and name != "frontend":
        raise ValueError("Only the standalone frontend may publish a port")
    service = {key: value for key, value in original.items() if key in allowed}
    if "runtime" in service and service["runtime"] != "nvidia":
        raise ValueError("Only the explicit NVIDIA runtime is supported")
    if "OLLAMA_POLICY_IMAGE" in service["image"]:
        service["image"] = json.loads(Path("edge/ollama/image.json").read_text())["image"]
    if "CONTEXTFORGE_WEB_UI_IMAGE" in service["image"]:
        service["image"] = json.loads(Path("edge/contextforge-web-ui/image.json").read_text())["image"]
    if "CONTEXTFORGE_IMAGE" in service["image"]:
        service["image"] = json.loads(Path("edge/contextforge/image.json").read_text())["image"]
    if "ERPNEXT_IMAGE" in service["image"]:
        service["image"] = "{{ERPNEXT_IMAGE}}"
    if "volumes" in service:
        service["volumes"] = [v if isinstance(v, str) else v["source"] + ":" + v["target"] + (":ro" if v.get("read_only") else "") for v in service["volumes"]]
    for options in service.get("depends_on", {}).values():
        options.pop("required", None)
        options.pop("restart", None)
    for key, value in service.get("environment", {}).items():
        if "ERPNEXT_PUBLIC_URL" in value:
            service["environment"][key] = value.replace("${ERPNEXT_PUBLIC_URL:?Set the external HTTPS origin}", "{{ERPNEXT_PUBLIC_URL}}").replace("${ERPNEXT_PUBLIC_URL}", "{{ERPNEXT_PUBLIC_URL}}")
    for key in ["command", "entrypoint"]:
        if key in service:
            service[key] = [value.replace("$$", "$") for value in service[key]]
    result["services"][name] = service
print(json.dumps(result, indent=2, sort_keys=True))
