#!/usr/bin/env python3
# Path: scripts/get_youtube_token.py
"""One-time local OAuth helper for The Redacted Files Brand Account.

Usage:
  python scripts/get_youtube_token.py --client-secret path/to/client_secret.json
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from google_auth_oauthlib.flow import InstalledAppFlow

SCOPES = [
    "[https://www.googleapis.com/auth/youtube.upload](https://www.googleapis.com/auth/youtube.upload)",
    "[https://www.googleapis.com/auth/youtube.readonly](https://www.googleapis.com/auth/youtube.readonly)",
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate YouTube OAuth refresh token.")
    parser.add_argument(
        "--client-secret",
        type=Path,
        default=Path("client_secret.json"),
        help="Path to Google Cloud OAuth Desktop client_secret.json",
    )
    args = parser.parse_args()

    if not args.client_secret.exists():
        raise FileNotFoundError(f"Client secret JSON not found: {args.client_secret}")

    flow = InstalledAppFlow.from_client_secrets_file(str(args.client_secret), scopes=SCOPES)
    creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")

    raw = json.loads(args.client_secret.read_text(encoding="utf-8"))
    cfg = raw.get("installed") or raw.get("web") or {}

    print("\n=== ADD THESE GITHUB SECRETS (The Redacted Files Brand Account) ===")
    print(f"GOOGLE_CLIENT_ID={cfg.get('client_id', '')}")
    print(f"GOOGLE_CLIENT_SECRET={cfg.get('client_secret', '')}")
    print(f"GOOGLE_REFRESH_TOKEN={creds.refresh_token or ''}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
