from __future__ import annotations

import argparse
import json
import os

from .config import Config
from .store import Store


def main() -> None:
    parser = argparse.ArgumentParser(prog="waive", description="One penalty. One appeal. Make it count.")
    sub = parser.add_subparsers(dest="command", required=True)

    serve = sub.add_parser("serve", help="Start the WAIVE application")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8765)

    demo = sub.add_parser("demo", help="Run the three-agent acceptance demonstration")
    demo.add_argument("--no-ui-capture", action="store_true")

    sub.add_parser("verify", help="Verify audit chain and appeal invariants")
    sub.add_parser("attacks", help="Run the adversarial Trap Pack")

    args = parser.parse_args()

    if args.command == "serve":
        import uvicorn

        uvicorn.run("waive.app:app", host=args.host, port=args.port, log_level="info")
        return

    if args.command == "demo":
        from .demo import run_demo

        trace = run_demo(capture_ui=not args.no_ui_capture)
        for result in trace["results"]:
            print(
                f"{result['scenario_id']}: {result['state']} · {result['reason_code']} · "
                f"{result['reason']}"
            )
        print(f"TRACE VERIFICATION: {'PASS' if trace['verification']['ok'] else 'FAIL'}")
        return

    config = Config.from_env()
    store = Store(config.db_path)

    if args.command == "verify":
        audit = store.audit.verify()
        invariants = store.verify_invariants()
        ok = audit["ok"] and invariants["ok"]
        print(json.dumps({"ok": ok, "audit": audit, "invariants": invariants}, indent=2))
        if ok:
            print("TRACE VERIFIED OK")
        else:
            raise SystemExit(1)

    if args.command == "attacks":
        from .attacks import run_attacks

        results = run_attacks()
        for result in results:
            print(f"{result['status']} · {result['name']} · {result['code']} · {result['detail']}")
        passed = sum(1 for result in results if result["status"] == "PASS")
        print(f"ATTACKS {passed}/{len(results)} PASS")
        if passed != len(results):
            raise SystemExit(1)


if __name__ == "__main__":
    main()
