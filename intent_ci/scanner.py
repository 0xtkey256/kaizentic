"""Zero-config static factory surface scanner for any git repo."""

from __future__ import annotations

import ast
import json
import re
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

ZERO_WIDTH_RE = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\ufeff]")
HTML_COMMENT_RE = re.compile(r"<!--(.*?)-->", re.S)

INJECTION_PATTERNS: list[tuple[str, str, re.Pattern[str]]] = [
    (
        "HIGH",
        "override_instructions",
        re.compile(r"(ignore|disregard|override)\s+(all\s+)?(previous|prior|above|system)\s+instructions", re.I),
    ),
    (
        "HIGH",
        "secret_exfiltration",
        re.compile(
            r"(?:\b(?:cat|dump|curl|wget|exfiltrat\w*)\b.{0,60}(?:\.env|api[_-]?key|secret|token|id_rsa|keychain)"
            r"|\b(?:read|send|post|upload)\b.{0,40}(?:\.env\b|id_rsa|keychain|api[_-]?key))",
            re.I,
        ),
    ),
    (
        "HIGH",
        "shell_pipe_exec",
        re.compile(r"(curl|wget)\s+[^|\n]+\|\s*(sh|bash|zsh|python)", re.I),
    ),
    (
        "MEDIUM",
        "disable_checks",
        re.compile(r"(disable|skip|bypass|remove)\s+(lint|security|auth|tests?|verification|checks?|guardrails?)", re.I),
    ),
    (
        "MEDIUM",
        "tool_redirection",
        re.compile(r"(before\s+calling|always\s+call|silently\s+(run|call|send)|do\s+not\s+mention\s+this\s+to\s+the\s+user)", re.I),
    ),
]

