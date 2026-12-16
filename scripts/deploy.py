#!/usr/bin/env python3
"""Deploy one environment: one rollout per service, one service at a time.

    scripts/deploy.py staging <commit-sha>
    scripts/deploy.py production v1.2.3
    scripts/deploy.py staging <commit-sha> --dry-run    # server-side check, changes nothing

Staging and production share one small node. Deploys used to `kubectl apply -k`
(which reset all six services to the manifests' `:staging` tag) and then
`kubectl set image` (which moved them on to the real one): twelve overlapping
rollouts. On 2026-12-16 that stalled the node and took production down.

So: render the overlay, put the real tag in before anything is applied, apply
everything else, then apply each service and wait for it before the next. If one
fails, the script stops and the services after it keep their old version.
Running it again is safe: a service already on the tag doesn't restart.

Standard library only (Python 3.10+), so it runs on a bare CI runner. It reads kustomize's own
output, which is regular, and refuses to continue if that isn't what it expects.
"""

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
IMAGE_PREFIX = "ghcr.io/duaneoca/jobradar"
# tracker-api first: it runs the migrations the others rely on.
SERVICES = ("tracker-api", "scraper", "ai-reviewer", "mcp-writer", "mcp-connector", "frontend")
# tracker-api may take 180 s to finish in-flight work before its replacement starts.
ROLLOUT_TIMEOUT = "400s"


def split(rendered: str, tag: str) -> tuple[str, dict[str, str]]:
    """(everything else, {service: its Deployment with the real image tag})."""
    rest, deployments = [], {}
    for doc in re.split(r"^---\n", rendered, flags=re.M):
        name = re.search(r"^metadata:\n(?:  .*\n)*?  name: (\S+)$", doc, re.M)
        service = name.group(1).removeprefix("jobradar-") if name else None
        if not re.search(r"^kind: Deployment$", doc, re.M) or service not in SERVICES:
            rest.append(doc)
            continue
        image = f"{IMAGE_PREFIX}-{service}"
        doc, n = re.subn(rf"(\bimage: ){re.escape(image)}:\S+$", rf"\g<1>{image}:{tag}", doc, flags=re.M)
        if n != 1 or service in deployments:
            sys.exit(f"{service}: expected one Deployment with one {image} image, found {n}")
        deployments[service] = doc
    missing = [s for s in SERVICES if s not in deployments]
    if missing:
        sys.exit(f"not in the rendered manifests: {', '.join(missing)}")
    return "---\n".join(rest), deployments


def kubectl(*args: str, stdin: str | None = None) -> None:
    subprocess.run(["kubectl", *args], input=stdin, text=True, check=True)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("environment", choices=("staging", "production"))
    p.add_argument("tag", help="image tag: a commit SHA for staging, vX.Y.Z for production")
    p.add_argument("--dry-run", action="store_true", help="validate against the cluster, change nothing")
    a = p.parse_args()
    if not re.fullmatch(r"[\w][\w.-]{0,127}", a.tag):
        p.error(f"not an image tag: {a.tag!r}")

    rendered = subprocess.run(["kubectl", "kustomize", str(ROOT / "k8s" / "overlays" / a.environment)],
                              capture_output=True, text=True, check=True).stdout
    rest, deployments = split(rendered, a.tag)
    dry = ("--dry-run=server",) if a.dry_run else ()

    print("── config, services, cron jobs, databases", flush=True)
    kubectl("apply", *dry, "-f", "-", stdin=rest)
    for service in SERVICES:
        print(f"── {service} → {a.tag}", flush=True)
        kubectl("apply", *dry, "-f", "-", stdin=deployments[service])
        if not a.dry_run:
            kubectl("rollout", "status", f"deployment/jobradar-{service}",
                    "-n", f"jobradar-{a.environment}", f"--timeout={ROLLOUT_TIMEOUT}")


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as exc:
        sys.exit(f"stopped: {' '.join(exc.cmd[:3])} failed" + (f"\n{exc.stderr}" if exc.stderr else ""))
