# SPDX-License-Identifier: GPL-3.0-or-later
"""Applies validated tool calls to the real scene. Main thread only."""
from math import degrees, radians

import bmesh
import bpy
from mathutils import Vector

from .tools import ToolError


def _get(name):
    obj = bpy.context.scene.objects.get(name)
    if obj is None:
        raise ToolError(f"no object named {name!r}")
    return obj


def _link(name, data):
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    return obj


def _transform(obj, args):
    if "location" in args:
        obj.location = args["location"]
    if "rotation_degrees" in args:
        obj.rotation_mode = 'XYZ'
        obj.rotation_euler = [radians(v) for v in args["rotation_degrees"]]
    if "scale" in args:
        obj.scale = args["scale"]


def _aim(obj, target):
    direction = Vector(target) - obj.location
    if direction.length > 1e-6:
        obj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()


def get_scene_info(args):
    scene = bpy.context.scene
    objects = [{
        "name": o.name, "type": o.type,
        "location": [round(v, 3) for v in o.location],
        "rotation_degrees": [round(degrees(v), 1) for v in o.rotation_euler],
        "scale": [round(v, 3) for v in o.scale],
        "parent": o.parent.name if o.parent else None,
        "materials": [s.material.name for s in o.material_slots if s.material],
    } for o in list(scene.objects)[:200]]
    active = bpy.context.view_layer.objects.active
    return {"active": active.name if active else None,
            "selected": [o.name for o in scene.objects if o.select_get()][:50],
            "current_frame": scene.frame_current,
            "objects": objects, "total_objects": len(scene.objects),
            "frame_range": [scene.frame_start, scene.frame_end],
            "engine": scene.render.engine}


def add_primitive(args):
    shape = args["shape"]
    name = args.get("name", shape)
    mesh = bpy.data.meshes.new(name)
    bm = bmesh.new()
    try:
        bm.loops.layers.uv.new("UVMap")
        if shape == "cube":
            bmesh.ops.create_cube(bm, size=2.0, calc_uvs=True)
        elif shape == "uv_sphere":
            bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=1.0, calc_uvs=True)
        elif shape == "plane":
            bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=1.0, calc_uvs=True)
        else:
            bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=1.0, depth=2.0,
                                  radius2=1.0 if shape == "cylinder" else 0.0, calc_uvs=True)
        bm.to_mesh(mesh)
    finally:
        bm.free()
    obj = _link(name, mesh)
    _transform(obj, args)
    return {"name": obj.name}


def create_mesh(args):
    vertices, faces = args["vertices"], args["faces"]
    for face in faces:
        if max(face) >= len(vertices) or len(set(face)) != len(face):
            raise ToolError(f"bad face {face}")
    mesh = bpy.data.meshes.new(args["name"])
    mesh.from_pydata(vertices, [], faces)
    mesh.validate()
    mesh.update()
    obj = _link(args["name"], mesh)
    _transform(obj, args)
    return {"name": obj.name, "vertices": len(mesh.vertices), "faces": len(mesh.polygons)}


def duplicate_object(args):
    source = _get(args["name"])
    obj = source.copy()
    if source.data:
        obj.data = source.data.copy()
    if "new_name" in args:
        obj.name = args["new_name"]
    bpy.context.collection.objects.link(obj)
    _transform(obj, args)
    return {"name": obj.name}


def set_parent(args):
    child, parent = _get(args["child"]), _get(args["parent"])
    node = parent
    while node:
        if node == child:
            raise ToolError("that would create a parenting loop")
        node = node.parent
    bpy.context.view_layer.update()
    child.parent = parent
    child.matrix_parent_inverse = parent.matrix_world.inverted()
    return {"child": child.name, "parent": parent.name}


def transform_object(args):
    obj = _get(args["name"])
    _transform(obj, args)
    return {"name": obj.name}


def delete_object(args):
    obj = _get(args["name"])
    bpy.data.objects.remove(obj, do_unlink=True)
    return {"deleted": args["name"]}


