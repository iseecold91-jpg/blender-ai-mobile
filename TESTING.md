# Testing

| Test | Where | Result (2026-12-31) |
|---|---|---|
| Unit: validation, URL rules, tool loop, confirmation, HTTP errors | `addon-tests` | 8 passed |
| Tools in real Blender 5.3.1, desktop Linux (`tests/blender_smoke.py`) | `blender-integration-tests` | Passed (first run failed on a bug in the test helper, fixed) |
| Bundled add-on enable/disable (`tests/blender_bundled.py`) | `blender-integration-tests` | See latest run |
| Android APK build | `android-apk` run 52760261300 | Succeeded, 1 h 24 min |
| Static APK check: arm64, min SDK 29, add-on and CA bundle present | `inspect-apk` | Passed |
| Real AI provider request, Android device | manual | Not run |

Device checklist: add-on installs; keyboard opens for the prompt and key fields; a request over
HTTPS succeeds; "add a red cube and animate it spinning" works; undo reverts it; delete asks first.
