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

The data layer validates shot descriptions, character IDs and descriptions, locations, props, actions, frame rates, aspect ratios, and compiles sequential frame ranges.

## Rendering

The current Blender scene in `blender/scene.py` is still a prototype scene, not yet a fully storyboard-driven character/prop generator. The storyboard compiler is the first tested foundation; connecting every storyboard field to reusable Blender character, prop, environment, rig, camera, and animation builders remains active work.

Run the automated storyboard tests locally with:

```bash
python3 -m unittest discover -s tests -p 'test_*.py' -v
```

GitHub Actions runs the same tests before the Blender render.
