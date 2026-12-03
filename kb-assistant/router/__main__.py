"""CLI: python -m router status | reset <model|all> | promote <model> | demote <model> | ask "<prompt>"."""
from __future__ import annotations

import argparse
import json
import logging
import sys

from core.config import _load_dotenv, ROOT  # noqa: F401  (memuat .env → OPENROUTER_API_KEY)

from .router import Router, RouterError


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="router", description="OpenRouter model router")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", help="tampilkan status tiap model")
    r = sub.add_parser("reset", help="hapus cooldown model (atau 'all')")
    r.add_argument("model", nargs="?", default="all")
    for name in ("promote", "demote"):
        sub.add_parser(name, help=f"{name} model di chain").add_argument("model")
    a = sub.add_parser("ask", help="kirim satu prompt lewat router")
    a.add_argument("prompt")
    p.add_argument("-v", "--verbose", action="store_true", help="tampilkan log JSON per percobaan")
    args = p.parse_args(argv)

    logging.basicConfig(level=logging.INFO if args.verbose else logging.WARNING, format="%(message)s", stream=sys.stderr)
    router = Router()
    try:
        if args.cmd == "status":
            for row in router.status():
                mark = "*" if row["active"] else " "
                print(f"{mark} [{row['chain']:<15}] {row['id']:<45} ctx={row['max_ctx']:<8} {row['status']}")
        elif args.cmd == "reset":
            router.reset(args.model)
            print(f"cooldown direset: {args.model}")
        elif args.cmd == "promote":
            router.promote(args.model)
            print(f"dipromosikan ke atas: {args.model}")
        elif args.cmd == "demote":
            router.demote(args.model)
            print(f"diturunkan ke bawah: {args.model}")
        elif args.cmd == "ask":
            data = router.chat({"messages": [{"role": "user", "content": args.prompt}]})
            print(data["choices"][0]["message"]["content"])
            print(json.dumps(data["_router"]), file=sys.stderr)
    except KeyError as e:
        print(e.args[0], file=sys.stderr)
        return 2
    except RouterError as e:
        print(str(e), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
