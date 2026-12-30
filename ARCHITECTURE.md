# Architecture

Base: Blender's official `android` branch (SDL3 GHOST, Vulkan, Gradle packaging,
`libblender.so` loaded by `BlenderActivity`). It is used unmodified.

    Panel (ui.py) -> agent.Session -> providers.Provider -> HTTPS API   (worker thread)
                          |
                    tools.validate -> executor (bpy/bmesh) -> undo push (main thread)

- Only listed tools can run; there is no arbitrary Python execution.
- Unknown arguments, wrong types and out-of-range values are rejected and reported to the model.
- Deletion needs Allow/Deny. Each tool batch is one undo step.
- Stop or opening another file discards late replies.
- Each Send is a new conversation; the model reads the scene with `get_scene_info`.
- HTTPS is required (localhost excepted) and redirects are refused so keys are not forwarded.

Planned: more tools (armatures, Geometry Nodes, image textures, render/export), then a touch
UI template ("mobile" mode) alongside the unchanged classic interface.
