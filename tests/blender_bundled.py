# The add-on bundled as the APK ships it (scripts/addons_core): enable it through Blender.
import addon_utils
import bpy

module = addon_utils.enable("ai_copilot", default_set=True, handle_error=None)
assert module is not None, "add-on did not load"
prefs = bpy.context.preferences.addons["ai_copilot"].preferences
assert prefs.provider == "gemini" and not prefs.model_gemini  # no hardcoded model
assert not prefs.remember_keys
assert hasattr(bpy.types, "AICOPILOT_PT_panel")
assert bpy.ops.ai_copilot.send.poll()
addon_utils.disable("ai_copilot", default_set=True)
assert not hasattr(bpy.types, "AICOPILOT_PT_panel")
print("BUNDLED ADD-ON TEST PASSED")
