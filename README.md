# Studio Claymation

A story-first Blender claymation production project, rendered in GitHub Actions.

## Production goals

Create continuing claymation stories with an extensible cast—not a fixed two-character demo. Episodes are assembled from reusable character identities, locations, scenes, shots, actions, camera notes, and dialogue.

Visual direction:
- Handmade plasticine surfaces, rounded expressive faces, and warm cinematic lighting.
- Stable character identity across episodes and shots.
- Portrait 9:16 output at 24 fps by default.
- Multiple characters can enter or leave the story from shot to shot.

## Story and character data

Episode manifests live in \`stories/\`. The reusable design registry lives in \`characters/registry.json\`.

The episode manifest defines:
- Project and episode details, including a logline and theme.
- The characters used in the episode.
- Ordered scenes and locations.
- Shots with duration, camera direction, character participation, action descriptions, and dialogue.

The character registry is the canonical source for each character's name and visual profile. The validator checks that an episode does not silently change a character's locked identity. New characters can be added by registering them in the library and then referencing them in an episode.

Validate the sample episode:

\`\`\`bash
python3 studio/story.py stories/episode_001.json --character-library characters/registry.json
python3 -m unittest discover -s tests -v
\`\`\`

Compile the story into an ordered frame timeline:

\`\`\`bash
python3 -m studio.timeline stories/episode_001.json --output output/story_timeline.json
\`\`\`

## Blender renderer

\`blender/story_scene.py\` reads the compiled timeline and builds the scene from story data. It currently:
- Creates every registered character in the episode, with per-shot visibility.
- Uses the story's shot durations to create continuous frame ranges.
- Creates different human and cat clay models; Raka has his black hoodie and dark curly-hair silhouette, Sari has blue overalls, Mimi is an orange tabby, and Kiko is a smaller grey kitten.
- Builds small sets based on the described location (garden, gate, fence, pots, plants, and basic indoor props).
- Uses shot camera notes for wide and close-up framing, with push-in camera movement.
- Adds basic movement cues from action text.
- Displays location labels and timed dialogue subtitles.

Run a preview locally (Blender required):

\`\`\`bash
python3 -m studio.timeline stories/episode_001.json --output output/story_timeline.json
STUDIO_PREVIEW=1 blender --background --factory-startup --python blender/story_scene.py
python3 -m studio.render_check --mode preview --timeline output/story_timeline.json --output-dir output
\`\`\`

Render the complete image sequence and create an MP4:

\`\`\`bash
STUDIO_PREVIEW=0 blender --background --factory-startup --python blender/story_scene.py
ffmpeg -y -framerate 24 -start_number 1 -i output/frame_%04d.png -frames:v 288 \
  -c:v libx264 -pix_fmt yuv420p -movflags +faststart output/studio_claymation.mp4
python3 -m studio.render_check --mode full --timeline output/story_timeline.json \
  --output-dir output --video output/studio_claymation.mp4
\`\`\`

GitHub Actions validates the manifest and character registry, runs all tests, validates the constructed Blender scene, renders a preview for every shot, and renders a full MP4 on pushes to the feature branch. A manual workflow dispatch can also request a preview or full render.

## Current boundaries

This is a connected story-rendering foundation, not yet a finished character-animation studio. Character models are still procedural Blender geometry rather than fully rigged, reusable sculpt assets. Action text currently drives a limited set of body movement cues; detailed acting, rich facial-expression rigs, lip sync, spoken character voices, sound design, and fully bespoke sets for arbitrary locations still need development. Dialogue is currently shown as timed subtitles. The older \`blender/scene.py\` and \`blender/scene_v3.py\` remain visual prototypes.
