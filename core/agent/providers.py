"""Chat providers with tool calling, over plain HTTPS (urllib: no vendor SDKs to package).

Conversation format used inside SpectraFind (converted per provider):
  {"role": "user", "content": str}
  {"role": "assistant", "content": str, "tool_calls": [{"id", "name", "args": dict}]}
  {"role": "tool", "id": str, "name": str, "content": str}
"""

import json
import urllib.error
import urllib.request

# name -> (kind, base URL, suggested model, needs key, note). Models are suggestions: the user can type any model.
PRESETS = {
    "Anthropic (Claude)": ("anthropic", "https://api.anthropic.com/v1", "claude-sonnet-5-5", True, "Paid API key."),
    "OpenAI (ChatGPT)": ("openai", "https://api.openai.com/v1", "gpt-4.1-mini", True, "Paid API key."),
    "Google Gemini": ("openai", "https://generativelanguage.googleapis.com/v1beta/openai", "gemini-2.5-flash", True,
                      "Free tier available (Google AI Studio key). Free-tier prompts may be used by Google to improve "
                      "its products."),
    "DeepSeek": ("openai", "https://api.deepseek.com/v1", "deepseek-chat", True, "Low-cost API key."),
    "Groq": ("openai", "https://api.groq.com/openai/v1", "llama-3.3-70b-versatile", True, "Free tier with rate limits."),
    "OpenRouter": ("openai", "https://openrouter.ai/api/v1", "openrouter/free", True,
                   "Free models (':free') with daily limits."),
    "Ollama (offline, this computer)": ("openai", "http://localhost:11434/v1", "qwen3:8b", False,
                                        "Free and offline: nothing leaves this computer. Needs Ollama installed."),
    "Other OpenAI-compatible": ("openai", "", "", True, "Any server with an OpenAI-compatible /chat/completions."),
}


class ProviderError(RuntimeError):
    pass


def _post(url, body, headers, timeout):
    data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json", **headers}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode()), len(data)
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:400]
        hint = {401: "The API key was refused.", 403: "The API key has no access to this model.",
                404: "Model or endpoint not found: check the model name and base URL.",
                429: "Rate limit or quota reached: wait a minute, or use another provider."}.get(e.code, "")
        raise ProviderError(f"HTTP {e.code}. {hint} {detail}".strip()) from e
    except urllib.error.URLError as e:
        raise ProviderError(f"Could not reach {url}: {e.reason}") from e


class Provider:
    def __init__(self, preset, model=None, api_key=None, base_url=None, timeout=180):
        kind, url, default_model, needs_key, _ = PRESETS.get(preset, PRESETS["Other OpenAI-compatible"])
        self.name, self.kind = preset, kind
        self.base_url = (base_url or url).rstrip("/")
        self.model = model or default_model
        self.api_key = api_key
        self.timeout = timeout
        if not self.base_url:
            raise ProviderError("Enter the server's base URL.")
        if not self.model:
            raise ProviderError("Enter a model name.")
        if needs_key and not api_key:
            raise ProviderError(f"{preset} needs an API key.")
        self.bytes_sent = 0

    def chat(self, system, messages, tools):
        """Returns {"text": str, "tool_calls": [{"id", "name", "args"}]}."""
        if self.kind == "anthropic":
            return self._anthropic(system, messages, tools)
        return self._openai(system, messages, tools)

    # Anthropic Messages API
    def _anthropic(self, system, messages, tools):
        conv = []
        for m in messages:
            if m["role"] == "user":
                conv.append({"role": "user", "content": m["content"]})
            elif m["role"] == "assistant":
                blocks = [{"type": "text", "text": m["content"]}] if m.get("content") else []
                blocks += [{"type": "tool_use", "id": c["id"], "name": c["name"], "input": c["args"]}
                           for c in m.get("tool_calls", [])]
                conv.append({"role": "assistant", "content": blocks or [{"type": "text", "text": "…"}]})
            else:
                block = {"type": "tool_result", "tool_use_id": m["id"], "content": m["content"]}
                if conv and conv[-1]["role"] == "user" and isinstance(conv[-1]["content"], list):
                    conv[-1]["content"].append(block)
                else:
                    conv.append({"role": "user", "content": [block]})
        body = {"model": self.model, "max_tokens": 4096, "system": system, "messages": conv,
                "tools": [{"name": t["name"], "description": t["description"], "input_schema": t["parameters"]}
                          for t in tools]}
        out, n = _post(self.base_url + "/messages", body, {"x-api-key": self.api_key,
                                                           "anthropic-version": "2023-06-01"}, self.timeout)
        self.bytes_sent += n
        text = "".join(b.get("text", "") for b in out.get("content", []) if b.get("type") == "text")
        calls = [{"id": b["id"], "name": b["name"], "args": b.get("input") or {}}
                 for b in out.get("content", []) if b.get("type") == "tool_use"]
        return {"text": text, "tool_calls": calls}

    # OpenAI-compatible chat completions
    def _openai(self, system, messages, tools):
        conv = [{"role": "system", "content": system}]
        for m in messages:
            if m["role"] == "user":
                conv.append({"role": "user", "content": m["content"]})
            elif m["role"] == "assistant":
                msg = {"role": "assistant", "content": m.get("content") or None}
                if m.get("tool_calls"):
                    msg["tool_calls"] = [{"id": c["id"], "type": "function",
                                          "function": {"name": c["name"], "arguments": json.dumps(c["args"])}}
                                         for c in m["tool_calls"]]
                conv.append(msg)
            else:
                conv.append({"role": "tool", "tool_call_id": m["id"], "content": m["content"]})
        body = {"model": self.model, "messages": conv,
                "tools": [{"type": "function", "function": t} for t in tools]}
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}
        out, n = _post(self.base_url + "/chat/completions", body, headers, self.timeout)
        self.bytes_sent += n
        try:
            msg = out["choices"][0]["message"]
        except (KeyError, IndexError) as e:
            raise ProviderError(f"Unexpected reply from the server: {str(out)[:300]}") from e
        calls = []
        for i, c in enumerate(msg.get("tool_calls") or []):
            fn = c.get("function", {})
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except json.JSONDecodeError:
                args = {"_unparsed": fn.get("arguments")}
            calls.append({"id": c.get("id") or f"call_{i}", "name": fn.get("name"), "args": args})
        return {"text": msg.get("content") or "", "tool_calls": calls}
