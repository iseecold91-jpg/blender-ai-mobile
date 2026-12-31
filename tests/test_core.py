import json, sys, threading, unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "addon"))
from ai_copilot import agent, chat, keys, providers, tools


class Validation(unittest.TestCase):
    def test_accepts_valid(self):
        tools.validate("add_primitive", {"shape": "cube", "location": [0, 0, 1]})
        tools.validate("set_keyframes", {"name": "a", "property": "location",
                                         "keys": [{"frame": 1, "value": [0, 0, 0]}]})

    def test_rejects_bad(self):
        for name, args in [
            ("run_python", {}), ("add_primitive", None), ("add_primitive", {}),
            ("add_primitive", {"shape": "torus"}), ("add_primitive", {"shape": "cube", "x": 1}),
            ("add_primitive", {"shape": "cube", "location": [0, 0]}),
            ("add_primitive", {"shape": "cube", "location": [0, 0, float("nan")]}),
            ("set_frame_range", {"start": True, "end": 2}),
            ("set_material", {"object_name": "a", "color": [2, 0, 0]})]:
            with self.subTest(name=name, args=args), self.assertRaises(tools.ToolError):
                tools.validate(name, args)


class Urls(unittest.TestCase):
    def test_https_required(self):
        providers.check_url("https://example.com/v1")
        providers.check_url("http://localhost:11434/v1")
        for bad in ("http://example.com", "ftp://x", "example.com"):
            with self.assertRaises(providers.ProviderError):
                providers.check_url(bad)


class FakeServer(BaseHTTPRequestHandler):
    replies, seen = [], []

    def do_GET(self):
        self.reply(None)

    def do_POST(self):
        self.reply(json.loads(self.rfile.read(int(self.headers["content-length"]))))

    def reply(self, body):
        FakeServer.seen.append((self.path, dict(self.headers), body))
        status, reply = FakeServer.replies.pop(0)
        self.send_response(status)
        if status == 429:
            self.send_header("retry-after", "7")
        if status == 302:
            self.send_header("location", "/elsewhere")
        self.end_headers()
        self.wfile.write(json.dumps(reply).encode())

    def log_message(self, *args):
        pass


class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), FakeServer)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}/v1"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

class Loop(Server):
    def make(self, kind, executed):
        FakeServer.seen.clear()
        provider = providers.Provider(kind, "k", "m", "sys", tools.TOOLS, self.url)
        session = agent.Session(provider, lambda n, a: executed.append((n, a)) or {"ok": 1})
        session.start("hi")
        return session

    def anthropic_call(self, name, args):
        return 200, {"stop_reason": "tool_use", "content": [
            {"type": "tool_use", "id": "t1", "name": name, "input": args}]}

    def test_anthropic_round_trip(self):
        FakeServer.replies[:] = [self.anthropic_call("add_primitive", {"shape": "cube"}),
                                 (200, {"content": [{"type": "text", "text": "done"}]})]
        executed = []
        s = self.make("anthropic", executed)
        self.assertEqual(s.handle(s.request())[0], "continue")
        self.assertEqual(s.handle(s.request()), ("done", "done"))
        self.assertEqual(executed, [("add_primitive", {"shape": "cube"})])
        path, headers, body = FakeServer.seen[1]
        self.assertEqual(path, "/v1/messages")
        self.assertEqual(body["messages"][-1]["content"][0]["tool_use_id"], "t1")

    def test_openai_bad_json_is_reported(self):
        call = {"id": "c1", "type": "function",
                "function": {"name": "add_primitive", "arguments": "{oops"}}
        FakeServer.replies[:] = [(200, {"choices": [{"message": {
            "role": "assistant", "content": None, "tool_calls": [call]}}]})]
        executed = []
        s = self.make("openai", executed)
        self.assertIn("1 failed", s.handle(s.request())[1])
        self.assertEqual(executed, [])
        self.assertTrue(s.provider.messages[-1]["content"].startswith("ERROR"))
        self.assertEqual(FakeServer.seen[0][0], "/v1/chat/completions")

    def test_delete_needs_approval(self):
        for approve, expected in ((False, 0), (True, 1)):
            FakeServer.replies[:] = [self.anthropic_call("delete_object", {"name": "Cube"})]
            executed = []
            s = self.make("anthropic", executed)
            self.assertEqual(s.handle(s.request())[0], "confirm")
            self.assertEqual(executed, [])
            s.run(approve)
            self.assertEqual(len(executed), expected)

    def test_step_limit(self):
        s = self.make("anthropic", [])
        s.steps = agent.MAX_STEPS
        self.assertEqual(s.handle(("", [("a", "get_scene_info", {})]))[0], "done")

    def test_http_error_and_redirect_refused(self):
        for status in (401, 302):
            FakeServer.replies[:] = [(status, {"error": "no"})]
            s = self.make("anthropic", [])
            with self.assertRaisesRegex(providers.ProviderError, str(status)):
                s.request()
            self.assertEqual(len(FakeServer.seen), 1)


