# SPDX-License-Identifier: GPL-3.0-or-later
"""AI Copilot: natural-language control of the Blender scene."""
import importlib

bl_info = {"name": "AI Copilot", "version": (0, 2, 0), "blender": (5, 0, 0),
           "location": "3D Viewport > Sidebar > AI", "category": "3D View"}

try:
    import bpy
except ImportError:  # lets the pure-Python modules be unit tested outside Blender
    bpy = None

if bpy is not None:
    for _name in ("tools", "providers", "chat", "keys", "agent", "executor", "ui"):
        importlib.import_module("." + _name, __package__)

    def register():
        from . import ui
        ui.register()

    def unregister():
        from . import ui
        ui.unregister()
