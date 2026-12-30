# Development status (2026-12-30)

## Done
- Sources found. `android` branch cloned and inspected at 2ca6aa7b (5.3 alpha).
- AI Copilot 0.1.0 written: 11 tools, two API formats, confirmation, undo, packaging.
- 8 unit tests pass. Python syntax check passes. Add-on zip builds.
- Cloud build and test workflows written.

## Not done / not verified
- `executor.py`, `ui.py`: never run inside Blender.
- Neither workflow has run. No APK built by this project.
- No real provider API call made (tests use a local fake server).
- No device test.

## Blockers
- This workspace gets 403 from projects.blender.org (prebuilt libraries) and dl.google.com (NDK).
- No GitHub account linked, so code cannot be pushed or workflows started from here.

## Next
1. Owner links GitHub (or uploads the files) and runs the test workflows; fix what fails.
2. Run `android-apk`; fix build errors.
3. Device test on the owner's phone.
4. Rigging, Geometry Nodes, texture and render tools; then the mobile UI.
