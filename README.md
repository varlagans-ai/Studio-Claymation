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

After generating a model, reference its repository-relative path from the matching storyboard character/prop using `model_path`. The existing Blender importer then loads it. A generated humanoid remains static until a separate rigging/animation stage is implemented.


### Optional free humanoid auto-rig

A static humanoid GLB can be sent through the free three.ws Studio `rig_mesh` tool:

```bash
export THREE_WS_API_KEY="your-free-account-api-key"
python3 tools/threews_rig.py \
  --glb-url "https://three.ws/cdn/source-character.glb" \
  --output assets/generated/character_rigged.glb
```

The rig client uses the `/api/mcp-studio` JSON-RPC endpoint with the same free-account API key (`THREE_WS_API_KEY`) and downloads the returned rigged GLB. The input must be a reachable HTTPS GLB containing a roughly humanoid figure (head, torso, two arms and two legs). This operation adds a skeleton and skin weights; it does not create acting, facial performance, or motion by itself. The resulting file can be imported through the existing storyboard `model_path` support. Validate the rig and inspect the mesh before using it in a production render.


## Production-readiness gate

The GitHub Actions push preview is explicitly a **prototype preview**. It is not proof that storyboard assets or acting have been generated. Full MP4 rendering is fail-closed: every character/prop must reference a valid repository model file, and every storyboard action must bind an `animation_clip`. Until the model-generation and rig/action compiler stages are connected and visually validated, the full render is intentionally blocked rather than exporting a misleading static/prototype video. The optional three.ws generation step runs only when manually requested; its Cloudflare 403 response is not swallowed.
