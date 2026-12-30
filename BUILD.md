# Building (from a phone)

1. Create a **public** GitHub repository (standard runners are free for public repositories).
2. Upload this project, keeping folder names, including `.github/`.
3. Actions tab: check `addon-tests` and `blender-integration-tests` (they run on push). Then run `android-apk` > Run workflow.
4. Download the `blender-ai-mobile-apk` artifact, unzip and install it.

The first build may take over an hour (another project reports about 77 minutes).
The APK is signed with a throwaway debug key, so a later build cannot update an earlier one:
save your .blend files outside the app, uninstall, then install.

Add-on zip only: `python3 scripts/package_addon.py`.

## Ready-made APKs (none tested by this project)

- Official demo, tablet-focused, about 2.3 GB:
  https://mirror.blender.org/demo/tablet/blender-demo-bcon2026.apk
- Unofficial community builds, about 300 MB, arm64, Android 12+, Vulkan:
  https://blenderandroid.github.io/ (verify the listed SHA-256)

## Sources

- https://github.com/blender/blender (branch `android`, official mirror)
- https://projects.blender.org/blender/blender/issues/164191 (tracking task)
- https://notes.blender.org/s/NCSKv4Bvvy (build notes)
