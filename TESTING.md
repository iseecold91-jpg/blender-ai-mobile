# Testing

| Test | Command | Result |
|---|---|---|
| Unit (validation, URL rules, tool loop, confirmation, HTTP errors) | `python3 -m unittest discover -s tests -p 'test_*.py'` | 8 passed, 0 failed (Python 3.13) |
| Real Blender smoke | `blender -b --factory-startup --python-exit-code 1 -P tests/blender_smoke.py` | Not run |
| Android APK build | workflow `android-apk` | Not run |
| Device | manual | Not run |

Device checklist: add-on installs; keyboard opens for the prompt and key fields; a request over
HTTPS succeeds; "add a red cube and animate it spinning" works; undo reverts it; delete asks first.
