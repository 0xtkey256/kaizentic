"""Tiny LLM layer: Anthropic / OpenAI / Ollama, with a record/replay cache.

Env vars:
  INTENTCI_PROVIDER  anthropic | openai | ollama | replay   (default: anthropic)
  INTENTCI_MODEL     model name (defaults below)
  INTENTCI_CACHE     cache dir (default: .intentci/cache)
  OLLAMA_HOST        default http://localhost:11434

Every response is cached by (provider, model, system, prompt, temperature, tag).
`replay` serves only from the cache, so a recorded demo runs offline and
gives the same output every time.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import urllib.request
from dataclasses import dataclass
from pathlib import Path

DEFAULT_MODELS = {
    "anthropic": "claude-sonnet-5-5",
    "openai": "gpt-5",
    "ollama": "qwen2.5-coder:14b",
}


class LLMError(RuntimeError):
    pass


@dataclass
class LLM:
    provider: str = os.environ.get("INTENTCI_PROVIDER", "anthropic")
    model: str = os.environ.get("INTENTCI_MODEL", "")
    cache_dir: Path = Path(os.environ.get("INTENTCI_CACHE", ".intentci/cache"))
    max_tokens: int = 4096

    def __post_init__(self) -> None:
        if not self.model:
            self.model = DEFAULT_MODELS.get(self.provider, "")

    @property
    def name(self) -> str:
        return f"{self.provider}:{self.model}"

    # ------------------------------------------------------------------ cache
    def _key(self, system: str, prompt: str, temperature: float, tag: str) -> str:
        raw = json.dumps([self.provider, self.model, system, prompt, temperature, tag])
        return hashlib.sha256(raw.encode()).hexdigest()[:24]

    def _cache_path(self, key: str) -> Path:
        return self.cache_dir / f"{key}.json"

    def complete(self, prompt: str, system: str = "", temperature: float = 0.0, tag: str = "") -> str:
        """`tag` separates otherwise-identical calls, e.g. the 3 independent variants."""
        key = self._key(system, prompt, temperature, tag)
        path = self._cache_path(key)
        if path.exists():
            return json.loads(path.read_text())["text"]
        if self.provider == "replay":
            # replay: look for any provider's recording of the same request
            for p in self.cache_dir.glob("*.json"):
                d = json.loads(p.read_text())
                if d.get("prompt") == prompt and d.get("system") == system and d.get("tag") == tag \
                        and d.get("temperature") == temperature:
                    return d["text"]
            raise LLMError("replay mode: no recorded response for this request")
        text = getattr(self, f"_call_{self.provider}")(prompt, system, temperature)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"provider": self.provider, "model": self.model, "system": system,
                                    "prompt": prompt, "temperature": temperature, "tag": tag,
                                    "text": text}, ensure_ascii=False, indent=1))
        return text

    # -------------------------------------------------------------- providers
    def _call_anthropic(self, prompt: str, system: str, temperature: float) -> str:
        import anthropic  # pip install anthropic; needs ANTHROPIC_API_KEY

        client = anthropic.Anthropic()
        msg = client.messages.create(
            model=self.model, max_tokens=self.max_tokens, temperature=temperature,
            system=system or anthropic.NOT_GIVEN,
            messages=[{"role": "user", "content": prompt}],
        )
        return "".join(b.text for b in msg.content if getattr(b, "type", "") == "text")

    def _call_openai(self, prompt: str, system: str, temperature: float) -> str:
        from openai import OpenAI  # pip install openai; needs OPENAI_API_KEY

        client = OpenAI()
        messages = ([{"role": "system", "content": system}] if system else []) + \
                   [{"role": "user", "content": prompt}]
        resp = client.chat.completions.create(model=self.model, messages=messages, temperature=temperature)
        return resp.choices[0].message.content or ""

    def _call_ollama(self, prompt: str, system: str, temperature: float) -> str:
        host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
        body = json.dumps({"model": self.model, "system": system, "prompt": prompt, "stream": False,
                           "options": {"temperature": temperature}}).encode()
        req = urllib.request.Request(f"{host}/api/generate", data=body,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=600) as r:
            return json.loads(r.read())["response"]


_FENCE = re.compile(r"```(?:[a-zA-Z0-9_+-]*)\n(.*?)```", re.S)


def extract_block(text: str, lang: str = "") -> str:
    """Return the first fenced code block (preferring `lang`), else the raw text."""
    if lang:
        m = re.search(rf"```{lang}\n(.*?)```", text, re.S)
        if m:
            return m.group(1).strip()
    m = _FENCE.search(text)
    return (m.group(1) if m else text).strip()


def extract_json(text: str):
    block = extract_block(text, "json")
    try:
        return json.loads(block)
    except json.JSONDecodeError:
        m = re.search(r"[\[{].*[\]}]", text, re.S)
        if not m:
            raise LLMError(f"no JSON in model output: {text[:200]}")
        return json.loads(m.group(0))
