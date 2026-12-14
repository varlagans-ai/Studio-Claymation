# Storyboard-first character and asset pipeline

This branch adds a separate asset bootstrap and Blender smoke test. It does not replace the legacy scene renderer.

## Starter assets
- Human: Quaternius Universal Base Characters (CC0 1.0), imported as glTF with binary and texture dependencies.
- Cat: Vuena free-low-poly-animals-cc0 sample (CC0 1.0), imported as GLB with rig and animation clips.
- Exact source URLs and license notes are written to assets/library/ASSET_SOURCES.md by the workflow.
- Starter meshes are placeholders for the final sculpted clay designs; the smoke preview is not the finished look.

## Run
Use GitHub Actions -> Storyboard Asset Smoke Test -> Run workflow. It downloads the two starter assets, validates that both rigs import and animation actions exist, renders one preview, then uploads the PNG and source/license notes.

## Storyboard contract
Create a JSON file based on storyboards/storyboard.example.json. Each shot has a stable ID, duration, location, camera instructions, character actions, dialogue and sound cues. The next stage will translate this declarative shot list into Blender scenes and animation tracks. Unknown asset IDs or animation names must fail validation rather than silently render incorrect content.

## Current limits
This is the first asset-ingestion stage, not yet a natural-language storyboard-to-video generator. Arbitrary stories still require scene/prop selection, animation retargeting, camera blocking, dialogue/audio generation, and render validation. Keep the existing renderer unchanged until this branch passes its smoke test.
