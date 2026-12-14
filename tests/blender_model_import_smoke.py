"""Blender-only smoke test for storyboard .blend model import."""
import bpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from blender.scene import import_storyboard_models

output = ROOT / "output"
output.mkdir(exist_ok=True)
model_path = output / "model_import_smoke.blend"

bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0))
source_cube = bpy.context.object
source_cube.name = "Smoke Test Model"
bpy.data.libraries.write(str(model_path), {source_cube})
bpy.data.objects.remove(source_cube, do_unlink=True)

storyboard = {
    "shots": [{
        "characters": [{
            "id": "smoke_character",
            "description": "Temporary Blender import test character",
            "model_path": "output/model_import_smoke.blend",
            "transform": {
                "location": [1, 2, 3],
                "rotation_degrees": [0, 90, 0],
                "scale": [2, 2, 2]
            }
        }],
        "props": []
    }]
}
report = import_storyboard_models(storyboard, ROOT)
assert len(report) == 1, report
assert report[0]["id"] == "smoke_character", report
assert report[0]["object_count"] >= 1, report
anchor = bpy.data.objects.get("Storyboard character smoke_character")
assert anchor is not None, "Model anchor was not created"
assert tuple(round(v, 3) for v in anchor.location) == (1.0, 2.0, 3.0)
assert tuple(round(v, 3) for v in anchor.scale) == (2.0, 2.0, 2.0)
print("BLENDER_MODEL_IMPORT_SMOKE_OK", report)
model_path.unlink(missing_ok=True)