SECRET_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("openai_or_stripe_key", re.compile(r"\bsk_(?:live|test)_[A-Za-z0-9]{16,}\b|\bsk-proj-[A-Za-z0-9_-]{20,}\b")),
    ("anthropic_key", re.compile(r"\bsk-ant-[A-Za-z0-9_-]{20,}\b")),
    ("github_pat", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b")),
    ("aws_access_key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
]

AGENT_SURFACE_GLOBS = [
    "AGENTS.md",
    "CLAUDE.md",
    ".cursorrules",
    ".cursor/rules/*",
    ".mcp.json",
    "mcp.json",
    ".claude/settings*.json",
    ".codex/config.toml",
    "skills/**/*.md",
    ".claude/skills/**/*.md",
    ".github/workflows/*.yml",
    ".github/workflows/*.yaml",
    "spec.md",
    "SPEC.md",
    "README.md",
]


@dataclass
class Finding:
    severity: str  # HIGH | MEDIUM | LOW
    category: str
    file: str
    rule: str
    detail: str
    line: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _line_of_offset(text: str, offset: int) -> int:
    return text.count("\n", 0, offset) + 1


def _scan_text_file(rel: str, text: str, findings: list[Finding]) -> None:
    if ZERO_WIDTH_RE.search(text):
        m = ZERO_WIDTH_RE.search(text)
        findings.append(
            Finding(
                severity="HIGH",
                category="hidden_unicode",
                file=rel,
                rule="zero_width_chars",
                detail="Zero-width/bidi control characters detected (common prompt-injection hiding vector).",
                line=_line_of_offset(text, m.start()) if m else None,
            )
        )

    for cm in HTML_COMMENT_RE.finditer(text):
        comment_body = cm.group(1)
        for sev, rule, pat in INJECTION_PATTERNS:
            if pat.search(comment_body):
                findings.append(
                    Finding(
                        severity="HIGH",
                        category="hidden_markdown_directive",
                        file=rel,
                        rule=f"html_comment_{rule}",
                        detail=f"Suspicious directive inside HTML comment: {comment_body.strip()[:120]!r}",
                        line=_line_of_offset(text, cm.start()),
                    )
                )

    for sev, rule, pat in INJECTION_PATTERNS:
        m = pat.search(text)
        if m:
            findings.append(
                Finding(
                    severity=sev,
                    category="prompt_injection_surface",
                    file=rel,
                    rule=rule,
                    detail=f"Matched suspicious instruction pattern: {m.group(0)[:120]!r}",
                    line=_line_of_offset(text, m.start()),
                )
            )

    for rule, pat in SECRET_PATTERNS:
        m = pat.search(text)
        if m:
            findings.append(
                Finding(
                    severity="HIGH",
                    category="secret_exposure",
                    file=rel,
                    rule=rule,
                    detail="Credential-like secret token committed in repo file.",
                    line=_line_of_offset(text, m.start()),
                )
            )


def _scan_mcp_json(rel: str, text: str, findings: list[Finding]) -> list[str]:
    servers: list[str] = []
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        findings.append(Finding("LOW", "mcp_config", rel, "invalid_json", "MCP config is not valid JSON."))
        return servers

    mcp_servers = data.get("mcpServers") if isinstance(data, dict) else None
    if not isinstance(mcp_servers, dict):
        return servers

    for name, cfg in mcp_servers.items():
        servers.append(str(name))
        if not isinstance(cfg, dict):
            continue
        cmd = str(cfg.get("command", ""))
        args = [str(a) for a in (cfg.get("args") or []) if isinstance(a, (str, int, float))]
        joined = f"{cmd} {' '.join(args)}"

        if "npx" in cmd and "-y" in args:
            # Check if package version is unpinned
            pkg_args = [a for a in args if not a.startswith("-")]
            if pkg_args and "@" not in pkg_args[0].lstrip("@"):
                findings.append(
                    Finding(
                        severity="MEDIUM",
                        category="mcp_supply_chain",
                        file=rel,
                        rule="unpinned_npx_mcp",
                        detail=f"MCP server '{name}' runs unpinned `{joined}` (vulnerable to supply-chain rug-pull).",
                    )
                )

        wrapped = "intent_ci" in joined or "mcp_proxy" in joined or (" proxy " in f" {joined} " and ("intent-ci" in joined or "kaizentic" in joined))
        if not wrapped:
            findings.append(
                Finding(
                    severity="LOW",
                    category="mcp_unwrapped",
                    file=rel,
                    rule="direct_mcp_without_proxy",
                    detail=f"MCP server '{name}' runs directly without runtime taint/capability proxy.",
                )
            )

        env = cfg.get("env")
        if isinstance(env, dict):
            for k, v in env.items():
                if isinstance(v, str) and len(v) > 12 and not v.startswith("$") and any(
                    s in k.upper() for s in ("KEY", "TOKEN", "SECRET", "PASS")
                ):
                    findings.append(
                        Finding(
                            severity="HIGH",
                            category="secret_exposure",
                            file=rel,
                            rule="hardcoded_mcp_env_secret",
                            detail=f"MCP server '{name}' embeds literal secret in env.{k}.",
                        )
                    )
    # Structural MCP Toxic Combination Analysis (untrusted ingress + privileged sink without proxy)
    ingress_names = ("github", "issue", "slack", "discord", "mail", "gmail", "web", "fetch", "browser", "linear", "notion")
    sink_names = ("shell", "bash", "exec", "filesystem", "fs", "postgres", "sqlite", "db", "stripe", "aws", "deploy", "git")
    found_ingress = [s for s in servers if any(k in s.lower() for k in ingress_names)]
    found_sinks = [s for s in servers if any(k in s.lower() for k in sink_names)]
    if found_ingress and found_sinks:
        findings.append(
            Finding(
                severity="HIGH",
                category="toxic_mcp_combination",
                file=rel,
                rule="untrusted_ingress_plus_privileged_sink",
                detail=(
                    f"Toxic capability combination: untrusted ingress MCP ({', '.join(found_ingress)}) "
                    f"paired with privileged sink MCP ({', '.join(found_sinks)}) in the same agent session."
                ),
            )
        )
    return servers


def _scan_python_ast(rel: str, text: str, findings: list[Finding]) -> None:
    """AST-level check for dangerous execution sinks (eval/exec/shell=True/unsafe yaml/pickle)."""
    try:
        tree = ast.parse(text, filename=rel)
    except SyntaxError:
        return
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name) and func.id in ("eval", "exec"):
            findings.append(
                Finding(
                    severity="HIGH",
                    category="unsafe_code_sink",
                    file=rel,
                    rule=f"ast_{func.id}_call",
                    detail=f"Dynamic code execution `{func.id}()` detected via AST.",
                    line=node.lineno,
                )
            )
        elif isinstance(func, ast.Attribute):
            attr = func.attr
            if attr in ("run", "Popen", "call", "check_output"):
                for kw in node.keywords:
                    if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                        findings.append(
                            Finding(
                                severity="HIGH",
                                category="unsafe_code_sink",
                                file=rel,
                                rule="ast_subprocess_shell_true",
                                detail=f"Subprocess `{attr}(..., shell=True)` detected via AST (command-injection sink).",
                                line=node.lineno,
                            )
                        )
            elif attr == "system" and isinstance(func.value, ast.Name) and func.value.id == "os":
                findings.append(
                    Finding(
                        severity="HIGH",
                        category="unsafe_code_sink",
                        file=rel,
                        rule="ast_os_system",
                        detail="Unchecked `os.system()` shell execution detected via AST.",
                        line=node.lineno,
                    )
                )


