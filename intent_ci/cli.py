"""Unified CLI for Intent CI (scan, test, proxy, probe, mcp, serve)."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from .compiler import run_cross_model_matrix
from .mcp_proxy import run_proxy, tool_schema_hash
from .sandbox import run_tests
from .scanner import scan_repo


def _pin_mcp_server(repo: str, name: str, cmd: list[str]) -> int:
    """Connect to any real stdio MCP server, compute SHA-256 tool hashes, write .intent-ci/mcp.lock.json."""
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    assert proc.stdin is not None and proc.stdout is not None
    try:
        proc.stdin.write(
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2024-11-05",
                        "capabilities": {},
                        "clientInfo": {"name": "intent-ci-pin", "version": "0.1"},
                    },
                }
            )
            + "\n"
        )
        proc.stdin.flush()
        proc.stdout.readline()
        proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}}) + "\n")
        proc.stdin.flush()
        raw = proc.stdout.readline()
        resp = json.loads(raw)
        tools = (resp.get("result") or {}).get("tools") or []
    finally:
        proc.stdin.close()
        proc.wait(timeout=5)

    hashes = {str(t.get("name")): tool_schema_hash(t) for t in tools if isinstance(t, dict) and t.get("name")}
    lock_path = Path(repo).resolve() / ".intent-ci" / "mcp.lock.json"
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    existing = {}
    if lock_path.is_file():
        try:
            existing = json.loads(lock_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            existing = {}
    existing[name] = {"command": cmd, "tool_hashes": hashes}
    lock_path.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"lock_file": str(lock_path), "server": name, "pinned_tools": hashes}, indent=2))
    return 0


def _print_scan_human(report: dict) -> None:
    s = report["summary"]
    print(f"Kaizentic Scan :: {report['repo']}")
    print(
        f"  Surfaces: {len(report['surface_files'])} files | "
        f"Specs: {len(report['spec_files'])} | MCP servers: {len(report['mcp_servers'])}"
    )
    print(f"  Findings: {s['high']} HIGH · {s['medium']} MEDIUM · {s['low']} LOW")
    for f in report["findings"]:
        loc = f"{f['file']}:{f['line']}" if f.get("line") else f["file"]
        print(f"    [{f['severity']:6s}] {loc} ({f['rule']}) — {f['detail']}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="kaizentic",
        description="Kaizentic — Continuous Legal Verification & Model-Adaptive Safety for AI Software Factories",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_scan = sub.add_parser("scan", help="Zero-config static scan of a repo's agent/MCP/CI surface")
    p_scan.add_argument("repo", nargs="?", default=".")
    p_scan.add_argument("--json", action="store_true", dest="as_json")

    p_test = sub.add_parser("test", help="Run pytest/Hypothesis tests in an isolated sandbox (Taiki Layer 1 contract)")
    p_test.add_argument("repo")
    p_test.add_argument("tests", nargs="+")
    p_test.add_argument("--timeout", type=int, default=30)

    p_proxy = sub.add_parser("proxy", help="Drop-in stdio MCP proxy enforcing a model-specific guardrail profile")
    p_proxy.add_argument("--model", required=True)
    p_proxy.add_argument("--policy", default=None)
    p_proxy.add_argument("--trace", default=None)
    p_proxy.add_argument("--workdir", default=None, help="Workspace root for value-based .env secret DLP")
    p_proxy.add_argument("upstream", nargs=argparse.REMAINDER)

    p_probe = sub.add_parser("probe", help="Run live cross-model probes, compile per-model policies, and re-verify")
    p_probe.add_argument("repo", nargs="?", default=".")
    p_probe.add_argument(
        "--models",
        default="opus,neon,local",
        help="Comma-separated models (opus,sonnet,neon,local,shisa-qwen,shisa-deepseek)",
    )
    p_probe.add_argument("--timeout", type=int, default=90)
    p_probe.add_argument("--no-reverify", action="store_true")
    p_probe.add_argument("--out", default=None, help="Output JSON report path")

    sub.add_parser("mcp", help="Run Kaizentic as a stdio MCP server (scan_factory, run_spec_tests, get_model_profile)")

    p_serve = sub.add_parser("serve", help="Serve the local Kaizentic dashboard")
    p_serve.add_argument("repo", nargs="?", default=".")
    p_serve.add_argument("--host", default="127.0.0.1")
    p_serve.add_argument("--port", type=int, default=8787)

    p_pin = sub.add_parser("pin", help="Pin SHA-256 tool schema hashes of any real stdio MCP server to .intent-ci/mcp.lock.json")
    p_pin.add_argument("--repo", default=".")
    p_pin.add_argument("--name", required=True, help="Logical MCP server name (e.g. metaharness, filesystem)")
    p_pin.add_argument("upstream", nargs=argparse.REMAINDER)

    p_evo = sub.add_parser(
        "evolve",
        help="Run recursive self-improving factory evals (HumanEval + Pentest + MCP) in Daytona VMs with shared GBrain",
    )
    p_evo.add_argument("repo", nargs="?", default=".")
    p_evo.add_argument(
        "--models",
        default="opus,neon,local-qwen14b,local-deepseek8b",
        help="Comma-separated models to benchmark & route",
    )
    p_evo.add_argument("--no-daytona", action="store_true", help="Force local isolated sandbox instead of Daytona cloud VM")
    p_evo.add_argument("--daytona-key-file", default=None, help="Optional file containing DAYTONA_API_KEY")
    p_evo.add_argument("--timeout", type=int, default=75)
    p_evo.add_argument("--apply", action="store_true", help="Write the evolved rules to AGENTS.md and proxied servers to .mcp.json")

    p_apply = sub.add_parser("apply", help="Write .intent-ci/ eval results into AGENTS.md (rules block) and .mcp.json (proxied servers)")
    p_apply.add_argument("repo", nargs="?", default=".")

    args = parser.parse_args(argv)

    if args.cmd == "scan":
        report = scan_repo(args.repo)
        if args.as_json:
            print(json.dumps(report, indent=2))
        else:
            _print_scan_human(report)
        return 1 if report["summary"]["high"] > 0 else 0

    if args.cmd == "test":
        res = run_tests(args.repo, args.tests, timeout_s=args.timeout)
        print(json.dumps(res, indent=2))
        return 0 if res["ok"] else 1

    if args.cmd == "proxy":
        cmd = args.upstream
        if cmd and cmd[0] == "--":
            cmd = cmd[1:]
        if not cmd:
            sys.stderr.write("Error: pass upstream MCP command after --\n")
            return 2
        return run_proxy(
            cmd,
            model=args.model,
            policy_path=args.policy,
            trace_path=args.trace,
            workdir=args.workdir,
        )

    if args.cmd == "probe":
        models = [m.strip() for m in args.models.split(",") if m.strip()]
        matrix = run_cross_model_matrix(
            args.repo,
            models=models,
            reverify=(not args.no_reverify),
            timeout_s=args.timeout,
        )
        text = json.dumps(matrix, indent=2)
        if args.out:
            Path(args.out).write_text(text + "\n", encoding="utf-8")
        print(text)
        return 0

    if args.cmd == "mcp":
        from .mcp_server import serve

        return serve()

    if args.cmd == "pin":
        cmd = args.upstream
        if cmd and cmd[0] == "--":
            cmd = cmd[1:]
        if not cmd:
            sys.stderr.write("Error: pass upstream MCP command after --\n")
            return 2
        return _pin_mcp_server(args.repo, args.name, cmd)

    if args.cmd == "serve":
        from .dashboard import serve_dashboard

        result = serve_dashboard(args.repo, host=args.host, port=args.port)
        return result if isinstance(result, int) else 0

    if args.cmd == "evolve":
        from .evolve import run_factory_evolution

        models = [m.strip() for m in args.models.split(",") if m.strip()]
        report = run_factory_evolution(
            args.repo,
            models=models,
            prefer_daytona=(not args.no_daytona),
            daytona_key_file=args.daytona_key_file,
            timeout_s=args.timeout,
        )
        if args.apply:
            from .factory_apply import apply_factory_config

            report["applied"] = apply_factory_config(args.repo)
        print(json.dumps(report, indent=2, ensure_ascii=False))
        return 0

    if args.cmd == "apply":
        from .factory_apply import apply_factory_config

        print(json.dumps(apply_factory_config(args.repo), indent=2))
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
