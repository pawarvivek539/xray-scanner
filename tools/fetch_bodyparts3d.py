#!/usr/bin/env python3
"""Download the BodyParts3D OBJ archive and extract the skull and right-hand bones.

Usage: python3 tools/fetch_bodyparts3d.py <work_dir>

Writes <work_dir>/objs/*.obj and <work_dir>/map.json (concept name -> element file id),
which tools/bake.py turns into assets/bones.glb and assets/rig.json.

BodyParts3D, (c) The Database Center for Life Science, licensed under CC BY 4.0.
https://dbarchive.biosciencedbc.jp/en/bodyparts3d/
"""
import collections
import concurrent.futures as cf
import json
import os
import ssl
import sys
import urllib.request
import zipfile

try:  # some Python builds ship without a CA bundle
    import certifi
    _CTX = ssl.create_default_context(cafile=certifi.where())
except ImportError:
    _CTX = ssl.create_default_context()
urllib.request.install_opener(urllib.request.build_opener(urllib.request.HTTPSHandler(context=_CTX)))

BASE = "https://dbarchive.biosciencedbc.jp/data/bodyparts3d/LATEST/"
ZIP = "partof_BP3D_4.0_obj_99.zip"
PARTS = "partof_element_parts.txt"

SKULL = ["frontal bone", "occipital bone", "sphenoid bone", "ethmoid", "right temporal bone", "left temporal bone",
         "right parietal bone", "left parietal bone", "right zygomatic bone", "left zygomatic bone", "right maxilla",
         "left maxilla", "right nasal bone", "left nasal bone", "right lacrimal bone", "left lacrimal bone",
         "right palatine bone", "left palatine bone", "right inferior nasal concha", "left inferior nasal concha",
         "vomer", "mandible", "atlas", "axis", "third cervical vertebra", "fourth cervical vertebra",
         "fifth cervical vertebra", "sixth cervical vertebra", "seventh cervical vertebra"]
HAND = ["right radius", "right ulna", "right scaphoid", "right lunate", "right triquetral", "right pisiform",
        "right trapezium", "right trapezoid", "right capitate", "right hamate"]
HAND += [f"right {n} metacarpal bone" for n in ["first", "second", "third", "fourth", "fifth"]]
for finger in ["thumb", "index finger", "middle finger", "ring finger", "little finger"]:
    for seg in ["proximal", "middle", "distal"]:
        if not (finger == "thumb" and seg == "middle"):
            HAND.append(f"{seg} phalanx of right {finger}")


def fetch_range(url, start, end):
    req = urllib.request.Request(url, headers={"Range": f"bytes={start}-{end}"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return r.read()


def download(url, path, chunks=32):
    """The server is slow per connection, so fetch the archive in parallel byte ranges."""
    with urllib.request.urlopen(urllib.request.Request(url, method="HEAD")) as r:
        size = int(r.headers["Content-Length"])
    step = -(-size // chunks)
    ranges = [(i, min(i + step, size) - 1) for i in range(0, size, step)]
    with cf.ThreadPoolExecutor(chunks) as ex:
        parts = list(ex.map(lambda r: fetch_range(url, *r), ranges))
    with open(path, "wb") as f:
        for p in parts:
            f.write(p)


def main():
    work = sys.argv[1] if len(sys.argv) > 1 else "bp3d"
    os.makedirs(f"{work}/objs", exist_ok=True)
    zpath = f"{work}/{ZIP}"
    if not os.path.exists(zpath):
        print("downloading", ZIP, "(~65 MB)")
        download(BASE + ZIP, zpath)
    elements = collections.defaultdict(list)
    with urllib.request.urlopen(BASE + PARTS) as r:
        for line in r.read().decode().splitlines():
            cols = line.split("\t")
            if len(cols) >= 3:
                elements[cols[1]].append(cols[2])
    z = zipfile.ZipFile(zpath)
    out = {"skull": {}, "hand": {}}
    for group, names in (("skull", SKULL), ("hand", HAND)):
        for name in names:
            fj = elements[name][0]
            with open(f"{work}/objs/{fj}.obj", "wb") as f:
                f.write(z.read(f"partof_BP3D_4.0_obj_99/{fj}.obj"))
            out[group][name] = fj
    json.dump(out, open(f"{work}/map.json", "w"), indent=1)
    print("extracted", sum(len(v) for v in out.values()), "bones to", f"{work}/objs")


if __name__ == "__main__":
    main()
