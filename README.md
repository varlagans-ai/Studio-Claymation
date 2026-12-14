# Studio Claymation

A phone-friendly, GitHub Actions-powered Blender project for producing **general-purpose 3D claymation videos** from story ideas and storyboards.

## Project goal

- Accept different stories, casts, props, locations, and emotional tones.
- Use a handcrafted 3D plasticine / stop-motion visual language.
- Support portrait 9:16, landscape 16:9, square 1:1, and 4:5 output.
- Render through Blender in GitHub Actions, so a local PC is not required.

No animal, character, or single story is mandatory. Each production should define only the characters, props, and environments required by its storyboard.

## Storyboard data layer

- Example input: `storyboard/example.json`
- Validator and timeline compiler: `tools/storyboard_engine.py`
- Automated tests: `tests/test_storyboard_engine.py`
- Reusable asset manifest compiler: `tools/asset_manifest.py`
- Blender exports `output/asset_manifest.json` with stable character/prop IDs, location records, per-shot usage, and action descriptions; the preview artifact includes this manifest.

The data layer validates shot descriptions, character IDs and descriptions, locations, props, actions, frame rates, aspect ratios, and compiles sequential frame ranges. Blender now reads this storyboard to set the overall duration, output aspect ratio, frame rate, and per-shot camera framing / push-in or pull-out keyframes.

## Rendering

The current Blender scene in `blender/scene.py` is still a prototype scene, not yet a fully storyboard-driven character/prop generator. The storyboard camera/timeline connection is an early integration step only. Character descriptions, props, locations, and action text are not yet converted into generated 3D assets or rigged performances; reusable character, prop, environment, rig, and action builders remain active work.

Run the automated storyboard tests locally with:

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

GitHub Actions runs the same tests before the Blender render.


## Optional external 3D model files

A storyboard character or prop can reference a model file already stored inside the repository:

```json
{
  "id": "courier_01",
  "description": "Delivery courier in an orange jacket",
  "model_path": "assets/models/courier.glb",
  "transform": {
    "location": [0, 0, 0],
    "rotation_degrees": [0, 0, 0],
    "scale": [1, 1, 1]
  }
}
```

Supported formats are GLB, glTF, FBX, OBJ, and BLEND. Paths must remain inside the repository, and the referenced file must exist. Blender imports explicitly assigned models, applies the transform, reuses a stable ID across shots, and writes `output/model_import_report.json`. When a storyboard character model is imported, the old prototype character is hidden for the render. This is model **import**, not automatic text-to-3D generation; a model file must be supplied first.
