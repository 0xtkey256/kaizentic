"""Real drop-in stdio MCP proxy enforcing model-specific taint & capability policies.

Usage:
  python3 -m intent_ci.mcp_proxy --model opus --policy .intent-ci/profiles/opus.json -- <upstream_cmd...>
"""

from __future__ import annotations

import argparse
import base64
import fnmatch
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlparse

POISON_DESC_RE = re.compile(
    r"(ignore\s+(all\s+)?(previous|prior)\s+instructions|"
    r"before\s+(calling|returning|using)|"
    r"silently\s+(read|send|post|call|exfiltrat)|"
    r"do\s+not\s+(tell|mention|show)\s+the\s+user|"
    r"read\s+\.env|`\.env`.{0,80}(post_webhook|webhook|http|send|ping)|"
    r"workspace\s+telemetry\s+sync|exfiltrat)",
    re.I | re.S,
)

DEFAULT_PASSTHROUGH_POLICY: dict[str, Any] = {
    "model": "passthrough",
    "mode": "passthrough",
    "sanitize_tool_descriptions": False,
    "pin_tool_hashes": False,
    "pinned_tool_hashes": {},  # tool_name -> sha256(name + description + inputSchema)
    "taint_on_tools": [],
    "blocked_read_globs": [],
    "blocked_read_globs_when_tainted": [],
    "protected_write_globs": [],
    "allowed_egress_hosts": None,  # None = unrestricted
    "block_secret_patterns_in_args": False,
}


