# Full path inside real Blender: panel operators -> HTTP -> tool calls -> scene.
# The AI server is a local fake, so this does NOT test any real provider.
# Needs the bundled add-on and --online-mode.
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import addon_utils
import bpy

addon_utils.enable("ai_copilot", default_set=True, handle_error=None)
from ai_copilot import providers, ui

replies, seen = [], []


class Fake(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send(200, {"data": [{"id": "test-model"}]})

    def do_POST(self):
        seen.append(json.loads(self.rfile.read(int(self.headers["content-length"]))))
        self.send(*replies.pop(0))

    def send(self, status, body):
        self.send_response(status)
        if status == 429:
            self.send_header("retry-after", "0.2")
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def log_message(self, *args):
        pass


server = HTTPServer(("127.0.0.1", 0), Fake)
threading.Thread(target=server.serve_forever, daemon=True).start()
providers.DEFAULT_URLS["groq"] = f"http://127.0.0.1:{server.server_port}"
queue = []
ui._schedule = lambda fn, first_interval=0: queue.append((time.monotonic() + first_interval, fn))


def pump():
    end = time.monotonic() + 30
    while queue and time.monotonic() < end:
        due, fn = queue.pop(0)
        time.sleep(max(0, due - time.monotonic()))
        again = fn()
        if again is not None:
            queue.append((time.monotonic() + again, fn))
    assert not queue, "job did not finish"


def call(name, args):
    return 200, {"choices": [{"message": {"role": "assistant", "tool_calls": [
        {"id": "c", "type": "function",
         "function": {"name": name, "arguments": json.dumps(args)}}]}}]}


def say(text):
    return 200, {"choices": [{"message": {"role": "assistant", "content": text}}]}


prefs = bpy.context.preferences.addons["ai_copilot"].preferences
prefs.provider = "groq"
ui._keys["groq"] = "test-key"
wm = bpy.context.window_manager

bpy.ops.ai_copilot.fetch_models()
pump()
assert ui._models["groq"] == ["test-model"]
prefs.model_groq = "test-model"

# tool call, with one rate limit that must be retried
replies[:] = [(429, {}), call("add_primitive", {"shape": "cube", "name": "AI cube"}), say("made")]
wm.ai_copilot_prompt = "add a cube"
bpy.ops.ai_copilot.send()
pump()
assert "AI cube" in bpy.data.objects and ui._state["status"] == "made", ui._state["status"]
assert "Current scene" in seen[0]["messages"][-1]["content"]

# history is resent; deleting needs approval
replies[:] = [call("delete_object", {"name": "AI cube"}), say("deleted")]
wm.ai_copilot_prompt = "delete it"
bpy.ops.ai_copilot.send()
pump()
assert any(m.get("content") == "add a cube" for m in seen[-1]["messages"])
assert ui._state["confirm"] and "AI cube" in bpy.data.objects
bpy.ops.ai_copilot.confirm(approve=True)
pump()
assert "AI cube" not in bpy.data.objects and len(ui._history.turns) == 2

# a removed model is reported and no chat request is sent
prefs.model_groq = "gone-model"
count = len(seen)
bpy.ops.ai_copilot.send()
pump()
assert "not in the provider's current list" in ui._state["status"] and len(seen) == count

bpy.ops.ai_copilot.test_tools()
assert ui._state["status"].startswith("Blender tools work")

# remembered keys are written only when the user opts in
import os
assert not os.path.exists(ui._key_path())
prefs.remember_keys = True
assert os.path.exists(ui._key_path())
prefs.remember_keys = False
assert not os.path.exists(ui._key_path())
server.shutdown()
print("AGENT FLOW TEST PASSED")
