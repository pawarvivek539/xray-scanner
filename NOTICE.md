# Third-party notices

## Bone meshes (`assets/bones.glb`)

The skull, cervical spine and hand bone meshes are derived from **BodyParts3D**:

> BodyParts3D, © The Database Center for Life Science licensed under CC Attribution 4.0 International.

- Source: https://dbarchive.biosciencedbc.jp/en/bodyparts3d/
- License: https://creativecommons.org/licenses/by/4.0/

Changes made: selected bones were decimated, re-posed into tracking frames, merged into one glTF file,
and the mandible was rotated to a closed bite (`tools/bake.py`). The teeth are not part of BodyParts3D;
they are generated procedurally by the same script. The derived `assets/bones.glb` is shared under CC BY 4.0.

## Runtime libraries (loaded from CDN, not vendored)

- [three.js](https://github.com/mrdoob/three.js) — MIT License
- [MediaPipe Tasks Vision](https://github.com/google-ai-edge/mediapipe) and its hand / face landmarker models — Apache License 2.0
