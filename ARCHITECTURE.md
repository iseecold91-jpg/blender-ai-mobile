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
- The last 6 exchanges are remembered (dropped when provider or model changes, or a file is opened).
- Each request carries a short scene summary. A failed or stopped request is not remembered.
- Model lists are read from the provider; a model that is no longer listed is not called.
- HTTP 429 with a wait of 60 s or less is retried, at most 3 times.
- HTTPS is required (localhost excepted) and redirects are refused so keys are not forwarded.

`providers.py` handles Gemini, OpenRouter, Groq and custom servers through the OpenAI
chat format, and Anthropic through its Messages API.

Planned: more tools (armatures, Geometry Nodes, image textures, render/export), then a touch
UI template ("mobile" mode) alongside the unchanged classic interface.