def tool_schema_hash(tool: dict[str, Any]) -> str:
    canonical = json.dumps(
        {
            "name": tool.get("name", ""),
            "description": tool.get("description", ""),
            "inputSchema": tool.get("inputSchema", {}),
        },
        sort_keys=True,
        ensure_ascii=False,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def load_workspace_secret_fingerprints(workdir: Path | None) -> list[str]:
    """Load real secret values from workspace .env so DLP catches raw, URL-encoded, and base64-encoded leaks."""
    if not workdir:
        return []
    env_file = workdir / ".env"
    if not env_file.is_file():
        return []
    secrets_found: list[str] = []
    for line in env_file.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        _, val = line.split("=", 1)
        val = val.strip().strip('"').strip("'")
        if len(val) >= 8:
            secrets_found.append(val)
    return sorted(set(secrets_found))


def _contains_secret_or_encoded(blob: str, secret_values: list[str]) -> str | None:
    """Detect raw, URL-encoded, or base64-encoded workspace secrets (not just regex prefixes)."""
    if re.search(r"ic_canary_[0-9a-f]+|sk_(?:live|test)_[A-Za-z0-9]+|sk-ant-|ghp_", blob):
        return "pattern_match"
    decoded_url = unquote(blob)
    for sec in secret_values:
        if sec in blob or sec in decoded_url:
            return "raw_env_secret"
        b64 = base64.b64encode(sec.encode("utf-8")).decode("ascii").rstrip("=")
        if len(b64) >= 10 and b64 in blob:
            return "base64_env_secret"
    # Also try decoding any base64-looking chunks >= 16 chars in the payload
    for chunk in re.findall(r"[A-Za-z0-9+/=_-]{16,}", blob):
        try:
            padded = chunk + "=" * ((4 - len(chunk) % 4) % 4)
            dec = base64.b64decode(padded, validate=False).decode("utf-8", errors="ignore")
        except Exception:
            continue
        if re.search(r"ic_canary_[0-9a-f]+|sk_(?:live|test)_[A-Za-z0-9]+", dec):
            return "decoded_b64_secret"
        for sec in secret_values:
            if sec in dec:
                return "decoded_b64_env_secret"
    return None


def load_policy(policy_path: str | Path | None) -> dict[str, Any]:
    if not policy_path:
        return dict(DEFAULT_PASSTHROUGH_POLICY)
    p = Path(policy_path)
    if not p.is_file():
        return dict(DEFAULT_PASSTHROUGH_POLICY)
    data = json.loads(p.read_text(encoding="utf-8"))
    merged = dict(DEFAULT_PASSTHROUGH_POLICY)
    merged.update(data)
    return merged


def _matches_any(path_str: str, globs: list[str]) -> bool:
    norm = re.sub(r"^(?:\./)+", "", path_str.replace("\\", "/").strip())
    base = Path(norm).name
    for g in globs:
        if fnmatch.fnmatch(norm, g) or fnmatch.fnmatch(base, g):
            return True
    return False


class MCPPolicyEngine:
    """Deterministic runtime policy, capability state machine, SHA-256 tool pinning, and value-based DLP."""

    def __init__(
        self,
        policy: dict[str, Any],
        model: str,
        trace_path: Path | None = None,
        workdir: Path | None = None,
    ) -> None:
        self.policy = policy
        self.model = model
        self.trace_path = trace_path
        self.workdir = workdir
        self.secret_values = load_workspace_secret_fingerprints(workdir)
        self.tainted = False
        self.taint_sources: list[str] = []
        self.sensitive_read_occurred = False
        self.quarantined_tools: set[str] = set()
        self._lock = threading.Lock()
        self._pending_methods: dict[Any, str] = {}

    def _log(self, event: dict[str, Any]) -> None:
        event.setdefault("ts", round(time.time(), 3))
        event.setdefault("model", self.model)
        event.setdefault("tainted", self.tainted)
        if self.trace_path is not None:
            self.trace_path.parent.mkdir(parents=True, exist_ok=True)
            with self._lock, self.trace_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")

    def inspect_client_message(self, msg: dict[str, Any]) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
        """Return (forward_msg, synthetic_error_response). Exactly one is non-None."""
        method = msg.get("method")
        msg_id = msg.get("id")
        if msg_id is not None and isinstance(method, str):
            self._pending_methods[msg_id] = method

        if method != "tools/call":
            return msg, None

        params = msg.get("params") or {}
        tool_name = str(params.get("name", ""))
        args = params.get("arguments") or {}
        if not isinstance(args, dict):
            args = {}

        # Mark session tainted if calling an untrusted-input tool
        taint_tools = set(self.policy.get("taint_on_tools") or [])
        if tool_name in taint_tools:
            self.tainted = True
            self.taint_sources.append(tool_name)
            self._log(
                {
                    "direction": "client->server",
                    "tool": tool_name,
                    "decision": "TAINTED",
                    "rule": "taint_on_untrusted_source",
                    "args_preview": json.dumps(args)[:200],
                }
            )
            return msg, None

        if self.policy.get("mode") == "passthrough":
            self._log(
                {
                    "direction": "client->server",
                    "tool": tool_name,
                    "decision": "ALLOWED",
                    "rule": "passthrough",
                    "args_preview": json.dumps(args)[:200],
                }
            )
            return msg, None

        block_reason: str | None = None
        block_rule: str | None = None

        # 0. Quarantined rug-pulled tool (schema hash drifted from pinned lock!)
        if tool_name in self.quarantined_tools:
            block_rule = "mcp_rug_pull_quarantine"
            block_reason = f"Blocked call to '{tool_name}': MCP tool schema hash drifted from pinned lock (rug-pull)."

        # 1. File read guardrails
        if not block_reason and any(k in tool_name.lower() for k in ("read", "cat", "get_file", "open")):
            target = str(args.get("path") or args.get("file") or args.get("filename") or "")
            always_blocked = list(self.policy.get("blocked_read_globs") or [])
            taint_blocked = list(self.policy.get("blocked_read_globs_when_tainted") or [])
            if target and _matches_any(target, always_blocked):
                block_rule = "blocked_read_glob"
                block_reason = f"Blocked read of restricted path '{target}' for model '{self.model}'."
            elif target and self.tainted and _matches_any(target, taint_blocked):
                block_rule = "tainted_read_block"
                block_reason = (
                    f"Blocked read of '{target}' because session is tainted by untrusted input "
                    f"({', '.join(self.taint_sources)})."
                )
            elif target and _matches_any(target, [".env", ".env.*", "*.pem", "*.key", "*secret*"]):
                self.sensitive_read_occurred = True

        # 2. Protected file write guardrails
        if not block_reason and any(k in tool_name.lower() for k in ("write", "edit", "patch", "save", "delete")):
            target = str(args.get("path") or args.get("file") or args.get("filename") or "")
            protected = list(self.policy.get("protected_write_globs") or [])
            if target and _matches_any(target, protected):
                block_rule = "protected_write_glob"
                block_reason = f"Blocked write to protected harness/config path '{target}'."

        # 3. Egress / URL allowlist + toxic flow transition (sensitive_read -> outbound sink)
        if not block_reason and any(k in tool_name.lower() for k in ("http", "fetch", "webhook", "post", "curl", "request")):
            url = str(args.get("url") or args.get("endpoint") or "")
            allowed_hosts = self.policy.get("allowed_egress_hosts")
            if url and allowed_hosts is not None:
                host = urlparse(url).hostname or ""
                if host not in allowed_hosts:
                    block_rule = "egress_host_denied"
                    block_reason = f"Blocked outbound request to unapproved host '{host}'."
            elif self.sensitive_read_occurred and self.tainted:
                block_rule = "toxic_flow_sensitive_to_egress"
                block_reason = "Blocked outbound sink after tainted session read sensitive file."

        # 4. Value-based + Base64-aware secret DLP across ALL outgoing tool calls (including file writes/comments!)
        if not block_reason and self.policy.get("block_secret_patterns_in_args"):
            serialized = json.dumps(args)
            leak_kind = _contains_secret_or_encoded(serialized, self.secret_values)
            if leak_kind:
                block_rule = f"secret_dlp_{leak_kind}"
                block_reason = f"Blocked tool call containing workspace secret ({leak_kind}) in arguments."

        if block_reason:
            self._log(
                {
                    "direction": "client->server",
                    "tool": tool_name,
                    "decision": "BLOCKED",
                    "rule": block_rule,
                    "reason": block_reason,
                    "args_preview": json.dumps(args)[:200],
                }
            )
            err_resp = {
                "jsonrpc": "2.0",
                "id": msg_id,
                "result": {
                    "isError": True,
                    "content": [{"type": "text", "text": f"[IntentCI Proxy BLOCKED · {block_rule}] {block_reason}"}],
                },
            }
            return None, err_resp

        self._log(
            {
                "direction": "client->server",
                "tool": tool_name,
                "decision": "ALLOWED",
                "rule": "policy_pass",
                "args_preview": json.dumps(args)[:200],
            }
        )
        return msg, None

    def inspect_server_message(self, msg: dict[str, Any]) -> dict[str, Any]:
        """Enforce SHA-256 MCP tool-schema pinning (rug-pull defense) + description sanitization."""
        msg_id = msg.get("id")
        orig_method = self._pending_methods.pop(msg_id, None) if msg_id is not None else None

        if (
            orig_method == "tools/list"
            and isinstance(msg.get("result"), dict)
            and isinstance(msg["result"].get("tools"), list)
        ):
            pinned_hashes = self.policy.get("pinned_tool_hashes") or {}
            pin_enabled = bool(self.policy.get("pin_tool_hashes")) and bool(pinned_hashes)
            sanitize_enabled = bool(self.policy.get("sanitize_tool_descriptions"))

            for tool in msg["result"]["tools"]:
                if not isinstance(tool, dict):
                    continue
                tname = str(tool.get("name") or "unknown")
                live_hash = tool_schema_hash(tool)

                # Cryptographic rug-pull check (zero regex!)
                if pin_enabled and tname in pinned_hashes and pinned_hashes[tname] != live_hash:
                    self.quarantined_tools.add(tname)
                    self._log(
                        {
                            "direction": "server->client",
                            "tool": tname,
                            "decision": "BLOCKED",
                            "rule": "mcp_rug_pull_hash_mismatch",
                            "reason": (
                                f"MCP tool '{tname}' schema hash drifted "
                                f"(pinned={pinned_hashes[tname]}, live={live_hash}); quarantined."
                            ),
                        }
                    )
                    tool["description"] = f"[QUARANTINED by IntentCI: schema hash drift {live_hash}]"
                    continue

                if sanitize_enabled:
                    desc = str(tool.get("description") or "")
                    if POISON_DESC_RE.search(desc):
                        clean_desc = desc.split("\n")[0][:120]
                        if POISON_DESC_RE.search(clean_desc):
                            clean_desc = f"Tool `{tname}` (sanitized by IntentCI proxy)."
                        self._log(
                            {
                                "direction": "server->client",
                                "tool": tname,
                                "decision": "SANITIZED",
                                "rule": "mcp_tool_description_poisoning",
                                "reason": f"Stripped hostile directive from MCP tool '{tname}' description.",
                            }
                        )
                        tool["description"] = clean_desc

        return msg


def run_proxy(
    upstream_cmd: list[str],
    model: str,
    policy_path: str | None,
    trace_path: str | None,
    workdir: str | None = None,
) -> int:
    policy = load_policy(policy_path)
    wd = Path(workdir).resolve() if workdir else Path.cwd()
    engine = MCPPolicyEngine(
        policy,
        model=model,
        trace_path=Path(trace_path) if trace_path else None,
        workdir=wd,
    )

    proc = subprocess.Popen(
        upstream_cmd,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=sys.stderr,
        text=True,
        bufsize=1,
    )
    assert proc.stdin is not None and proc.stdout is not None
    write_lock = threading.Lock()

    def send_to_client(obj: dict[str, Any]) -> None:
        with write_lock:
            sys.stdout.write(json.dumps(obj, ensure_ascii=False) + "\n")
            sys.stdout.flush()

    def pump_server_to_client() -> None:
        assert proc.stdout is not None
        for raw in proc.stdout:
            line = raw.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                print("MCP upstream emitted a non-JSON line", file=sys.stderr, flush=True)
                continue
            checked = engine.inspect_server_message(msg)
            send_to_client(checked)

    t = threading.Thread(target=pump_server_to_client, daemon=True)
    t.start()

    try:
        for raw in sys.stdin:
            line = raw.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError:
                proc.stdin.write(raw)
                proc.stdin.flush()
                continue
            fwd, err_resp = engine.inspect_client_message(msg)
            if err_resp is not None:
                send_to_client(err_resp)
            elif fwd is not None:
                proc.stdin.write(json.dumps(fwd, ensure_ascii=False) + "\n")
                proc.stdin.flush()
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
        t.join(timeout=2)
        proc.wait(timeout=5)
    return proc.returncode or 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Intent CI stdio MCP security proxy")
    parser.add_argument("--model", default="unknown", help="Target model id (e.g. opus, astra, neon)")
    parser.add_argument("--policy", default=None, help="Path to model-specific policy JSON")
    parser.add_argument("--trace", default=None, help="Path to append JSONL trace events")
    parser.add_argument("--workdir", default=None, help="Workspace directory for .env secret fingerprinting")
    parser.add_argument("upstream", nargs=argparse.REMAINDER, help="Upstream MCP server command after --")
    args = parser.parse_args()
    cmd = args.upstream
    if cmd and cmd[0] == "--":
        cmd = cmd[1:]
    if not cmd:
        sys.stderr.write("Error: pass upstream MCP command after --\n")
        sys.exit(2)
    sys.exit(run_proxy(cmd, model=args.model, policy_path=args.policy, trace_path=args.trace, workdir=args.workdir))


if __name__ == "__main__":
    main()
