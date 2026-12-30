import json, sys, threading, unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "addon"))
from ai_copilot import agent, providers, tools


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

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["content-length"])))
        FakeServer.seen.append((self.path, dict(self.headers), body))
        status, reply = FakeServer.replies.pop(0)
        self.send_response(status)
        if status == 302:
            self.send_header("location", "/elsewhere")
        self.end_headers()
        self.wfile.write(json.dumps(reply).encode())

    def log_message(self, *args):
        pass


class Loop(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), FakeServer)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f"http://127.0.0.1:{cls.server.server_port}/v1"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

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


if __name__ == "__main__":
    unittest.main()
