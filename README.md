# Studio Claymation

A phone-friendly, GitHub Actions-powered Blender storyboard renderer for developing **3D claymation videos** from structured storyboards. It is an extensible production prototype, not yet an unrestricted text-to-video generator.

## Project goal

- Provide a storyboard contract for different stories, casts, props, camera plans, and emotional tones.
- Use a handcrafted 3D plasticine / stop-motion visual language.
- Support portrait 9:16, landscape 16:9, square 1:1, and 4:5 output.
- Render through Blender in GitHub Actions, so a local PC is not required.

A production can define its own cast and props, but each external character/prop needs an actual model file and each external character action needs a matching animation clip. The built-in sample currently covers one hero, one orange tabby, and one miniature-studio environment.

## Storyboard data layer

- Example input: `storyboard/example.json`
- Validator and timeline compiler: `tools/storyboard_engine.py`
- Automated tests: `tests/test_storyboard_engine.py`
- Reusable asset manifest compiler: `tools/asset_manifest.py`
- Blender exports `output/asset_manifest.json` with stable character/prop IDs, location records, per-shot usage, and action descriptions; the preview artifact includes this manifest.

The data layer validates shot descriptions, character IDs and descriptions, locations, props, actions, frame rates, aspect ratios, and compiles sequential frame ranges. Blender now reads this storyboard to set the overall duration, output aspect ratio, frame rate, and per-shot camera framing / push-in or pull-out keyframes.

## Rendering

The default storyboard is a free, offline demonstration using two bundled scene prototypes:
- `hero`: the young man with thick dark curls and a black hoodie.
- `orange_tabby`: the chubby orange striped cat.

Their visual assets are constructed locally in `blender/scene.py`. The supported built-in motion clips are `idle_breathe`, `look_to_cat`, `head_nod`, `cat_idle`, `cat_tail_sway`, `cat_blink`, and `cat_bounce`. Storyboard shot ranges drive prototype visibility, character keyframes, and camera framing. No external API key is needed for this sample.

The built-in action clips are deliberately bounded blocking performances. Arbitrary natural-language action descriptions are **not** automatically converted into arbitrary acting; use one of the supported `animation_clip` names, or supply a model with a matching animation action. The cat prototype is a compact stylized scene model, not yet a production quadruped mesh with a fully articulated rig.

**Environment limitation:** the current scene generator only builds the bundled warm miniature studio. Location text is storyboard metadata, not an automatic environment generator. The production gate rejects other location descriptions until matching environment assets/builders are added. Props likewise need real model files; an empty object is not accepted as a prop.

Run the automated Python tests locally with:

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

GitHub Actions runs the Python tests, Blender auto-rig smoke test, built-in prototype animation smoke test, and a rendered preview on pushes to the development branch. A full MP4 can be requested from the `Render Claymation` workflow after the production-readiness gate passes.

The automated full-demo workflow uses a **fast preview render profile** (50% internal resolution and 4 EEVEE samples) and upscales the H.264 delivery file to the storyboard's target dimensions. For the default portrait sample, the encoded file is 540×960 at 24 fps, while the source frames are rendered at 270×480. This is useful for checking timing, framing, and motion, but it is not native-resolution final-quality rendering. The output includes `render_profile.json` and `video_probe.json` so the actual render and encoded video can be inspected. Set `STUDIO_RENDER_PERCENTAGE=100` and `STUDIO_RENDER_SAMPLES=16` for a higher-detail run when runner time allows.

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

Supported formats are GLB, glTF, FBX, OBJ, and BLEND. Paths must remain inside the repository, and the referenced file must exist. Blender imports explicitly assigned models, applies the transform, reuses a stable ID across shots, and writes `output/model_import_report.json`. Imported mesh materials are converted to a procedural tactile-clay finish while preserving their base colors; original image textures are intentionally replaced by the clay surface. When a storyboard character model is imported, the old prototype character is hidden for the render. This is model **import**, not automatic text-to-3D generation; a model file must be supplied first.


## Optional free text-to-3D draft generation

The repository includes `tools/threews_generator.py`, an optional client for the three.ws free draft-generation lane. It creates one subject as a GLB and can be run without a local Blender installation:

```bash
export THREE_WS_API_KEY="your-free-account-api-key"
python3 tools/threews_generator.py \
  --prompt "a small hand-sculpted clay parcel box, rounded edges" \
  --output assets/generated/parcel_box.glb
```

A free three.ws account and API key (or OAuth connection) are required for generation; this is not a paid API subscription, but it is not anonymous. The standard free tier returns a textured GLB; `draft` and `high` are optional quality tiers. Usage is rate-limited to 4 generations per minute and 30 per hour per account according to the current documentation. Never commit the API key; keep it in an environment variable or GitHub Actions secret.

After generating a model, reference its repository-relative path from the matching storyboard character/prop using `model_path`. The Blender importer then checks the file, loads it, and locally auto-rigs unrigged humanoid meshes. Auto-rigging does not create acting: the model still needs a matching animation clip in its file and the storyboard must bind that clip by name.


### Local free auto-rig

A generated or supplied static character GLB does not need a separate cloud auto-rig service. During Blender import, unrigged character meshes are measured, classified by body shape, fitted with a generic FK skeleton, and skinned locally using the vendored Blender character pipeline. Existing armatures and their mesh-parent relationships are preserved. The pipeline reports bone count, weighting method, and unweighted vertices; a failed rig check stops the character import instead of silently producing an unanimated asset.

This local stage does not create acting by itself for arbitrary imported characters. Imported models must contain a matching animation action, or a future retargeting/motion stage must provide one. The bundled `hero` and `orange_tabby` prototypes instead use the local action clips listed above.

## Production-readiness gate

The GitHub Actions push preview is still labelled a **prototype preview**. A full MP4 is allowed only when each character uses either a supported built-in prototype or a valid repository model file, each prop has a valid model file, and each action binds a compatible `animation_clip`. The gate rejects unknown prototype names, unsupported built-in clips, missing models, and unsafe file paths. It cannot prove artistic quality; every new model/animation still needs visual inspection. The optional three.ws generation step runs only when manually requested and requires the user's own free-account key; no key is embedded in the repository.
