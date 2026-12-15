# Storyboard-first character and asset pipeline

The integrated renderer now supports two paths:

1. **Built-in offline prototypes** for the approved clay hero and orange tabby. This path needs no cloud API key and is the default sample in `storyboard/example.json`.
2. **Explicit external model assets** supplied as project-local GLB, glTF, FBX, OBJ, or BLEND files. These are imported, given a tactile clay material treatment, and locally auto-rigged when they do not already contain an armature.

## Built-in sample

Character records may set one of these exact values:

- `prototype: "hero"`
- `prototype: "orange_tabby"`

Do not set both `prototype` and `model_path` on the same character. The production gate rejects unknown prototype names.

Supported motion clips:

| Prototype | Clip names |
|---|---|
| `hero` | `idle_breathe`, `look_to_cat`, `head_nod` |
| `orange_tabby` | `cat_idle`, `cat_tail_sway`, `cat_blink`, `cat_bounce` |

Every shot action must include a supported `animation_clip`. The clip is keyframed over that shot's compiled frame range. Text in the `description` field is for meaning and documentation; it is not interpreted as an animation generator.

## External model assets

A character or prop can specify a project-relative `model_path`. Supported formats are GLB, glTF, FBX, OBJ, and BLEND. Paths must stay inside the repository and files must exist. The importer keeps model hierarchy intact, applies a procedural tactile-clay finish, and writes `output/model_import_report.json`. For an unrigged character, the local generic rig is validated before import succeeds.

An imported character action must refer to a real animation action included in its model file. A missing clip, missing armature, or invalid model fails the render rather than silently producing a static actor.

## CI checks

GitHub Actions validates the storyboard engine and production gate, imports a test model, tests the local auto-rig, runs the built-in hero/tabby action smoke test, and renders a preview. A full MP4 run is exposed through the `Render Claymation` workflow's `workflow_dispatch` mode after the readiness gate passes.

## Current limitations

This is not yet an arbitrary natural-language text-to-video system. The built-in motion library is intentionally small. External models require actual model files and compatible animation actions; props still require explicit model files. Automatic story interpretation, advanced acting, full-body retargeting, lip sync, dialogue/audio generation, and artistic review remain separate stages.

The current renderer builds only one environment: the warm miniature studio used by the default sample. A shot's `location` string is indexed as metadata but does not create a new room, landscape, or set. The production gate rejects any other location until a real environment asset or builder is added. Props also require actual model files with renderable geometry; empty objects are not accepted.

The default prototype is intended for workflow validation and short demonstrations, not as a final replacement for a fully sculpted and rig-tested hero and quadruped cat asset.
