# Studio Claymation

A phone-friendly, GitHub Actions-powered Blender claymation production project.

## Production direction

Build story-led claymation films and continuing episodes, not a fixed two-character demo. The project is designed around reusable character identities, scenes, shots, dialogue, and locations. An episode may contain any number of registered characters and scenes.

Visual direction:
- Cinematic handmade plasticine textures and warm lighting.
- Stable character identity across shots (face, hair, body proportions, clothing, and markings).
- Portrait 9:16 animation output by default.
- Reusable story and episode structure.

## Story pipeline foundation

Episode manifests are JSON files under `stories/`. They define:
- Project and episode metadata.
- A reusable character registry with stable IDs and visual profiles.
- Ordered scenes with locations and summaries.
- Shots with duration, camera direction, participating character IDs, actions, and dialogue.
- Dialogue speaker references that must resolve to a registered character present in that shot.

Validate a manifest locally:

```bash
python3 studio/story.py stories/episode_001.json
```

Run the validator tests:

```bash
python3 -m unittest discover -s tests -v
```

The sample `stories/episode_001.json` is a structural example with three characters. Add more character objects and reference their IDs in any number of shots; there is no hard-coded two-character limit.

## Rendering

The current Blender scene scripts are visual prototypes. GitHub Actions runs Blender headlessly and packages preview or full-render output. The story manifest validator and unit tests run before rendering so invalid character references or dialogue fail early.

**Current limitation:** the manifest is not yet connected to Blender scene generation. The existing Blender scripts still build their own hard-coded demo scene. The next integration step is to make scene, character, shot, and dialogue data drive actual asset instantiation, animation, audio, and final rendering.
