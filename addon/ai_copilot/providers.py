# SPDX-License-Identifier: GPL-3.0-or-later
"""Anthropic and OpenAI-compatible chat APIs with tool calling. Standard library only."""
import json
import ssl
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_URLS = {"anthropic": "https://api.anthropic.com/v1",
                "openai": "https://api.openai.com/v1"}


class ProviderError(Exception):
    pass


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


def post_json(url, headers, body, timeout=120):
    request = urllib.request.Request(
        url, data=json.dumps(body).encode(), method="POST",
        headers={"content-type": "application/json", **headers})
    opener = urllib.request.build_opener(
        urllib.request.HTTPSHandler(context=_ssl_context()), _NoRedirect())
    try:
        with opener.open(request, timeout=timeout) as response:
            return json.load(response)
    except urllib.error.HTTPError as ex:
        detail = ex.read(500).decode(errors="replace")
        raise ProviderError(f"HTTP {ex.code}: {detail}") from None
    except (urllib.error.URLError, OSError, ValueError) as ex:
        raise ProviderError(f"Request failed: {ex}") from None


class Provider:
    def __init__(self, kind, api_key, model, system, tools, base_url="", transport=post_json):
        if kind not in DEFAULT_URLS:
            raise ProviderError(f"unknown provider {kind!r}")
        if not model:
            raise ProviderError("Set a model name in the add-on preferences")
        self.kind, self.key, self.model, self.system = kind, api_key, model, system
        self.tools, self.transport = tools, transport
        self.url = check_url(base_url or DEFAULT_URLS[kind])
        self.messages = [] if kind == "anthropic" else [{"role": "system", "content": system}]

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
            self.url + "/messages",
            {"x-api-key": self.key, "anthropic-version": "2023-06-01"},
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

    def _openai(self):
        headers = {"authorization": f"Bearer {self.key}"} if self.key else {}
        data = self.transport(
            self.url + "/chat/completions", headers,
            {"model": self.model, "messages": self.messages,
             "tools": [{"type": "function", "function": {
                 "name": t["name"], "description": t["description"],
                 "parameters": t["schema"]}} for t in self.tools]})
        choice = data["choices"][0]
        if choice.get("finish_reason") == "length":
            raise ProviderError("Reply was cut off; try a smaller request")
        message = choice["message"]
        self.messages.append(message)
        calls = []
        for call in message.get("tool_calls") or []:
            try:
                args = json.loads(call["function"]["arguments"] or "{}")
            except ValueError:
                args = None
            calls.append((call["id"], call["function"]["name"], args))
        return message.get("content") or "", calls