MODELS = {"data": [
    {"id": "models/gemini-x-flash"}, {"id": "gemini-embedding-9"}, {"id": "other"},
    {"id": "free/tools", "pricing": {"prompt": "0", "completion": "0"},
     "supported_parameters": ["tools"]},
    {"id": "free/notools", "pricing": {"prompt": "0", "completion": "0"},
     "supported_parameters": []},
    {"id": "paid/tools", "pricing": {"prompt": "0.1", "completion": "0.2"},
     "supported_parameters": ["tools"]},
    {"id": "whisper-z"}, {"id": "off", "active": False}]}


class FreeProviders(unittest.TestCase):
    def fake(self, *replies):
        seen, queue = [], list(replies)

        def transport(url, headers, body=None):
            seen.append((url, headers, body))
            return queue.pop(0)
        return transport, seen

    def test_model_filters(self):
        for kind, expected in (("openrouter", ["free/tools"]), ("gemini", ["gemini-x-flash"])):
            self.assertEqual(providers.list_models(kind, "k", transport=self.fake(MODELS)[0]),
                             expected)
        groq = providers.list_models("groq", "k", transport=self.fake(MODELS)[0])
        self.assertNotIn("whisper-z", groq)
        self.assertNotIn("off", groq)

    def test_openrouter_key_is_checked(self):
        transport, seen = self.fake({"data": {}}, MODELS)
        providers.check_key("openrouter", "k", transport=transport)
        self.assertTrue(seen[0][0].endswith("/key"))

    def test_fixed_hosts_ignore_typed_url(self):
        for kind in ("gemini", "openrouter", "groq"):
            p = providers.Provider(kind, "k", "m", "s", [], "https://evil.example")
            self.assertEqual(p.url, providers.DEFAULT_URLS[kind])

    def test_each_provider_round_trip(self):
        message = {"role": "assistant", "content": None, "reasoning": "secret thoughts",
                   "reasoning_details": [1], "extra_content": {"a": 1}, "tool_calls": [{
                       "id": "", "type": "function",
                       "extra_content": {"google": {"thought_signature": "sig"}},
                       "function": {"name": "get_scene_info", "arguments": "{}"}}]}
        for kind in ("gemini", "openrouter", "groq"):
            with self.subTest(kind):
                transport, seen = self.fake({"choices": [{"message": message}]})
                p = providers.Provider(kind, "k", "m", "s", tools.TOOLS, transport=transport)
                p.add_user("hi")
                _text, calls = p.step()
                p.add_results([(calls[0][0], "{}", False)])
                reply, result = p.messages[-2], p.messages[-1]
                self.assertNotIn("reasoning", reply)
                self.assertEqual("reasoning_details" in reply, kind == "openrouter")
                self.assertEqual("extra_content" in reply, kind == "gemini")
                self.assertIn("extra_content", reply["tool_calls"][0])
                self.assertEqual(result["tool_call_id"], reply["tool_calls"][0]["id"])
                schema = json.dumps(seen[0][2]["tools"])
                self.assertEqual("additionalProperties" in schema, kind != "gemini")

    def test_probe(self):
        call = {"id": "1", "function": {"name": "report_ready", "arguments": '{"word":"ok"}'}}
        for reply, expected in (({"tool_calls": [call]}, True), ({"content": "ok"}, False)):
            transport = self.fake({"choices": [{"message": reply}]})[0]
            self.assertIs(providers.probe_tool_calling("groq", "k", "m", transport=transport),
                          expected)

    def test_error_inside_200(self):
        transport = self.fake({"error": {"code": 429, "message": "limit"}})[0]
        p = providers.Provider("openrouter", "k", "m", "s", [], transport=transport)
        with self.assertRaisesRegex(providers.ProviderError, "Usage limit"):
            p.step()


class Limits(Server):
    def test_retry_after_and_key_redacted(self):
        FakeServer.replies[:] = [(429, {"error": "slow down secretkey123"})]
        with self.assertRaises(providers.ProviderError) as caught:
            providers.http_json(self.url + "/x", {"authorization": "Bearer secretkey123"}, {})
        self.assertEqual((caught.exception.status, caught.exception.retry_after), (429, 7))
        self.assertNotIn("secretkey123", str(caught.exception))


class Memory(unittest.TestCase):
    def test_history(self):
        h = chat.History()
        owner = ("groq", "m", "")
        self.assertEqual(h.messages(owner), [])
        for i in range(chat.MAX_TURNS + 2):
            h.add([{"role": "user", "content": f"{i} + scene"},
                   {"role": "assistant", "content": "ok"}], str(i))
        messages = h.messages(owner)
        self.assertEqual(len(messages), chat.MAX_TURNS * 2)
        self.assertEqual(messages[0]["content"], "2")
        self.assertEqual(h.messages(("gemini", "m", "")), [])

    def test_key_file(self):
        import os, tempfile
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "k.json")
            keys.save(path, {"groq": "abc"})
            self.assertEqual(os.stat(path).st_mode & 0o777, 0o600)
            self.assertEqual(keys.load(path), {"groq": "abc"})
            keys.delete(path)
            self.assertEqual(keys.load(path), {})


if __name__ == "__main__":
    unittest.main()
