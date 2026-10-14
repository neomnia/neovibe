#!/usr/bin/env python3
"""neo agents — list the agents available to the account behind the stored API key.

The key (whether minted via `neo login` or pasted manually via neo_setup.py) is scoped to a
subset of the account's teams (see NeoStudio's Entitlement model — CLAUDE-agent-client-
provisioning.md / Plane NEOMN-10). This resolves that scope via GET /api/access/resolve and
prints which agent(s) it unlocks — neokube manages the actual agent fleet, not neovibe itself,
so this list reflects whatever NeoStudio currently has configured for the account, nothing
hardcoded here.
"""
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from neo_setup import SETTINGS_FILE  # noqa: E402

NEOSTUDIO_URL = "https://neostudio.neokube.fr"

BOLD = "\033[1m"
DIM = "\033[2m"
GREEN = "\033[32m"
RED = "\033[31m"
YELLOW = "\033[33m"
RESET = "\033[0m"


def _load_api_key() -> str:
    try:
        return json.loads(SETTINGS_FILE.read_text()).get("api_key", "")
    except (FileNotFoundError, json.JSONDecodeError):
        return ""


def resolve_access(api_key: str) -> dict | None:
    """Returns the resolved Entitlement (userId/companyId/roles/allowedServices), or None if
    the key is invalid/revoked/NeoStudio is unreachable — callers decide how to report that."""
    req = urllib.request.Request(
        f"{NEOSTUDIO_URL}/api/access/resolve",
        headers={"Authorization": f"Bearer {api_key}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = json.loads(resp.read())
            return body.get("data")
    except (urllib.error.HTTPError, urllib.error.URLError, json.JSONDecodeError):
        return None


def print_agents(access: dict) -> None:
    agents = access.get("allowedServices") or []
    if not agents:
        print(f"{YELLOW}No agent available on this account yet — ask your NeoKube admin "
              f"to grant you access to a team.{RESET}")
        return
    print(f"{BOLD}Agents available on this account:{RESET}")
    for svc in agents:
        label = svc.get("label") or svc.get("name") or "?"
        agent_id = svc.get("chefAgentId") or "(no agent configured for this team yet)"
        print(f"  {GREEN}•{RESET} {label} {DIM}({agent_id}){RESET}")


def main() -> None:
    api_key = _load_api_key()
    if not api_key:
        print(f"{RED}✗ No API key found — run `neo login` or `neo` (first-run setup) first.{RESET}",
              file=sys.stderr)
        sys.exit(1)

    access = resolve_access(api_key)
    if not access:
        print(f"{RED}✗ Could not resolve this key against {NEOSTUDIO_URL} "
              f"(invalid/revoked key, or NeoStudio unreachable).{RESET}", file=sys.stderr)
        sys.exit(1)

    print_agents(access)


if __name__ == "__main__":
    main()
