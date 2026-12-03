"""Check docs/art/*.svg against the cue contract of the film (docs/src/ART.md).

    python docs/src/check_art.py            # exits 1 and lists every fault
"""
from __future__ import annotations

import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
ART = HERE.parent / "art"
FX = {"fade", "rise", "pop", "draw", "slide-left", "slide-right", "pass"}
SVG = "{http://www.w3.org/2000/svg}"
XLINK = "{http://www.w3.org/1999/xlink}"


def main() -> int:
    script = json.loads((HERE / "script.json").read_text())
    faults = []
    for scene in script["scenes"]:
        path = ART / f"{scene['id']}.svg"
        name = path.name
        if not path.exists():
            faults.append(f"{name}: missing")
            continue
        text = path.read_text()
        try:
            root = ET.fromstring(text)
        except ET.ParseError as error:
            faults.append(f"{name}: not XML: {error}")
            continue
        if root.tag != SVG + "svg" or root.get("viewBox") != "0 0 1920 1080":
            faults.append(f"{name}: root must be <svg viewBox=\"0 0 1920 1080\"> in the SVG namespace")
        count = len(scene["sentences"])
        sounds = {s["after"]["sound"] for s in scene["sentences"] if s.get("after")}
        seen = set()
        for element in root.iter():
            tag = element.tag.replace(SVG, "")
            if tag in {"script", "foreignObject", "animate", "animateTransform", "animateMotion", "set", "image"}:
                faults.append(f"{name}: <{tag}> is not allowed")
            for attr in ("href", XLINK + "href"):
                if element.get(attr) and not element.get(attr).startswith("#"):
                    faults.append(f"{name}: external reference {element.get(attr)!r}")
            for attr in ("data-cue", "data-until"):
                value = element.get(attr)
                if value is not None and not (value.isdigit() and int(value) < count):
                    faults.append(f"{name}: {attr}={value!r} but the scene has sentences 0..{count - 1}")
            if element.get("data-fx") and element.get("data-fx") not in FX:
                faults.append(f"{name}: data-fx={element.get('data-fx')!r} is not one of {sorted(FX)}")
            sound = element.get("data-sound")
            if sound:
                seen.add(sound)
                if sound not in sounds:
                    faults.append(f"{name}: data-sound={sound!r} but this scene's sounds are {sorted(sounds)}")
                if element.get("data-n") is not None and not element.get("data-n").isdigit():
                    faults.append(f"{name}: data-n={element.get('data-n')!r} is not a number")
        for sound in sorted(sounds - seen):
            faults.append(f"{name}: no element carries data-sound={sound!r}")
        if re.search(r"@keyframes|animation\s*:|transition\s*:|@import|url\(\s*['\"]?https?:", text):
            faults.append(f"{name}: CSS animation, transition, @import or remote url() is not allowed")
    for fault in faults:
        print(fault)
    print(f"{len(script['scenes'])} scenes, {len(faults)} faults")
    return 1 if faults else 0


if __name__ == "__main__":
    sys.exit(main())
