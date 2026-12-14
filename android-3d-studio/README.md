# Pocket 3D Animator

Mobile-first browser-based 3D character animation prototype, isolated from the Studio Claymation Blender pipeline.

## Features in this first build
- Touch-friendly Three.js viewport with orbit/pinch camera controls.
- Built-in clay character sample with editable rig controls.
- Import GLB/GLTF models and inspect bone hierarchy.
- Record and scrub rotation keyframes on a 24 FPS timeline.
- Export the current model as GLB.
- Installable PWA shell for Android Chrome; app shell is cached for offline launch after first visit.

## Run
```bash
cd android-3d-studio
npm install
npm run dev
``

## Android APK build\nThe repository workflow `.github/workflows/pocket-3d-animator-android.yml` builds a debug APK on GitHub Actions. Open Actions → **Pocket 3D Animator Android APK** → latest successful run → Artifacts → `pocket-3d-animator-android-apk`. This is an unsigned/debug build for testing, not a Play Store release.\n\n## Notes / limitations
- This is an early functional prototype, not a full DCC replacement.
- Imported GLTF animation clips can be displayed by the renderer only after the clip-selection UI is added; this build focuses on authoring rotation keys for selected bones.
- The sample character is a procedural preview rig, not a production-quality skinned clay asset.
- GLB export writes the current model and authored bone quaternion tracks. Validate export/import in a separate viewer before production use.
- Android install: publish the built web app on HTTPS, open it in Chrome, then use **Install app** / **Add to Home screen**. Native APK packaging is a separate follow-up step.
- Three.js modules load from jsDelivr; first load needs internet access.

## License note
The project is an independent prototype using Three.js under its upstream license. Roboticela Animator was inspected as a reference only; its source code is not copied into this folder.
