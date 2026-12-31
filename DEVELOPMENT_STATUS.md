# Development status (2026-12-31)

## Done
- Published: https://github.com/iseecold91-jpg/blender-ai-mobile (branch main).
- APK built from Blender's `android` branch at e1cb5848 (5.3 alpha) with AI Copilot bundled
  (run 52760261300, 306 MiB, debug-signed).
- AI Copilot tools pass in real desktop Blender 5.3.1. 8 unit tests pass.

## Not verified
- APK has never run on a device. UI panel, keyboard input and a real API call are untested.

## Next
1. Owner installs the APK and reports results (device model, Android version, RAM).
2. Fix what fails; then publish a release.
3. Own app name and id, and a stable signing key.
4. Rigging, Geometry Nodes, texture and render tools; then the mobile UI.
