# Known limitations

- No rigging, character animation, Geometry Nodes, image textures, sculpting or render-start tools yet.
- No custom mobile interface yet; the UI is whatever the installed Blender build provides.
- Upstream Android support is in development; devices may crash or be unsupported.
- arm64 and Vulkan only. Official branch minimum is Android 10.
- Scene data, including object and material names, is sent to the chosen AI provider.
- Remembered API keys are unencrypted (no Android Keystore yet); the debug-signed APK can be
  read through USB debugging.
- No real Gemini, OpenRouter or Groq chat call has been tested yet (only the public OpenRouter list).
- Free models vary: some do not make tool calls, or make poor ones. Modelling is limited to
  primitives, custom meshes, modifiers, parenting and keyframes.
- Some OpenAI-compatible servers do not support tool calling.
- "Blender" is a Blender Foundation trademark: check its trademark policy and rename
  before distributing an app publicly.
- The built APK still uses the name "Blender", id `org.blender.blender` and a per-build debug key.

## Startup (2026-12-31)
- A startup crash was reported on a phone and is not yet fixed or verified.
- In the emulator the screen stays black after Blender starts.
- Security: the launcher activity is exported and accepts command-line arguments from other apps
  (including --python-expr). Do not store real API keys on a device with untrusted apps.
