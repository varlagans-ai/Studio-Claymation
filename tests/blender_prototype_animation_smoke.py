"""End-to-end smoke test for the built-in clay hero and tabby actions."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

import bpy
from blender.scene import main

main()

scene = bpy.context.scene
assert scene.render.fps == 24, scene.render.fps
assert scene.frame_start == 1, scene.frame_start
assert scene.frame_end == 192, scene.frame_end

expected = {
    "Unified sculpted hoodie body": "hero breathing",
    "Hero head pivot": "hero head motion",
    "Curled tabby tail": "tabby tail motion",
}
for name, label in expected.items():
    obj = bpy.data.objects.get(name)
    assert obj is not None, f"Missing prototype object for {label}: {name}"
    assert obj.animation_data is not None, f"No animation data for {label}"
    assert obj.animation_data.action is not None, f"No action keys for {label}"

head_pivot = bpy.data.objects.get("Hero head pivot")
assert head_pivot is not None, "Shared head pivot is missing"
for part_name in ("Single tapered sculpted face", "Eye white", "Unified dark clay hair cap"):
    part = bpy.data.objects.get(part_name)
    assert part is not None and part.parent == head_pivot, (
        f"{part_name} must follow the animated head pivot"
    )

eyes = [obj for obj in bpy.context.scene.objects if obj.name.startswith("Cat eye")]
assert len(eyes) == 2, f"Expected two cat eyes, got {len(eyes)}"
eye_base_z = [eye.scale.z for eye in eyes]
assert all(eye.animation_data and eye.animation_data.action for eye in eyes), (
    "Cat blink keys were not generated for both eyes"
)

report_path = ROOT / "output" / "animation_clip_report.json"
report = json.loads(report_path.read_text(encoding="utf-8"))
assert len(report) == 6, report
clips = {(item["character_id"], item["clip"]) for item in report}
assert ("clay_hero", "idle_breathe") in clips, clips
assert ("clay_hero", "look_to_cat") in clips, clips
assert ("clay_hero", "head_nod") in clips, clips
assert ("orange_tabby", "cat_idle") in clips, clips
assert ("orange_tabby", "cat_tail_sway") in clips, clips
assert ("orange_tabby", "cat_blink") in clips, clips

profile = json.loads(
    (ROOT / "output" / "render_profile.json").read_text(encoding="utf-8")
)
assert profile["purpose"] == "full_frame_sequence", profile
assert profile["output_width"] == 540 and profile["output_height"] == 960, profile
assert profile["render_percentage"] == 100, profile
assert profile["effective_width"] == 540 and profile["effective_height"] == 960, profile
assert profile["frame_count"] == 192, profile

model_report = json.loads(
    (ROOT / "output" / "model_import_report.json").read_text(encoding="utf-8")
)
assert {item["prototype"] for item in model_report} == {"hero", "orange_tabby"}, model_report

# Validate that the look-to-cat action reaches its target and the next
# shot keeps the same yaw instead of snapping the face back to camera.
scene.frame_set(109)
look_yaw = head_pivot.rotation_euler.z
assert look_yaw > 0.48, f"Hero did not turn clearly toward the cat: {look_yaw}"
scene.frame_set(144)
yaw_before_cut = head_pivot.rotation_euler.z
scene.frame_set(145)
yaw_after_cut = head_pivot.rotation_euler.z
assert abs(yaw_after_cut - yaw_before_cut) < 1e-4, (
    f"Head yaw snapped at the shot boundary: {yaw_before_cut} -> {yaw_after_cut}"
)

# Verify that the third shot contains an actual nod and a cat blink.
scene.frame_set(169)
assert abs(head_pivot.rotation_euler.x - (-0.20)) < 1e-4, (
    f"Head nod keyframe missing at shot 3 midpoint: {head_pivot.rotation_euler.x}"
)
assert head_pivot.rotation_euler.z > 0.48, (
    f"Head nod lost the direction of the prior look-to-cat action: {head_pivot.rotation_euler.z}"
)
assert all(
    abs(eye.scale.z / base_z - 0.10) < 1e-3
    for eye, base_z in zip(eyes, eye_base_z)
), "Cat blink does not close both eyes at the action midpoint"

# The tail's animated local location must move during shot 2 and return at the cut.
tail = bpy.data.objects.get("Curled tabby tail")
scene.frame_set(109)
tail_mid = tail.location.x
scene.frame_set(144)
tail_end = tail.location.x
scene.frame_set(145)
tail_next = tail.location.x
assert abs(tail_mid) > 0.02, f"Tail sway did not move: {tail_mid}"
assert abs(tail_end - tail_next) < 1e-4, (
    f"Tail popped at the shot boundary: {tail_end} -> {tail_next}"
)

scene.frame_set(scene.frame_start)

print("BLENDER_PROTOTYPE_ANIMATION_SMOKE_OK", {
    "frames": scene.frame_end,
    "fps": scene.render.fps,
    "prototype_actions": len(report),
    "cat_eyes": len(eyes),
})
