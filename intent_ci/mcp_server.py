"""Intent CI as an MCP server (stdio, JSON-RPC 2.0, pure stdlib).

Lets Claude Code / Codex / Cursor call Intent CI mid-task:

  scan_factory(repo_path)                        -> static scan of agent/MCP/CI surface
  run_spec_tests(repo_path, test_files, timeout_s) -> sandboxed pytest/Hypothesis run
  get_model_profile(repo_path, model)            -> compiled .intent-ci/profiles/<model>.json

Register it, e.g. in .mcp.json:
  {"mcpServers": {"intent-ci": {"command": "./intent-ci", "args": ["mcp"]}}}
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any, Callable, TextIO

PROTOCOL_VERSION = "2024-11-05"
SERVER_INFO = {"name": "intent-ci", "version": "0.1.0"}

_MODEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")

TOOLS: list[dict[str, Any]] = [
    {
        "name": "scan_factory",
        "description": (
            "Zero-config static scan of a repo's agent factory surface (AGENTS.md, CLAUDE.md, "
            ".mcp.json, rules files, GitHub workflows). Returns findings with severity, file, line and rule."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {"repo_path": {"type": "string", "description": "Path to the repository root"}},
            "required": ["repo_path"],
        },
    },
    {
        "name": "run_spec_tests",
        "description": (
            "Run pytest/Hypothesis spec test files against a sandboxed copy of the repo. "
            "Returns pass/fail counts, failing tests and Hypothesis counterexamples."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo_path": {"type": "string", "description": "Path to the repository root"},
                "test_files": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Test file paths (relative paths resolve against repo_path)",
                },
                "timeout_s": {"type": "integer", "default": 30, "minimum": 1, "maximum": 600},
            },
            "required": ["repo_path", "test_files"],
        },
    },
    {
        "name": "get_model_profile",
        "description": (
            "Read the compiled guardrail profile for a model from <repo>/.intent-ci/profiles/<model>.json. "
            "If missing, lists available profiles and how to generate one."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "repo_path": {"type": "string", "description": "Path to the repository root"},
                "model": {"type": "string", "description": "Model name, e.g. opus, sonnet, astra, neon"},
            },
            "required": ["repo_path", "model"],
        },
    },
]


class ToolError(Exception):
    """Raised for invalid tool arguments; reported as an isError tool result."""


def _repo(args: dict[str, Any]) -> Path:
    raw = args.get("repo_path")
    if not isinstance(raw, str) or not raw:
        raise ToolError("repo_path (string) is required")
    root = Path(raw).expanduser().resolve()
    if not root.is_dir():
        raise ToolError(f"repo_path is not a directory: {root}")
    return root


def tool_scan_factory(args: dict[str, Any]) -> dict[str, Any]:
    from .scanner import scan_repo

    return scan_repo(_repo(args))


def tool_run_spec_tests(args: dict[str, Any]) -> dict[str, Any]:
    from .sandbox import run_tests

    root = _repo(args)
    files = args.get("test_files")
    if not isinstance(files, list) or not files or not all(isinstance(f, str) for f in files):
        raise ToolError("test_files must be a non-empty list of strings")
    resolved: list[str] = []
    for f in files:
        p = Path(f).expanduser()
        if not p.is_absolute():
            p = root / p
        if not p.is_file():
            raise ToolError(f"test file not found: {p}")
        resolved.append(str(p.resolve()))
    timeout = args.get("timeout_s", 30)
    if isinstance(timeout, bool) or not isinstance(timeout, int) or not 1 <= timeout <= 600:
        raise ToolError("timeout_s must be an integer between 1 and 600")
    return run_tests(root, resolved, timeout_s=timeout)


def tool_get_model_profile(args: dict[str, Any]) -> dict[str, Any]:
    root = _repo(args)
    model = args.get("model")
    if not isinstance(model, str) or not _MODEL_RE.match(model):
        raise ToolError("model must be a simple name like 'opus' (letters, digits, . _ -)")
    profile_dir = root / ".intent-ci" / "profiles"
    path = profile_dir / f"{model}.json"
    available = sorted(p.stem for p in profile_dir.glob("*.json")) if profile_dir.is_dir() else []
    if path.is_file():
        try:
            profile = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ToolError(f"profile is not valid JSON: {path}: {exc}") from exc
        return {"found": True, "model": model, "path": str(path), "profile": profile, "available": available}
    return {
        "found": False,
        "model": model,
        "path": str(path),
        "available": available,
        "suggestion": f"intent-ci probe {root} --models {model}",
    }


HANDLERS: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {
    "scan_factory": tool_scan_factory,
    "run_spec_tests": tool_run_spec_tests,
    "get_model_profile": tool_get_model_profile,
}


def _text_result(payload: Any, is_error: bool = False) -> dict[str, Any]:
    text = payload if isinstance(payload, str) else json.dumps(payload, indent=2, default=str)
    return {"content": [{"type": "text", "text": text}], "isError": is_error}


def handle_message(msg: Any) -> dict[str, Any] | None:
    """Handle one JSON-RPC message. Returns a response, or None for notifications."""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0" or not isinstance(msg.get("method"), str):
        mid = msg.get("id") if isinstance(msg, dict) else None
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32600, "message": "Invalid Request"}}

    method = msg["method"]
    is_notification = "id" not in msg
    mid = msg.get("id")
    params = msg.get("params") or {}

    def ok(result: dict[str, Any]) -> dict[str, Any] | None:
        return None if is_notification else {"jsonrpc": "2.0", "id": mid, "result": result}

    def err(code: int, message: str) -> dict[str, Any] | None:
        return None if is_notification else {"jsonrpc": "2.0", "id": mid, "error": {"code": code, "message": message}}

    if method == "initialize":
        return ok(
            {
                "protocolVersion": PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": SERVER_INFO,
            }
        )
    if method.startswith("notifications/"):
        return None
    if method == "ping":
        return ok({})
    if method == "tools/list":
        return ok({"tools": TOOLS})
    if method == "tools/call":
        if not isinstance(params, dict):
            return err(-32602, "params must be an object")
        name = params.get("name")
        handler = HANDLERS.get(name) if isinstance(name, str) else None
        if handler is None:
            return err(-32602, f"Unknown tool: {name}")
        arguments = params.get("arguments") or {}
        if not isinstance(arguments, dict):
            return err(-32602, "arguments must be an object")
        try:
            return ok(_text_result(handler(arguments)))
        except ToolError as exc:
            return ok(_text_result(f"Error: {exc}", is_error=True))
        except Exception as exc:  # surface tool crashes to the agent instead of killing the server
            return ok(_text_result(f"Error: {type(exc).__name__}: {exc}", is_error=True))
    return err(-32601, f"Method not found: {method}")


def serve(stdin: TextIO | None = None, stdout: TextIO | None = None) -> int:
    """Run the newline-delimited JSON-RPC stdio loop until EOF."""
    inp = stdin or sys.stdin
    out = stdout or sys.stdout
    for line in inp:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            resp: dict[str, Any] | None = {
                "jsonrpc": "2.0",
                "id": None,
                "error": {"code": -32700, "message": "Parse error"},
            }
        else:
            if isinstance(msg, list):
                resps = [r for r in (handle_message(m) for m in msg) if r is not None]
                if resps:
                    out.write(json.dumps(resps) + "\n")
                    out.flush()
                continue
            resp = handle_message(msg)
        if resp is not None:
            out.write(json.dumps(resp) + "\n")
            out.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(serve())
