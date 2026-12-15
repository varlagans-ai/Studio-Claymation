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

The story timeline is now consumed by `blender/story_scene.py`. The first story-driven renderer:
- Instantiates every character in the episode registry (not a fixed pair).
- Shows only the characters assigned to each shot.
- Uses shot duration and scene order to set the actual frame ranges.
- Uses scene location text, camera framing notes, and dialogue to build timed visual elements.
- Adds basic movement cues from action descriptions (walking/approaching and looking/turning).

Run the full pipeline locally (with Blender installed):

```bash
python3 -m studio.timeline stories/episode_001.json --output output/story_timeline.json
STUDIO_PREVIEW=0 blender --background --factory-startup --python blender/story_scene.py
ffmpeg -y -framerate 24 -i output/frame_%04d.png -c:v libx264 -pix_fmt yuv420p output/studio_claymation.mp4
```

GitHub Actions now uses this story renderer for both preview and manually requested full renders. Dispatch the workflow with `mode=full` to render the episode MP4.

**Current limitations:** this is the first connected story-rendering pass, not a finished film studio yet. Character models are generated from reusable procedural clay primitives; only Raka gets the recognizable dark curly-hair/black-hoodie treatment and cats get a cat-shaped model. Dialogue is currently shown as subtitles, not spoken audio. Action text drives a small set of basic movement cues; complex acting, facial expressions, lip sync, voice generation, detailed location-specific sets, and polished per-character asset rigs remain future work. The older `scene.py` and `scene_v3.py` remain visual prototypes.
