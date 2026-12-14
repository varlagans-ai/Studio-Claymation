#!/usr/bin/env python3
"""Fetch pinned, openly licensed starter assets without GitHub API directory listings."""
import json
import pathlib
import urllib.parse
import urllib.request

ROOT = pathlib.Path("assets/library")
ROOT.mkdir(parents=True, exist_ok=True)
HEADERS = {"User-Agent": "Studio-Claymation-Asset-Bootstrap"}

def get(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as response:
        return response.read()

def raw_url(owner, repo, branch, path):
    return "https://raw.githubusercontent.com/%s/%s/%s/%s" % (
        owner, repo, branch, urllib.parse.quote(path, safe="/")
    )

def save(url, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = get(url)
    if not data:
        raise RuntimeError("Empty download: " + url)
    path.write_bytes(data)
    print("Downloaded %s (%d bytes)" % (path, len(data)))

human_owner = "NafisRayan"
human_repo = "Animate-Rigged-Humanoid-No-Blender"
human_branch = "main"
human_folder = "Universal Base Characters[Standard]/Universal Base Characters[Standard]/Base Characters/Godot - UE"
gltf_name = "Superhero_Male_FullBody.gltf"
gltf_path = human_folder + "/" + gltf_name
gltf_url = raw_url(human_owner, human_repo, human_branch, gltf_path)
gltf_bytes = get(gltf_url)
if not gltf_bytes:
    raise RuntimeError("Empty human glTF: " + gltf_url)
(ROOT / "human" / gltf_name).parent.mkdir(parents=True, exist_ok=True)
(ROOT / "human" / gltf_name).write_bytes(gltf_bytes)
print("Downloaded %s (%d bytes)" % (ROOT / "human" / gltf_name, len(gltf_bytes)))
gltf = json.loads(gltf_bytes.decode("utf-8"))

for item in gltf.get("buffers", []) + gltf.get("images", []):
    uri = item.get("uri")
    if not uri or uri.startswith("data:"):
        continue
    filename = pathlib.PurePosixPath(urllib.parse.unquote(uri)).name
    source_path = human_folder + "/" + urllib.parse.unquote(uri)
    url = raw_url(human_owner, human_repo, human_branch, source_path)
    try:
        save(url, ROOT / "human" / filename)
    except Exception:
        # Some mirrored glTFs retain a _png suffix that is absent from the source filename.
        if "_png." not in filename:
            raise
        corrected = filename.replace("_png.", ".")
        corrected_path = human_folder + "/" + str(pathlib.PurePosixPath(urllib.parse.unquote(uri)).with_name(corrected))
        save(raw_url(human_owner, human_repo, human_branch, corrected_path), ROOT / "human" / filename)

(ROOT / "ASSET_SOURCES.md").write_text(
    "# Asset sources and licenses\n\n"
    "- Human base: Quaternius Universal Base Characters, CC0 1.0. Original pack: https://quaternius.com/packs/universalbasecharacters ; glTF mirror: https://github.com/NafisRayan/Animate-Rigged-Humanoid-No-Blender\n"
    "These are starter assets, not the final clay character designs. Check source licenses again before distributing a release.\n",
    encoding="utf-8",
)
cat_url = "https://raw.githubusercontent.com/Vuena/free-low-poly-animals-cc0/main/GLB/animal_cat.glb"
cat_path = ROOT / "cat" / "animal_cat.glb"
cat_path.parent.mkdir(parents=True, exist_ok=True)
cat_bytes = get(cat_url)
if not cat_bytes:
    raise RuntimeError("Empty cat GLB: " + cat_url)
cat_path.write_bytes(cat_bytes)
print("Downloaded %s (%d bytes)" % (cat_path, len(cat_bytes)))

(ROOT / "ASSET_SOURCES.md").write_text(
    "# Asset sources and licenses\\n\\n"
    "- Human base: Quaternius Universal Base Characters, CC0 1.0. Original pack: https://quaternius.com/packs/universalbasecharacters ; glTF mirror: https://github.com/NafisRayan/Animate-Rigged-Humanoid-No-Blender\\n"
    "- Cat starter: Vuena Free Low Poly Animals, CC0 1.0: https://github.com/Vuena/free-low-poly-animals-cc0 (GLB/animal_cat.glb).\\n"
    "These are starter assets, not the final clay character designs. Check source licenses again before distributing a release.\\n",
    encoding="utf-8",
)
print("Asset bootstrap complete.")
