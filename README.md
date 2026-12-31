# Blender AI Mobile

Unofficial project: real Blender on Android plus an AI Copilot that edits the scene through
validated tools. Not affiliated with or endorsed by the Blender Foundation.

- `addon/ai_copilot/` - the Copilot add-on (Gemini, OpenRouter, Groq; Claude and custom APIs optional)
- `.github/workflows/` - add-on tests, Blender integration test, Android APK build (separate)
- `tests/` - unit tests and a real-Blender smoke test

## Try the add-on on an Android phone or tablet

1. Install a Blender APK. With the APK built by this repository (see BUILD.md), the add-on is
   already inside: skip step 3 and enable **AI Copilot** under Preferences > Add-ons.
2. Preferences > System: turn on Allow Online Access.
3. Preferences > Get Extensions > menu > Install from Disk: pick `ai_copilot-0.2.0.zip`.
4. In the 3D viewport sidebar open the **AI** tab and pick a provider.
5. **Set API key**, **Fetch models**, **Choose model**, then **Test AI connection**.
6. **Test Blender tools** (no AI needed), then type a request and **Send**.

| Provider | Get a key | Free use |
|---|---|---|
| Google Gemini | https://aistudio.google.com/apikey | Free tier on some models. Google may use free-tier prompts to improve its products. The model list does not say which models are free. |
| OpenRouter | https://openrouter.ai/keys | Only zero-price, tool-capable models are listed. Low daily limits. |
| Groq | https://console.groq.com/keys | Free plan with per-minute and daily limits. |

Limits change; check your account. One request from you may use several API calls.
Keys are kept in memory unless you turn on **Remember API keys on this device** in the add-on
preferences (stored unencrypted in Blender's private config folder).

Licence: GPL-3.0-or-later (see LICENSE). Blender is GPL-2.0-or-later; the APK workflow
fetches its source and libraries from upstream, under their own licences.
