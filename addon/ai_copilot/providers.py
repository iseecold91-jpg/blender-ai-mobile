# SPDX-License-Identifier: GPL-3.0-or-later
"""Gemini, OpenRouter, Groq, Anthropic and custom OpenAI-compatible APIs. Standard library only.

Docs: https://ai.google.dev/gemini-api/docs/openai
      https://openrouter.ai/docs  https://console.groq.com/docs
"""
import json
import ssl
import urllib.error
import urllib.parse
import urllib.request

LABELS = {"gemini": "Google Gemini", "openrouter": "OpenRouter (free models)", "groq": "Groq",
          "anthropic": "Anthropic (Claude)", "openai": "Custom OpenAI-compatible"}
DEFAULT_URLS = {"gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
                "openrouter": "https://openrouter.ai/api/v1",
                "groq": "https://api.groq.com/openai/v1",
                "anthropic": "https://api.anthropic.com/v1",
                "openai": "https://api.openai.com/v1"}
USER_AGENT = "ai-copilot/0.2 (Blender add-on)"
# Assistant message fields each API needs back. Anything else can be rejected.
KEEP = {"gemini": ("extra_content",), "openrouter": ("reasoning_details",)}
NOT_CHAT = ("embed", "whisper", "tts", "guard", "orpheus", "imagen", "veo", "-image", "audio",
            "-live", "lyria", "robotics", "aqa", "transcribe")


class ProviderError(Exception):
    def __init__(self, message, status=None, retry_after=None):
        super().__init__(message)
        self.status, self.retry_after = status, retry_after


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    # Following redirects would forward the API key to another host.
    def redirect_request(self, *args, **kwargs):
        return None


def check_url(url):
    parts = urllib.parse.urlsplit(url)
    local = parts.hostname in ("localhost", "127.0.0.1", "::1")
    if not parts.hostname or not (parts.scheme == "https" or (parts.scheme == "http" and local)):
        raise ProviderError("Base URL must use https (http is allowed only for localhost)")
    return url.rstrip("/")


def _ssl_context():
    try:
        import certifi  # bundled with Blender's Python; Android has no default CA file
        return ssl.create_default_context(cafile=certifi.where())
    except ImportError:
        return ssl.create_default_context()


def explain(status, detail, retry_after=None):
    wait = f" Try again in {retry_after:g} s." if retry_after else ""
    hints = {
        401: "The API key was rejected. Check the key and the selected provider.",
        402: "No credit for this request. Choose a free model or check your account.",
        403: "Access refused for this key, model or region.",
        404: "Model or address not found. Fetch the model list and choose again.",
        413: "Request too large for this model's limit. Start a new chat or pick another model.",
        429: "Usage limit reached (per minute or per day)." + wait,
        498: "The provider is at capacity. Try again later.",
    }
    hint = hints.get(status, "The provider had a server error. Try again later."
                     if status >= 500 else "The provider rejected the request.")
    return f"{hint} (HTTP {status}) {detail}".strip()


def http_json(url, headers, body=None, timeout=120):
    """GET when body is None, otherwise POST."""
    request = urllib.request.Request(
        url, data=None if body is None else json.dumps(body).encode(),
        headers={"content-type": "application/json", "user-agent": USER_AGENT, **headers})
    opener = urllib.request.build_opener(
        urllib.request.HTTPSHandler(context=_ssl_context()), _NoRedirect())
    try:
        with opener.open(request, timeout=timeout) as response:
            return json.load(response)
    except urllib.error.HTTPError as ex:
        detail = ex.read(400).decode(errors="replace")
        for value in headers.values():  # never echo a key back into the UI
            detail = detail.replace(value.removeprefix("Bearer "), "***")
        try:
            retry = float(ex.headers.get("retry-after"))
        except (TypeError, ValueError):
            retry = None
        raise ProviderError(explain(ex.code, detail, retry), ex.code, retry) from None
    except (urllib.error.URLError, OSError, ValueError) as ex:
        raise ProviderError(f"Connection failed: {ex}") from None


def _base(kind, base_url):
    if kind not in DEFAULT_URLS:
        raise ProviderError(f"unknown provider {kind!r}")
    # Only the custom and Anthropic options accept a typed URL, so other keys cannot be misdirected.
    custom = base_url if kind in ("openai", "anthropic") else ""
    return check_url(custom or DEFAULT_URLS[kind])


def _auth(kind, key):
    if kind == "anthropic":
        return {"x-api-key": key, "anthropic-version": "2023-06-01"}
    return {"authorization": f"Bearer {key}"} if key else {}


def _is_free(model):
    price = model.get("pricing") or {}
    return all(str(price.get(k)) in ("0", "0.0") for k in ("prompt", "completion"))


def list_models(kind, key, base_url="", transport=http_json):
    """Model ids usable for chat, read live from the provider."""
    url = _base(kind, base_url) + "/models" + ("?limit=1000" if kind == "anthropic" else "")
    data = transport(url, _auth(kind, key))
    try:
        ids = []
        for model in data["data"]:
            name = model["id"].removeprefix("models/")
            if kind == "openrouter":
                if _is_free(model) and "tools" in (model.get("supported_parameters") or []):
                    ids.append(name)
                continue
            if model.get("active") is False or any(word in name.lower() for word in NOT_CHAT):
                continue
            if kind == "gemini" and not name.startswith(("gemini", "gemma")):
                continue
            ids.append(name)
    except (KeyError, TypeError, AttributeError) as ex:
        raise ProviderError(f"Unexpected model list format: {ex!r}") from None
    return sorted(ids)


