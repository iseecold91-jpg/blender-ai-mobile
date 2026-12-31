# Blender AI Mobile

Unofficial project: real Blender on Android plus an AI Copilot that edits the scene through
validated tools. Not affiliated with or endorsed by the Blender Foundation.

- `addon/ai_copilot/` - the Copilot add-on (Anthropic and OpenAI-compatible APIs)
- `.github/workflows/` - add-on tests, Blender integration test, Android APK build (separate)
- `tests/` - unit tests and a real-Blender smoke test

## Try the add-on on an Android phone or tablet

1. Install a Blender APK. With the APK built by this repository (see BUILD.md), the add-on is
   already inside: skip step 3 and enable **AI Copilot** under Preferences > Add-ons.
2. Preferences > System: turn on Allow Online Access.
3. Preferences > Get Extensions > menu > Install from Disk: pick `ai_copilot-0.1.0.zip`.
4. In the 3D viewport sidebar, open the **AI** tab, set your API key and send a request.

For an OpenAI-compatible provider, set the API type, model and base URL in the add-on preferences.
The key is kept in memory only, so enter it again after restarting. API usage is billed by the provider.

Licence: GPL-3.0-or-later (see LICENSE). Blender is GPL-2.0-or-later; the APK workflow
fetches its source and libraries from upstream, under their own licences.
