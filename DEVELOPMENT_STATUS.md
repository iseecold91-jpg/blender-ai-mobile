# Development status (2026-12-31)

## Startup crash: NOT fixed or verified on a phone
Reported: black screen, then exit to the home screen. No phone crash log has been received.

Done:
- Upstream pin moved to 2ca6aa7b (includes a Vulkan swapchain crash fix; not proven to be this crash).
- "Blender Diagnostics" launcher icon: startup stages, exit reasons, logs, Share report.
- Emulator startup test (x86_64 with ARM translation, SwiftShader).
- Fixed a startup exit seen in the emulator (BLENDER_ANDROID_EXTRACT_DIR not visible to native code).
  Probably specific to ARM translation; a real phone may not be affected.

Latest results:
- APK build run 52950005905: success. Static inspection run 52961856473: success.
- Emulator run 52958169276: FAILED overall. Blender main() entered, process alive and in the
  foreground for 6 minutes, but the screen stayed black (viewport never drawn). The log stops after
  locale setup. The exit-reason check for a forced crash also failed (no exit record on the emulator).

## Also not verified
- No real Gemini, OpenRouter or Groq chat call (no keys).

## Next
1. Owner installs the APK from run 52950005905 and sends the Diagnostics report.
2. Fix from that report. Meanwhile: get thread backtraces for the emulator black screen.
3. Restrict the exported "args" intent extra (any app can pass --python-expr) before real API keys are used.
4. Release only after a tested APK. Then: app name/id, Android Keystore, more tools, mobile UI.
