"""Read-only comparison with selected squads in the recorded demonstration.

This evaluates visible selection frames, not confirmed attacks or full gameplay.
"""

import argparse
from collections import Counter
import json
from pathlib import Path

from PIL import Image

from .hunter import choose_attack_squad
from .rally_join import march_at_most, read_march_digits, squad_bar


def evaluate(folder: Path) -> dict:
    labels = json.loads((folder / "analysis.json").read_text(encoding="utf-8"))
    frames = []
    for name, screen, *_ in labels:
        if screen != "squad":
            continue
        with Image.open(folder / name) as image:
            squads = squad_bar(image)
            selected = [s for s in squads if s["selected"]]
            # Compare steady-state chaining, with all four squads already used.
            action, chosen = choose_attack_squad(image, last_used=dict.fromkeys(range(1, 5), 0), fill_unused=True)
            digits = read_march_digits(image)
            seconds = (int("".join(digits[:2])) * 3600 + int("".join(digits[2:4])) * 60
                       + int("".join(digits[4:]))) if digits and all(d is not None for d in digits) else None
            frames.append({"file": name, "selected_slot": selected[0]["slot"] if len(selected) == 1 else None,
                "selected_state": selected[0]["state"] if len(selected) == 1 else "unknown",
                "predicted_action": action, "predicted_slot": chosen["slot"] if chosen else None,
                "matches_visible_selection": len(selected) == 1 and action == "march" and chosen["slot"] == selected[0]["slot"],
                "march_seconds": seconds, "clock_within_40_seconds": march_at_most(digits, 40)})
    clocks = [f["march_seconds"] for f in frames if f["march_seconds"] is not None]
    return {"source": str(folder), "screenshots": len(list(folder.glob("*.png"))),
        "selection_frames": len(frames), "matching_selection_frames": sum(f["matches_visible_selection"] for f in frames),
        "abstained_frames": sum(f["predicted_action"] == "wait" for f in frames),
        "different_selection_frames": sum(f["predicted_action"] == "select" for f in frames),
        "selected_states": dict(Counter(f["selected_state"] for f in frames)),
        "readable_clocks": len(clocks), "march_seconds_min": min(clocks) if clocks else None,
        "march_seconds_max": max(clocks) if clocks else None,
        "limitations": "Comparison of visible selections only; no click log, independent holdout, or live-game validation.",
        "frames": frames}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = evaluate(args.folder)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "frames"}))
