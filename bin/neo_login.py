#!/usr/bin/env python3
"""neo login — authenticate with a NeoStudio (neokube.fr) account instead of pasting a shared
API key by hand. Exchanges email+password for a short-lived JWT (POST /api/cli/login), then
immediately mints a durable personal API key scoped to whatever this account was already
granted (POST /api/me/api-keys) and saves it exactly where neo_term.py already reads it from
(~/.neovibe/settings.local.json) — see neo_setup.py's `ask_api_key` for the manual equivalent.

The personal key is one per user (see CLAUDE-agent-client-provisioning.md / Plane NEOMN-10):
it carries this user's own team/agent access and consumption budget, not a shared secret.
"""
import getpass
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from neo_setup import _write_settings  # reuse the same settings.local.json writer
from neo_agents import print_agents, resolve_access  # show what this account can reach right after login

NEOSTUDIO_URL = "https://neostudio.neokube.fr"

BOLD = "\033[1m"
DIM = "\033[2m"
GREEN = "\033[32m"
RED = "\033[31m"
RESET = "\033[0m"


def _post_json(url: str, payload: dict, bearer: str | None = None) -> dict:
    headers = {"Content-Type": "application/json"}
    if bearer:
        headers["Authorization"] = f"Bearer {bearer}"
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read()).get("error", str(e))
        except (json.JSONDecodeError, AttributeError):
            detail = str(e)
        print(f"{RED}✗ {detail}{RESET}", file=sys.stderr)
        sys.exit(1)
    except urllib.error.URLError as e:
        print(f"{RED}✗ Could not reach {NEOSTUDIO_URL}: {e.reason}{RESET}", file=sys.stderr)
        sys.exit(1)


def main() -> None:
    print(f"{BOLD}=== neo login — NeoStudio account ==={RESET}")
    print(f"{DIM}Authenticates against {NEOSTUDIO_URL} and mints a personal API key for this machine.{RESET}")
    email = input(f"{BOLD}Email: {RESET}").strip()
    password = getpass.getpass(f"{BOLD}Password: {RESET}")
    if not email or not password:
        print("Empty email/password — nothing was saved.", file=sys.stderr)
        sys.exit(1)

    login = _post_json(f"{NEOSTUDIO_URL}/api/cli/login", {"email": email, "password": password})
    token = login.get("token")
    if not token:
        print(f"{RED}✗ Login did not return a token.{RESET}", file=sys.stderr)
        sys.exit(1)

    minted = _post_json(f"{NEOSTUDIO_URL}/api/me/api-keys", {"name": "neovibe"}, bearer=token)
    api_key = (minted.get("data") or {}).get("key")
    if not api_key:
        print(f"{RED}✗ Key generation did not return a key.{RESET}", file=sys.stderr)
        sys.exit(1)

    _write_settings(api_key)
    print(f"{GREEN}✓ Logged in as {login.get('email', email)} — personal key saved.{RESET}\n")

    access = resolve_access(api_key)
    if access:
        print_agents(access)


if __name__ == "__main__":
    main()
