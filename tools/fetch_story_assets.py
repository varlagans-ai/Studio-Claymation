#!/usr/bin/env python3
"""Fetch pinned, openly licensed starter assets for Studio Claymation CI."""
import json, pathlib, urllib.request, urllib.parse
ROOT = pathlib.Path("assets/library")
ROOT.mkdir(parents=True, exist_ok=True)
HEADERS = {"User-Agent": "Studio-Claymation-Asset-Bootstrap"}
def get(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=60) as r: return r.read()
def save(url, path):
    path.parent.mkdir(parents=True, exist_ok=True)
    data = get(url)
    if not data: raise RuntimeError("Empty download: " + url)
    path.write_bytes(data)
    print("Downloaded %s (%d bytes)" % (path, len(data)))
base = "https://api.github.com/repos/NafisRayan/Animate-Rigged-Humanoid-No-Blender/contents/"
folder = "Universal Base Characters[Standard]/Universal Base Characters[Standard]/Base Characters/Godot - UE"
listing = json.loads(get(base + urllib.parse.quote(folder, safe="/") + "?ref=main"))
male = next(x for x in listing if x["name"] == "Superhero_Male_FullBody.gltf")
male_json = json.loads(get(male["download_url"]))
save(male["download_url"], ROOT / "human" / male["name"])
for item in male_json.get("buffers", []) + male_json.get("images", []):
    uri = item.get("uri")
    if not uri or uri.startswith("data:"): continue
    filename = pathlib.PurePosixPath(uri).name
    asset = next((x for x in listing if x["name"] == filename), None)
    # Quaternius glTF references some textures as *_png.png although the file is *.png.
    if asset is None and "_png." in filename:
        corrected = filename.replace("_png.", ".")
        asset = next((x for x in listing if x["name"] == corrected), None)
    if asset is None: raise RuntimeError("Missing referenced human asset: " + uri)
    save(asset["download_url"], ROOT / "human" / filename)
save("https://raw.githubusercontent.com/Vuena/free-low-poly-animals-cc0/main/GLB/animal_cat.glb",
     ROOT / "cat" / "animal_cat.glb")
save("https://raw.githubusercontent.com/Vuena/free-low-poly-animals-cc0/main/LICENSE",
     ROOT / "cat" / "LICENSE")
(ROOT / "ASSET_SOURCES.md").write_text(
    "# Asset sources and licenses\n\n"
    "- Human base: Quaternius Universal Base Characters, CC0 1.0. Original pack: https://quaternius.com/packs/universalbasecharacters ; glTF mirror: https://github.com/NafisRayan/Animate-Rigged-Humanoid-No-Blender\n"
    "- Cat: Vuena free-low-poly-animals-cc0, CC0 1.0. Source: https://github.com/Vuena/free-low-poly-animals-cc0\n\n"
    "These are starter assets, not the final clay character designs. Check source licenses again before distributing a release.\n",
    encoding="utf-8")
print("Asset bootstrap complete.")
