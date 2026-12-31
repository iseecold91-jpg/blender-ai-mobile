# Known limitations

- No rigging, character animation, Geometry Nodes, image textures, sculpting or render-start tools yet.
- No custom mobile interface yet; the UI is whatever the installed Blender build provides.
- Upstream Android support is in development; devices may crash or be unsupported.
- arm64 and Vulkan only. Official branch minimum is Android 10.
- Scene data, including object and material names, is sent to the chosen AI provider.
- The API key is not saved. It stays in memory while Blender runs.
- Some OpenAI-compatible servers do not support tool calling.
- "Blender" is a Blender Foundation trademark: check its trademark policy and rename
  before distributing an app publicly.
- The built APK still uses the name "Blender", id `org.blender.blender` and a per-build debug key.
