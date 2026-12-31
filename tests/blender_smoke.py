# Run inside real Blender: blender -b --factory-startup --python-exit-code 1 -P tests/blender_smoke.py
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "addon"))
import ai_copilot
from ai_copilot import executor, tools

ai_copilot.register()


def run(tool, /, **args):
    tools.validate(tool, args)
    return executor.execute(tool, args)


for shape in ("cube", "uv_sphere", "cylinder", "cone", "plane"):
    obj = bpy.data.objects[run("add_primitive", shape=shape)["name"]]
    assert obj.data.polygons and obj.data.uv_layers, shape
name = run("add_primitive", shape="cube", name="hero", location=[0, 0, 1])["name"]
run("transform_object", name=name, scale=[2, 2, 2])
run("set_material", object_name=name, color=[1, 0, 0], emission_strength=2)
for kind in ("subdivision", "bevel", "mirror", "solidify"):
    run("add_modifier", object_name=name, kind=kind, amount=1)
run("add_light", kind="AREA", location=[3, -3, 5], look_at=[0, 0, 0])
run("add_camera", location=[7, -7, 5], look_at=[0, 0, 0])
run("set_keyframes", name=name, property="rotation_degrees",
    keys=[{"frame": 1, "value": [0, 0, 0]}, {"frame": 24, "value": [0, 0, 90]}])
run("set_frame_range", start=1, end=24)
for engine in ("BLENDER_EEVEE", "CYCLES"):
    run("set_render_settings", engine=engine, samples=4, resolution_x=64, resolution_y=64)
assert run("get_scene_info")["total_objects"] >= 8
bpy.context.scene.frame_set(24)
assert abs(bpy.data.objects[name].rotation_euler.z - 1.5708) < 0.01
run("delete_object", name=name)
assert name not in bpy.data.objects
ai_copilot.unregister()
print("SMOKE TEST PASSED")

ai_copilot.register()
made = run("create_mesh", name="tri", vertices=[[0, 0, 0], [1, 0, 0], [0, 1, 0]], faces=[[0, 1, 2]])
assert made["faces"] == 1
twin = run("duplicate_object", name=made["name"], new_name="tri2", location=[2, 0, 0])["name"]
run("set_parent", child=twin, parent=made["name"])
assert abs(bpy.data.objects[twin].matrix_world.translation.x - 2) < 1e-4
try:
    run("set_parent", child=made["name"], parent=twin)
    raise SystemExit("loop not rejected")
except tools.ToolError:
    pass
before = (len(bpy.data.objects), len(bpy.data.meshes), len(bpy.data.materials))
executor.self_test()
assert before == (len(bpy.data.objects), len(bpy.data.meshes), len(bpy.data.materials))
ai_copilot.unregister()
print("NEW TOOLS TEST PASSED")
