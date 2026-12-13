"""CLI: `python -m qa_agent run --target URL [--openapi URL|PATH] [--level L1]."""

import argparse
import json
import os
import sys

from qa_agent.l1 import Target, load_spec, run_l1
from qa_agent.l2 import run_l2
from qa_agent.l3 import run_l3
from qa_agent.report import Report
from qa_agent.strategy import journeys_from_spec


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="qa-agent")
    sub = parser.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run")
    run.add_argument("--target", required=True)
    run.add_argument("--openapi", default=None)
    run.add_argument("--level", default="L1", choices=["L1", "L2", "L3"])
    run.add_argument("--journey", default=None)
    run.add_argument("--model", default="z-ai/glm-5.3-flash")
    run.add_argument("--latency-ms", type=float, default=2000.0)
    run.add_argument("--user", default=None)
    run.add_argument("--password", default=None)
    args = parser.parse_args(argv)
    user = args.user or os.environ.get("QA_USER")
    password = args.password or os.environ.get("QA_PASSWORD")
    auth = (user, password) if user else None

    if args.level in ("L2", "L3"):
        l1_report = run_l1(
            Target(args.target, args.openapi, auth=auth, latency_budget_ms=args.latency_ms)
        )
        if not l1_report.passed:
            print(json.dumps(l1_report.as_dict(), indent=2, ensure_ascii=False))
            print("gate L1 no pasado: niveles altos no corren", file=sys.stderr)
            return 1
    if args.level == "L2":
        if args.journey:
            with open(args.journey) as fh:
                steps = json.load(fh)
            journeys = [{"resource": "manual", "steps": steps}]
        elif args.openapi:
            journeys = journeys_from_spec(load_spec(args.openapi, auth))
            if not journeys:
                print("sin journeys derivables de OpenAPI", file=sys.stderr)
                return 2
        else:
            print("L2 exige --journey o --openapi para derivar", file=sys.stderr)
            return 2
        reports = [run_l2(args.target, j["steps"], auth=auth) for j in journeys]
        findings = [f for r in reports for f in r.findings]
        report = Report("L2", findings)
    elif args.level == "L3":
        if args.journey:
            with open(args.journey) as fh:
                journey = json.load(fh)
            l2_report = run_l2(args.target, journey, auth=auth)
            if not l2_report.passed:
                print(json.dumps(l2_report.as_dict(), indent=2, ensure_ascii=False))
                print("gate L2 no pasado: L3 no corre", file=sys.stderr)
                return 1
        report = run_l3(args.target, model=args.model, auth=auth)
    else:
        report = run_l1(
            Target(args.target, args.openapi, auth=auth, latency_budget_ms=args.latency_ms)
        )
    print(json.dumps(report.as_dict(), indent=2, ensure_ascii=False))
    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
