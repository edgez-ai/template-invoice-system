"""Generate a device-owned gateway config and an ERP stack for the cutover."""
import argparse
import json
from pathlib import Path
from urllib.parse import urlsplit


def prepare(stack, erp_origin):
    origin = urlsplit(erp_origin)
    if (origin.scheme != "https" or not origin.hostname or origin.username is not None
            or origin.path or origin.query or origin.fragment):
        raise ValueError("ERP origin must be an exact HTTPS origin")
    services = stack["services"]
    gateway = {
        key: value.replace("{{ERPNEXT_PUBLIC_URL}}", erp_origin)
        for key, value in services["contextforge"]["environment"].items()
    }
    for key in ("HOST", "PORT", "DATABASE_URL"):
        del gateway[key]
    config = {"gateway": gateway, "redis_url": "redis://contextforge-ui-redis:6379/0"}
    for service in ("contextforge", "contextforge-ui", "contextforge-ui-redis"):
        del services[service]
    # The named volumes stay declared through the cutover. Their existing data
    # will be mounted by the device container and its session-store service.
    return stack, config


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stack", type=Path, default=Path(__file__).parents[1] / "stack.json")
    parser.add_argument("--erp-origin", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(mode=0o700, parents=True, exist_ok=True)
    stack, config = prepare(json.loads(args.stack.read_text()), args.erp_origin)
    for name, value in (("stack.json", stack), ("contextforge.json", config)):
        with (args.output / name).open("x") as stream:
            json.dump(value, stream, indent=2)
            stream.write("\n")
