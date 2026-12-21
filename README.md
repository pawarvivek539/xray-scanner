# X-Ray Scanner

**Turn your webcam into an X-ray scanner.** Pinch the air to open a scan window, move your hand or face into it, and see a glowing 3D skeleton that follows you in real time, with every bone labelled.

**[▶ Try it live](https://pawarvivek539.github.io/xray-scanner/)**, or open [the demo](https://pawarvivek539.github.io/xray-scanner/?demo) if you have no camera.

<p align="center">
  <img src="docs/scan.gif" alt="Live webcam X-ray scan of a skull and a hand" width="600">
</p>

![Demo mode: labelled skull and hand skeletons in two scan windows](docs/demo.png)

## Features

- **Real anatomy, not primitives:** 30 skull and neck parts and 29 hand and forearm bones, from the BodyParts3D anatomical database.
- **Live 3D tracking:** each finger bone follows your joints, and the skull follows your head's yaw, pitch and roll. The jaw opens when you open your mouth.
- **Gesture scan windows:** pinch your thumb and index finger, drag, and release to open a window (up to 4). The bones show only inside the windows.
- **Bone labels:** each bone gets a leader line and its name, such as frontal bone, mandible, scaphoid or each phalanx. Switch between *Key*, *All* and *Off*.
- **HUD readouts:** scan target, head yaw, pitch and roll, jaw opening, camera distance and window size.
- **One-click recording:** captures the full composite (camera, X-ray and HUD) to MP4 or WebM.
- **Private by design:** tracking runs on your device in the browser. No video leaves your machine.

## Quick start

The page is a single static `index.html`. It needs a local web server, because browsers only allow the webcam on `https://` or `localhost`.

```bash
git clone https://github.com/pawarvivek539/xray-scanner.git
cd xray-scanner
python3 -m http.server 8000
# open http://localhost:8000 and allow camera access
```

There is no build step, no npm install and no API key. It works best in a Chromium browser (Chrome or Edge) with a GPU.

## Controls

| Action | How |
| --- | --- |
| Open a scan window | Pinch thumb and index, drag, release (or drag with the mouse on an empty area) |
| Move a window | Drag it |
| Delete a window | Double-click it |
| Cycle labels Key / All / Off | **Labels** button or `L` |
| Show or hide face and hand trackers | **Trackers** button |
| Resize the skull to fit your face | **Fit −** / **Fit +**, or `[` / `]` |
| Clear all windows | **Clear windows** or `C` |
| Record a clip | **● Rec** or `R` (press again to stop and download) |

URL options: `?demo` runs with synthetic tracking (no camera). `?labels=2` starts with all labels on.

## How it works

```
webcam ──► MediaPipe Hand Landmarker (21 pts × 2 hands) ──┐
       └─► MediaPipe Face Landmarker (478 pts) ───────────┤
                                                          ▼
              per-bone 3D frames built from landmarks (orthonormal basis + scale)
                                                          ▼
     three.js orthographic scene ─► scissor-rendered per scan window ─► Fresnel X-ray shader
                                                          ▼
                    2D HUD canvas: brackets, rulers, readouts, labels, trackers
```

- **Hands:** each finger bone is baked so that its own axis is +Y, with the proximal joint at the origin. At runtime, every bone is stretched between two hand landmarks and twisted to match the palm plane. The carpals, radius and ulna ride on a wrist frame built from landmarks 0, 5, 9 and 17. The same maths mirrors the right-hand mesh for a left hand.
- **Skull:** the skull is placed by an eye-line and forehead-to-chin basis, anchored at the nasion (landmark 168) and scaled by face width. The mandible pivots about the condyle axis, driven by the gap between the lips.
- **Look:** an additive, double-sided Fresnel shader (bright rims, faint cores) plus a CSS glow gives the layered radiograph feel.

## Rebuilding the bone meshes

`assets/bones.glb` and `assets/rig.json` are committed, so you only need this to change the bone set or the mesh density. You need Python 3 and [Blender](https://www.blender.org/) 4.x or later.

```bash
python3 tools/fetch_bodyparts3d.py bp3d          # downloads ~65 MB, extracts 58 bones
blender -b -P tools/bake.py -- bp3d/objs bp3d/map.json assets
```

`bake.py` decimates each bone and re-poses it into its tracking frame. It also closes the jaw, generates teeth (BodyParts3D has none) and writes the rig data that the page reads.

## Project layout

```
index.html                  the whole app (HTML + CSS + JS module)
assets/bones.glb            baked bone meshes (≈108k triangles, 2.4 MB)
assets/rig.json             bone lengths, joint offsets, jaw pivot
tools/fetch_bodyparts3d.py  download and extract source meshes
tools/bake.py               Blender script: decimate, rig, teeth, export
docs/                       README media
```

## Credits and license

- Code: [MIT](LICENSE).
- Bone meshes: derived from **BodyParts3D**, © The Database Center for Life Science, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). See [NOTICE.md](NOTICE.md).
- Tracking by [MediaPipe](https://github.com/google-ai-edge/mediapipe) (Apache 2.0). Rendering by [three.js](https://threejs.org/) (MIT).

This is a visual effect for fun and learning. It is not a medical or diagnostic tool.
