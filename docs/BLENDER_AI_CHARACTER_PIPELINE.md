# Studio Claymation — Blender AI Character Pipeline

This repository vendors **blender-ai-character-skill** by [donk569](https://github.com/donk569/blender-ai-character-skill) under its MIT license. The upstream source is preserved under `vendor/blender-ai-character-skill/`; do not edit upstream files in place without documenting the local patch.

## Why this is being added

The previous procedural scene built the human and cat from primitive shapes. That approach is not suitable for the requested organic, detailed 3D claymation look. This pipeline provides reusable Blender tools for importing real meshes, measuring body proportions, fitting skeletons, skinning, and validating animation.

## Important: what is and is not ready

- The rigging, skinning, gait, grounding, and animation-validation scripts are included.
- Stage 1 supports an existing GLB/FBX model or a pluggable image-to-3D backend.
- **No image-to-3D provider, API key, or finished character model is configured in this repository yet.** The upstream WorkBuddy token route is specific to that host and is not available automatically in GitHub Actions.
- Therefore this integration does not claim to generate a finished character by itself, and it does not replace the current render workflow yet.

## Character-specific plan

1. **Human hero:** use a three-view reference sheet matching the approved design (young man, thick dark curly hair, expressive face, black hoodie). Generate/import a proper 3D mesh, then inspect front/side/back/three-quarter renders.
2. **Orange tabby cat:** use a separate quadruped mesh. The upstream notes explicitly warn that its generic quadruped skeleton can be misplaced on long-bodied animals; create and validate cat-specific bone coordinates rather than trusting the default template.
3. **Rigging:** validate bone placement and deformation poses before animation. Hoodie layers may stretch with envelope weights and may need heat/manual weight cleanup.
4. **Animation:** only after both models pass visual and deformation checks, create motion and run the included frame-by-frame checks.

## CI / GitHub Actions

The existing `.github/workflows/render.yml` and `blender/scene_v3.py` are intentionally left unchanged. This branch is an isolated integration so the previous working render path is preserved. Do not run a full animation render until the actual model assets and backend are configured and a still-frame preview is approved.

## Upstream

- Repository: https://github.com/donk569/blender-ai-character-skill
- License: MIT (see `LICENSE`)
- Vendored source: `vendor/blender-ai-character-skill/`
