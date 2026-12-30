# SPDX-License-Identifier: GPL-3.0-or-later
"""Preferences, operators and the sidebar panel."""
import textwrap
import threading

import bpy
from bpy.app.handlers import persistent

from . import agent, executor, providers, tools

_key = ""  # held in memory only, never written to disk
_state = {"session": None, "status": "Ready", "busy": False, "confirm": False, "run": 0}


def _redraw():
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == 'VIEW_3D':
                area.tag_redraw()


def _finish(message):
    _state.update(session=None, busy=False, confirm=False, status=message)
    _state["run"] += 1
    _redraw()


def _undo_push():
    windows = bpy.context.window_manager.windows
    if windows:
        with bpy.context.temp_override(window=windows[0]):
            bpy.ops.ed.undo_push(message="AI Copilot")


def _request():
    """Call the model in a thread; poll from a main-thread timer."""
    session, run, box = _state["session"], _state["run"], {}

    def work():
        try:
            box["reply"] = session.request()
        except Exception as ex:
            box["error"] = str(ex)

    def poll():
        if run != _state["run"]:
            return None  # stopped or file changed: drop the late reply
        if not box:
            return 0.2
        if "error" in box:
            _finish(box["error"])
            return None
        try:
            _apply(*session.handle(box["reply"]))
        except Exception as ex:
            _finish(f"Internal error: {ex}")
        return None

    _state.update(busy=True, status="Thinking...")
    threading.Thread(target=work, daemon=True).start()
    bpy.app.timers.register(poll, first_interval=0.2)
    _redraw()


def _apply(state, message):
    if state == "done":
        _finish(message)
    elif state == "confirm":
        _state.update(busy=False, confirm=True, status=message)
        _redraw()
    else:
        _request()


class Preferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    provider: bpy.props.EnumProperty(name="API", items=[
        ('anthropic', "Anthropic (Claude)", ""), ('openai', "OpenAI-compatible", "")])
    model: bpy.props.StringProperty(name="Model", default="claude-sonnet-5-6")
    base_url: bpy.props.StringProperty(name="Base URL", description="Empty uses the official URL")

    def draw(self, context):
        for name in ("provider", "model", "base_url"):
            self.layout.prop(self, name)


class AICOPILOT_OT_key(bpy.types.Operator):
    bl_idname = "ai_copilot.set_key"
    bl_label = "Set API key"

    key: bpy.props.StringProperty(name="API key", subtype='PASSWORD', options={'SKIP_SAVE'})

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        global _key
        _key, self.key = self.key.strip(), ""
        return {'FINISHED'}


class AICOPILOT_OT_send(bpy.types.Operator):
    bl_idname = "ai_copilot.send"
    bl_label = "Send"

    def execute(self, context):
        prompt = context.window_manager.ai_copilot_prompt.strip()
        prefs = context.preferences.addons[__package__].preferences
        if _state["session"] or not prompt:
            return {'CANCELLED'}
        if not bpy.app.online_access:
            self.report({'ERROR'}, "Enable Preferences > System > Allow Online Access")
            return {'CANCELLED'}
        # The key goes to the official host, or to the base URL the user typed.
        try:
            provider = providers.Provider(prefs.provider, _key, prefs.model, agent.SYSTEM,
                                          tools.TOOLS, prefs.base_url.strip())
        except providers.ProviderError as ex:
            self.report({'ERROR'}, str(ex))
            return {'CANCELLED'}
        _state["session"] = agent.Session(provider, executor.execute, _undo_push)
        _state["session"].start(prompt)
        _request()
        return {'FINISHED'}


class AICOPILOT_OT_confirm(bpy.types.Operator):
    bl_idname = "ai_copilot.confirm"
    bl_label = "Confirm"

    approve: bpy.props.BoolProperty()

    def execute(self, context):
        if not _state["confirm"]:
            return {'CANCELLED'}
        _state["confirm"] = False
        _apply(*_state["session"].run(self.approve))
        return {'FINISHED'}


class AICOPILOT_OT_stop(bpy.types.Operator):
    bl_idname = "ai_copilot.stop"
    bl_label = "Stop"

    def execute(self, context):
        _finish("Stopped")
        return {'FINISHED'}


class AICOPILOT_PT_panel(bpy.types.Panel):
    bl_label = "AI Copilot"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "AI"

    def draw(self, context):
        layout = self.layout
        layout.scale_y = 1.4  # larger touch targets
        layout.operator(AICOPILOT_OT_key.bl_idname,
                        text="API key set" if _key else "Set API key")
        layout.prop(context.window_manager, "ai_copilot_prompt", text="")
        if _state["confirm"]:
            row = layout.row()
            row.operator(AICOPILOT_OT_confirm.bl_idname, text="Allow").approve = True
            row.operator(AICOPILOT_OT_confirm.bl_idname, text="Deny").approve = False
        if _state["session"]:
            layout.operator(AICOPILOT_OT_stop.bl_idname)
        else:
            layout.operator(AICOPILOT_OT_send.bl_idname)
        for line in _state["status"].splitlines()[:20]:
            for part in textwrap.wrap(line, 34):
                layout.label(text=part)


@persistent
def _on_load(*_args):
    if _state["session"]:
        _finish("Stopped: another file was opened")


CLASSES = (Preferences, AICOPILOT_OT_key, AICOPILOT_OT_send, AICOPILOT_OT_confirm,
           AICOPILOT_OT_stop, AICOPILOT_PT_panel)


def register():
    for cls in CLASSES:
        bpy.utils.register_class(cls)
    bpy.types.WindowManager.ai_copilot_prompt = bpy.props.StringProperty(name="Prompt")
    bpy.app.handlers.load_pre.append(_on_load)


def unregister():
    global _key
    _key = ""
    _finish("Ready")
    bpy.app.handlers.load_pre.remove(_on_load)
    del bpy.types.WindowManager.ai_copilot_prompt
    for cls in reversed(CLASSES):
        bpy.utils.unregister_class(cls)
