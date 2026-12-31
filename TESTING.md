# Testing

| Test | Where | Result (2026-12-31, 0.2.0) |
|---|---|---|
| Unit: validation, provider adapters, model filters, errors, history, key file | `addon-tests` | 17 passed |
| Blender tools alone, Blender 5.3.1 desktop Linux (`blender_smoke.py`) | `blender-integration-tests` | Passed |
| Bundled add-on enable/disable | `blender-integration-tests` | Passed |
| Panel operators to scene through a local fake AI server (`blender_agent.py`) | `blender-integration-tests` | Passed |
| OpenRouter public model list (real) | `live-provider-tests` | 15 free tool-capable models |
| Real chat and tool call with Gemini, OpenRouter, Groq | `live-provider-tests` | Skipped: no keys |
| Android APK build | `android-apk` run 52883399888 | Succeeded |
| Static APK check | `inspect-apk` run 52884985619 | Passed |
| Android device | manual | Not run |

Device checklist: add-on installs; keyboard opens for the prompt and key fields; a request over
HTTPS succeeds; "add a red cube and animate it spinning" works; undo reverts it; delete asks first.

## Emulator startup test
`.github/workflows/emulator-startup.yml` installs the APK and checks that Blender's main() is entered,
the activity stays in the foreground, and the report screen records a forced crash.
Run 52958169276: main entered and foreground passed; forced-crash record failed; screen black.
It does not check rendering automatically and does not represent a phone GPU.
