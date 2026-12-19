#!/usr/bin/env python3
"""Ping IndexNow (Bing/Yandex/Naver/Seznam) with changed URLs.

Usage: indexnow-ping.py <url> [<url> ...]
ChatGPT search draws on Bing's index; IndexNow gets new/changed pages
into Bing within minutes instead of waiting for a crawl (2026-12-19).
Key file: public/1d2ec627d7f54f6d8070bdb54c1aedfb.txt
"""
import json
import sys
import urllib.request

KEY = "1d2ec627d7f54f6d8070bdb54c1aedfb"
HOST = "cortexflow.tech"


def main() -> int:
    urls = sys.argv[1:]
    if not urls:
        print("Usage: indexnow-ping.py <url> [<url> ...]", file=sys.stderr)
        return 2
    body = json.dumps({
        "host": HOST,
        "key": KEY,
        "keyLocation": f"https://{HOST}/{KEY}.txt",
        "urlList": urls,
    }).encode()
    req = urllib.request.Request(
        "https://api.indexnow.org/indexnow",
        data=body,
        headers={"Content-Type": "application/json; charset=utf-8"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            print(f"IndexNow: HTTP {r.status} for {len(urls)} URL(s)")
            return 0
    except Exception as e:  # never fail a publish over a ping
        print(f"IndexNow ping failed (non-fatal): {e}")
        return 0


if __name__ == "__main__":
    sys.exit(main())
