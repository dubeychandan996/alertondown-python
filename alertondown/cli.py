"""Minimal CLI entrypoint for alertondown-python."""

from __future__ import annotations

import json
import sys
from .client import AlertOnDown, SDK_VERSION


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if not args or args[0] in ("-h", "--help", "help"):
        print(f"alertondown-py v{SDK_VERSION} — Usage: alertondown-py <check|ssl|dns|rbl|headers> <target>")
        return 0
    if args[0] in ("-v", "--version"):
        print(f"alertondown-py v{SDK_VERSION}")
        return 0
    if len(args) < 2:
        print("Error: missing target URL or domain.", file=sys.stderr)
        return 2

    cmd, target = args[0], args[1]
    client = AlertOnDown()
    dispatch = {
        "check": client.check_http,
        "ssl": client.check_ssl,
        "dns": client.check_dns,
        "rbl": client.check_rbl,
        "headers": client.check_headers,
    }
    if cmd not in dispatch:
        print(f"Unknown command '{cmd}'. Expected one of: {', '.join(dispatch)}", file=sys.stderr)
        return 2
    res = dispatch[cmd](target)
    print(json.dumps(res, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
