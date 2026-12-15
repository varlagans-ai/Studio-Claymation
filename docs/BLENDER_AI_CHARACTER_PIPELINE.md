# Studio Claymation — Blender character and animation pipeline

This repository vendors **blender-ai-character-skill** by [donk569](https://github.com/donk569/blender-ai-character-skill) under its MIT license. The upstream source is preserved under `vendor/blender-ai-character-skill/`; document local changes rather than silently editing upstream files.

## Current rendering paths

The integrated `blender/scene.py` workflow now supports:

- A built-in offline prototype hero matching the approved visual direction: young man, thick dark curls, expressive face, black hoodie.
- A built-in plump orange tabby companion.
- A small local action set for those prototypes, keyed over storyboard shot frame ranges.
- Explicit project-local GLB, glTF, FBX, OBJ, and BLEND model imports.
- Local generic auto-rigging for imported unrigged characters, with a fail-fast weight/rig validation report.
- Shot timing, per-shot camera framing, camera push-in/pull-out, and prototype visibility.

The default example uses only the built-in prototypes, so it does not require a third-party API key or a locally installed Blender application. GitHub Actions installs Blender and renders the preview.

## Built-in clip support

The hero accepts `idle_breathe`, `look_to_cat`, and `head_nod`.

The orange tabby accepts `cat_idle`, `cat_tail_sway`, `cat_blink`, and `cat_bounce`.

These are explicit blocking clips, not natural-language motion synthesis. The production-readiness gate rejects unknown prototype names and unsupported clip names. Missing prototype objects/animation targets fail the Blender run instead of being reported as successful.

## External model and rig path

The optional three.ws draft generator can create a GLB when a user supplies their own free-account API key. No provider key or external model is configured by default. Models can also be supplied manually using a repository-relative `model_path`.

On import:
1. Existing armatures and their hierarchy are preserved.
2. Unrigged character meshes are measured and assigned a generic body archetype.
3. The vendored pipeline fits a local FK skeleton and computes envelope weights.
4. A failed or incomplete rig-weight check stops the import.
5. Imported actions can be bound by exact action name using storyboard `animation_clip` values.

Generic auto-rigging does not guarantee production-quality deformation for every generated mesh. Inspect front, side, back, and three-quarter poses before using a new character in a finished video. The bundled tabby is a compact stylized scene prototype, not yet a final articulated quadruped rig.

The current renderer includes one built-in miniature-studio environment. The storyboard location string is metadata and does not generate a different set. Any other location is rejected by the production-readiness gate until a corresponding environment asset or builder has been implemented. Props likewise need explicit, non-empty renderable model geometry.

## CI and validation

The `Render Claymation` workflow runs the Python test suite, Blender model-import smoke test, local auto-rig smoke test, built-in prototype-animation smoke test, and a storyboard-driven preview. A full MP4 can be requested through `workflow_dispatch` only after the production-readiness gate passes.

The separate `Storyboard Asset Smoke Test` workflow remains an asset-source/import regression test. It does not replace visual review of the default clay prototype.

## Remaining work

This is not arbitrary natural-language text-to-video. Natural-language storyboard understanding, automatic environment/prop generation, advanced acting, full-body motion retargeting, facial performance/lip sync, dialogue/audio generation, and final artistic inspection remain future stages.