def check_key(kind, key, base_url="", transport=http_json):
    """Returns the model list. OpenRouter's list is public, so its key is checked separately."""
    if kind == "openrouter":
        transport(_base(kind, base_url) + "/key", _auth(kind, key))
    return list_models(kind, key, base_url, transport)


def probe_tool_calling(kind, key, model, base_url="", transport=http_json):
    """One small request: does this model answer with a structured tool call? Runs nothing."""
    tool = {"name": "report_ready", "description": "Report that you are ready.",
            "schema": {"type": "object", "properties": {"word": {"type": "string"}},
                       "required": ["word"], "additionalProperties": False}}
    provider = Provider(kind, key, model, "You must answer by calling the tool.", [tool],
                        base_url, transport=transport)
    provider.add_user("Call report_ready with word = ok.")
    _text, calls = provider.step()
    return any(name == "report_ready" and isinstance(args, dict) for _i, name, args in calls)


class Provider:
    def __init__(self, kind, api_key, model, system, tools, base_url="", history=(),
                 transport=http_json):
        self.url = _base(kind, base_url)
        if not model:
            raise ProviderError("Choose a model first (Fetch models, then Choose)")
        self.kind, self.key, self.model, self.system = kind, api_key, model, system
        self.tools, self.transport = tools, transport
        self.messages = [] if kind == "anthropic" else [{"role": "system", "content": system}]
        self.messages.extend(history)

    def add_user(self, text):
        self.messages.append({"role": "user", "content": text})

    def step(self):
        """One model turn. Returns (text, [(call_id, name, args_or_None)])."""
        try:
            return self._anthropic() if self.kind == "anthropic" else self._openai()
        except (KeyError, IndexError, TypeError, AttributeError) as ex:
            raise ProviderError(f"Unexpected response format: {ex!r}") from None

    def add_results(self, results):
        """results: [(call_id, text, is_error)], one per call of the last turn."""
        if self.kind == "anthropic":
            self.messages.append({"role": "user", "content": [
                {"type": "tool_result", "tool_use_id": i, "content": t, "is_error": e}
                for i, t, e in results]})
        else:
            self.messages.extend({"role": "tool", "tool_call_id": i,
                                  "content": ("ERROR: " if e else "") + t}
                                 for i, t, e in results)

    def _anthropic(self):
        data = self.transport(
            self.url + "/messages", _auth(self.kind, self.key),
            {"model": self.model, "max_tokens": 4096, "system": self.system,
             "messages": self.messages,
             "tools": [{"name": t["name"], "description": t["description"],
                        "input_schema": t["schema"]} for t in self.tools]})
        if data.get("stop_reason") == "max_tokens":
            raise ProviderError("Reply was cut off; try a smaller request")
        content = data["content"]
        self.messages.append({"role": "assistant", "content": content})
        text = "\n".join(b["text"] for b in content if b["type"] == "text")
        calls = [(b["id"], b["name"], b["input"]) for b in content if b["type"] == "tool_use"]
        return text, calls

    def _function(self, tool):
        function = {"name": tool["name"], "description": tool["description"],
                    "parameters": tool["schema"]}
        if self.kind == "gemini":  # accepts a subset of JSON Schema; we validate locally anyway
            function["parameters"] = _strip(tool["schema"])
            if not tool["schema"]["properties"]:
                del function["parameters"]
        return {"type": "function", "function": function}

    def _openai(self):
        data = self.transport(
            self.url + "/chat/completions", _auth(self.kind, self.key),
            {"model": self.model, "messages": self.messages,
             "tools": [self._function(t) for t in self.tools]})
        if "choices" not in data and "error" in data:
            error = data["error"]
            code = error.get("code") if isinstance(error.get("code"), int) else 500
            raise ProviderError(explain(code, str(error.get("message", ""))[:300]), code)
        choice = data["choices"][0]
        if choice.get("finish_reason") == "length":
            raise ProviderError("Reply was cut off; try a smaller request")
        message = choice["message"]
        calls, sent = [], []
        for number, call in enumerate(message.get("tool_calls") or []):
            call = {**call, "id": call.get("id") or f"call_{len(self.messages)}_{number}"}
            sent.append(call)
            try:
                args = json.loads(call["function"]["arguments"] or "{}")
            except ValueError:
                args = None
            calls.append((call["id"], call["function"]["name"], args))
        reply = {"role": "assistant", "content": message.get("content") or ""}
        if sent:
            reply["tool_calls"] = sent
        for field in KEEP.get(self.kind, ()):
            if message.get(field):
                reply[field] = message[field]
        self.messages.append(reply)
        return reply["content"], calls


def _strip(schema):
    if isinstance(schema, dict):
        return {k: _strip(v) for k, v in schema.items() if k != "additionalProperties"}
    return schema
