"""CLI: `python -m qa_agent run --target URL [--openapi URL|PATH] [--level L1]."""

import argparse
import json

from qa_agent.l1 import Target, run_l1


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="qa-agent")
    sub = parser.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run")
    run.add_argument("--target", required=True)
    run.add_argument("--openapi", default=None)
    run.add_argument("--level", default="L1", choices=["L1"])
    run.add_argument("--latency-ms", type=float, default=2000.0)
    args = parser.parse_args(argv)

    target = Target(args.target, args.openapi, latency_budget_ms=args.latency_ms)
    report = run_l1(target)
    print(json.dumps(report.as_dict(), indent=2, ensure_ascii=False))
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
