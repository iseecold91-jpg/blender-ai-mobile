# Development status (2026-12-31)

## Done
- AI Copilot 0.2.0: Gemini, OpenRouter (free models), Groq; Claude and custom APIs optional.
  Live model lists, connection test, separate Blender tool test, usage-limit handling, history,
  scene context, 14 tools.
- Tests pass, including the full panel-to-scene path in Blender 5.3.1 with a fake AI server.
- APK built with 0.2.0 bundled (run 52883399888) and statically checked.

## Not verified
- No real Gemini, OpenRouter or Groq chat call (no keys). APK never run on a device.

## Next
1. Owner adds a provider key as a repository secret and runs `live-provider-tests`.
2. Owner installs the APK and reports device model, Android version, RAM and results.
3. Fix failures; then publish a release.
4. Own app name/id, stable signing key, Android Keystore for API keys.
5. Armatures, Geometry Nodes, textures, render tools; then the mobile UI.
