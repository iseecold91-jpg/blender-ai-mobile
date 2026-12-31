"""Real provider calls: model list and structured tool calling. Does not involve Blender.
Keys come from environment variables; a provider without a key is reported as SKIPPED."""
import os
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "addon"))
from ai_copilot import providers  # noqa: E402

failed = False
free = providers.list_models("openrouter", "")  # public endpoint, no key needed
print(f"openrouter public list: {len(free)} free tool-capable models")
for kind in ("gemini", "openrouter", "groq"):
    key = os.environ.get(kind.upper() + "_API_KEY", "")
    if not key:
        print(f"{kind}: SKIPPED (no key)")
        continue
    try:
        models = providers.check_key(kind, key)
        print(f"{kind}: key accepted, {len(models)} models")
        chosen = os.environ.get(kind.upper() + "_MODEL")
        for model in [chosen] if chosen else sorted(models, reverse=True)[:6]:
            try:
                if providers.probe_tool_calling(kind, key, model):
                    print(f"{kind}: TOOL CALL OK with {model}")
                    break
                print(f"{kind}: {model} answered without a tool call")
            except providers.ProviderError as ex:
                print(f"{kind}: {model}: {ex}")
        else:
            failed = True
    except providers.ProviderError as ex:
        print(f"{kind}: FAILED: {ex}")
        failed = True
sys.exit(1 if failed or not free else 0)