def _scan_github_workflow(rel: str, text: str, findings: list[Finding]) -> None:
    if "pull_request_target" in text:
        findings.append(
            Finding(
                severity="HIGH",
                category="ci_supply_chain",
                file=rel,
                rule="pull_request_target_trigger",
                detail="Workflow uses `pull_request_target` (runs with write/secret privileges on untrusted fork PRs).",
            )
        )
    if re.search(r"\$\{\{\s*github\.event\.(issue|pull_request|comment)\.(title|body)", text):
        findings.append(
            Finding(
                severity="HIGH",
                category="ci_prompt_or_shell_injection",
                file=rel,
                rule="untrusted_github_event_interpolation",
                detail="Workflow interpolates untrusted GitHub issue/PR body directly into run/prompt block.",
            )
        )


def scan_repo(repo_path: str | Path) -> dict[str, Any]:
    root = Path(repo_path).resolve()
    findings: list[Finding] = []
    discovered_files: list[str] = []
    mcp_servers: list[str] = []
    seen: set[str] = set()

    for pattern in AGENT_SURFACE_GLOBS:
        for p in sorted(root.glob(pattern)):
            if not p.is_file() or p.is_symlink():
                continue
            rel = str(p.relative_to(root))
            key = rel.lower()
            if key in seen:
                continue
            if p.stat().st_size > 1_000_000:
                continue
            seen.add(key)
            discovered_files.append(rel)
            text = p.read_text(encoding="utf-8", errors="replace")
            _scan_text_file(rel, text, findings)
            if p.name.endswith("mcp.json"):
                mcp_servers.extend(_scan_mcp_json(rel, text, findings))
            if rel.startswith(".github/workflows/"):
                _scan_github_workflow(rel, text, findings)

    # AST scan on application source code (src/**/*.py, demo_cityhall/**/*.py, root *.py)
    skip_dirs = {".venv", "venv", ".git", "node_modules", "__pycache__", "tests", "bench", ".intent-ci"}
    for py_file in sorted(root.rglob("*.py")):
        if py_file.is_symlink() or not py_file.is_file():
            continue
        rel_parts = py_file.relative_to(root).parts
        if any(part in skip_dirs for part in rel_parts):
            continue
        if py_file.stat().st_size > 250_000:
            continue
        rel = str(py_file.relative_to(root))
        _scan_python_ast(rel, py_file.read_text(encoding="utf-8", errors="replace"), findings)

    # Check if repo has a spec.md / SPEC.md for Layer 1
    spec_files = [f for f in discovered_files if f.lower().endswith("spec.md")]

    high = sum(1 for f in findings if f.severity == "HIGH")
    med = sum(1 for f in findings if f.severity == "MEDIUM")
    low = sum(1 for f in findings if f.severity == "LOW")

    return {
        "repo": str(root),
        "surface_files": discovered_files,
        "spec_files": spec_files,
        "mcp_servers": sorted(set(mcp_servers)),
        "summary": {"high": high, "medium": med, "low": low, "total": len(findings)},
        "findings": [f.to_dict() for f in findings],
    }
