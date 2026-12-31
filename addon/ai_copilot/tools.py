# SPDX-License-Identifier: GPL-3.0-or-later
"""Tool definitions and strict argument validation. No bpy imports here."""
import math

NAME = {"type": "string", "maxLength": 63, "minLength": 1}
VEC3 = {"type": "array", "items": {"type": "number", "minimum": -1e5, "maximum": 1e5},
        "minItems": 3, "maxItems": 3}
COLOR = {"type": "array", "items": {"type": "number", "minimum": 0, "maximum": 1},
         "minItems": 3, "maxItems": 3}
UNIT = {"type": "number", "minimum": 0, "maximum": 1}
FRAME = {"type": "integer", "minimum": 0, "maximum": 100000}


def _tool(name, description, props=None, required=()):
    return {"name": name, "description": description,
            "schema": {"type": "object", "properties": props or {},
                       "required": list(required), "additionalProperties": False}}


TOOLS = [
    _tool("get_scene_info", "List objects, transforms, materials, frame range and render settings. "
          "Call this before editing objects that already exist."),
    _tool("add_primitive", "Add a mesh primitive about 2 units across. Returns the real object name.",
          {"shape": {"type": "string", "enum": ["cube", "uv_sphere", "cylinder", "cone", "plane"]},
           "name": NAME, "location": VEC3, "rotation_degrees": VEC3, "scale": VEC3}, ["shape"]),
    _tool("transform_object", "Set absolute location, rotation or scale of an object.",
          {"name": NAME, "location": VEC3, "rotation_degrees": VEC3, "scale": VEC3}, ["name"]),
    _tool("create_mesh", "Model a custom mesh from vertices and faces (lists of vertex indices, "
          "counter-clockwise seen from outside).",
          {"name": NAME,
           "vertices": {"type": "array", "items": VEC3, "minItems": 3, "maxItems": 2000},
           "faces": {"type": "array", "minItems": 1, "maxItems": 2000,
                     "items": {"type": "array", "minItems": 3, "maxItems": 32,
                               "items": {"type": "integer", "minimum": 0, "maximum": 1999}}},
           "location": VEC3}, ["name", "vertices", "faces"]),
    _tool("duplicate_object", "Copy an object, optionally moving the copy.",
          {"name": NAME, "new_name": NAME, "location": VEC3}, ["name"]),
    _tool("set_parent", "Make one object follow another, so parts animate together.",
          {"child": NAME, "parent": NAME}, ["child", "parent"]),
    _tool("delete_object", "Delete an object. The user must approve.", {"name": NAME}, ["name"]),
    _tool("set_material", "Create a new Principled BSDF material and put it in the object's first slot.",
          {"object_name": NAME, "color": COLOR, "metallic": UNIT, "roughness": UNIT,
           "emission_strength": {"type": "number", "minimum": 0, "maximum": 1000}},
          ["object_name", "color"]),
    _tool("add_modifier", "Add a modifier to a mesh object.",
          {"object_name": NAME,
           "kind": {"type": "string", "enum": ["subdivision", "bevel", "mirror", "solidify"]},
           "amount": {"type": "number", "minimum": 0, "maximum": 6,
                      "description": "Subdivision level, bevel width or solidify thickness"}},
          ["object_name", "kind"]),
    _tool("add_light", "Add a light, optionally aimed at a point.",
          {"kind": {"type": "string", "enum": ["POINT", "SUN", "SPOT", "AREA"]},
           "location": VEC3, "energy": {"type": "number", "minimum": 0, "maximum": 1e6},
           "color": COLOR, "look_at": VEC3}, ["kind", "location"]),
    _tool("add_camera", "Add a camera aimed at a point and make it the scene camera.",
          {"location": VEC3, "look_at": VEC3,
           "focal_length": {"type": "number", "minimum": 1, "maximum": 500}},
          ["location", "look_at"]),
    _tool("set_keyframes", "Animate an object's location, rotation_degrees or scale.",
          {"name": NAME,
           "property": {"type": "string", "enum": ["location", "rotation_degrees", "scale"]},
           "keys": {"type": "array", "minItems": 1, "maxItems": 100,
                    "items": {"type": "object", "properties": {"frame": FRAME, "value": VEC3},
                              "required": ["frame", "value"], "additionalProperties": False}}},
          ["name", "property", "keys"]),
    _tool("set_frame_range", "Set the animation start and end frames.",
          {"start": FRAME, "end": FRAME}, ["start", "end"]),
    _tool("set_render_settings", "Configure rendering. Does not start a render.",
          {"engine": {"type": "string", "enum": ["BLENDER_EEVEE", "CYCLES"]},
           "resolution_x": {"type": "integer", "minimum": 16, "maximum": 4096},
           "resolution_y": {"type": "integer", "minimum": 16, "maximum": 4096},
           "samples": {"type": "integer", "minimum": 1, "maximum": 512}}),
]
BY_NAME = {t["name"]: t for t in TOOLS}
NEEDS_CONFIRMATION = frozenset({"delete_object"})


class ToolError(Exception):
    pass


def _check(value, schema, path):
    kind = schema["type"]
    if kind == "object":
        if not isinstance(value, dict):
            raise ToolError(f"{path}: expected an object")
        unknown = set(value) - set(schema["properties"])
        if unknown:
            raise ToolError(f"{path}: unknown argument(s) {sorted(unknown)}")
        missing = [k for k in schema.get("required", []) if k not in value]
        if missing:
            raise ToolError(f"{path}: missing {missing}")
        for key, item in value.items():
            _check(item, schema["properties"][key], f"{path}.{key}")
        return
    if kind == "array":
        if not isinstance(value, list):
            raise ToolError(f"{path}: expected an array")
        if not schema["minItems"] <= len(value) <= schema["maxItems"]:
            raise ToolError(f"{path}: wrong number of items")
        for i, item in enumerate(value):
            _check(item, schema["items"], f"{path}[{i}]")
        return
    if kind == "string":
        if not isinstance(value, str):
            raise ToolError(f"{path}: expected a string")
        if not schema.get("minLength", 0) <= len(value) <= schema.get("maxLength", 10**6):
            raise ToolError(f"{path}: bad length")
    else:
        ok = (int,) if kind == "integer" else (int, float)
        if isinstance(value, bool) or not isinstance(value, ok):
            raise ToolError(f"{path}: expected {kind}")
        if isinstance(value, float) and not math.isfinite(value):
            raise ToolError(f"{path}: not finite")
        if not schema.get("minimum", -math.inf) <= value <= schema.get("maximum", math.inf):
            raise ToolError(f"{path}: out of range")
    if "enum" in schema and value not in schema["enum"]:
        raise ToolError(f"{path}: must be one of {schema['enum']}")


def validate(name, args):
    if name not in BY_NAME:
        raise ToolError(f"unknown tool {name!r}")
    _check(args, BY_NAME[name]["schema"], name)