def set_material(args):
    obj = _get(args["object_name"])
    if not hasattr(obj.data, "materials"):
        raise ToolError(f"{obj.type} objects cannot have materials")
    mat = bpy.data.materials.new(obj.name + " material")
    if mat.node_tree is None:
        mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    color = (*args["color"], 1.0)
    bsdf.inputs["Base Color"].default_value = color
    mat.diffuse_color = color
    for arg, socket in (("metallic", "Metallic"), ("roughness", "Roughness")):
        if arg in args:
            bsdf.inputs[socket].default_value = args[arg]
    if "emission_strength" in args:
        bsdf.inputs["Emission Color"].default_value = color
        bsdf.inputs["Emission Strength"].default_value = args["emission_strength"]
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)
    return {"material": mat.name}


def add_modifier(args):
    obj = _get(args["object_name"])
    if obj.type != 'MESH':
        raise ToolError("modifiers need a mesh object")
    kind, amount = args["kind"], args.get("amount")
    mod_type = {"subdivision": 'SUBSURF', "bevel": 'BEVEL',
                "mirror": 'MIRROR', "solidify": 'SOLIDIFY'}[kind]
    mod = obj.modifiers.new(kind.title(), mod_type)
    if amount is not None:
        if kind == "subdivision":
            mod.levels = mod.render_levels = min(int(amount), 4)  # memory limit on mobile
        elif kind == "bevel":
            mod.width = amount
        elif kind == "solidify":
            mod.thickness = amount
    return {"modifier": mod.name}


def add_light(args):
    light = bpy.data.lights.new("AI light", args["kind"])
    if "energy" in args:
        light.energy = args["energy"]
    if "color" in args:
        light.color = args["color"]
    obj = _link("AI light", light)
    obj.location = args["location"]
    if "look_at" in args:
        _aim(obj, args["look_at"])
    return {"name": obj.name}


def add_camera(args):
    cam = bpy.data.cameras.new("AI camera")
    if "focal_length" in args:
        cam.lens = args["focal_length"]
    obj = _link("AI camera", cam)
    obj.location = args["location"]
    _aim(obj, args["look_at"])
    bpy.context.scene.camera = obj
    return {"name": obj.name}


def set_keyframes(args):
    obj = _get(args["name"])
    prop = args["property"]
    path = "rotation_euler" if prop == "rotation_degrees" else prop
    if prop == "rotation_degrees":
        obj.rotation_mode = 'XYZ'
    for key in args["keys"]:
        value = key["value"]
        setattr(obj, path, [radians(v) for v in value] if prop == "rotation_degrees" else value)
        obj.keyframe_insert(data_path=path, frame=key["frame"])
    return {"name": obj.name, "keys": len(args["keys"])}


def set_frame_range(args):
    if args["end"] < args["start"]:
        raise ToolError("end is before start")
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = args["start"], args["end"]
    return {"frame_range": [scene.frame_start, scene.frame_end]}


def set_render_settings(args):
    scene = bpy.context.scene
    if "engine" in args:
        scene.render.engine = args["engine"]
    for key in ("resolution_x", "resolution_y"):
        if key in args:
            setattr(scene.render, key, args[key])
    if "samples" in args:
        if scene.render.engine == 'CYCLES':
            scene.cycles.samples = args["samples"]
        else:
            scene.eevee.taa_render_samples = args["samples"]
    return {"engine": scene.render.engine}


HANDLERS = {f.__name__: f for f in (
    get_scene_info, add_primitive, create_mesh, duplicate_object, set_parent, transform_object, delete_object, set_material,
    add_modifier, add_light, add_camera, set_keyframes, set_frame_range, set_render_settings)}


def scene_context(limit=40):
    info = get_scene_info({})
    info["objects"] = info["objects"][:limit]
    return info


def self_test():
    """Checks the Blender side alone, without any AI. Leaves the scene as it was."""
    made = execute("add_primitive", {"shape": "cube", "name": "copilot_self_test"})["name"]
    try:
        execute("set_material", {"object_name": made, "color": [1, 0, 0]})
        execute("transform_object", {"name": made, "location": [0, 0, 3]})
        assert abs(bpy.data.objects[made].location.z - 3) < 1e-4, "transform had no effect"
    finally:
        obj = bpy.data.objects[made]
        mesh, mats = obj.data, [m for m in obj.data.materials if m]
        bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(mesh)
        for mat in mats:
            bpy.data.materials.remove(mat)


def execute(name, args):
    if bpy.context.mode != 'OBJECT':
        raise ToolError("Blender is not in Object Mode; ask the user to switch")
    result = HANDLERS[name](args)
    bpy.context.view_layer.update()
    return result
