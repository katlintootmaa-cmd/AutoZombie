"""Bounded local evidence for skipped Golden Zombie targets."""

from datetime import datetime, timezone
import json
from pathlib import Path
from uuid import uuid4

from PIL import Image


MARCH_LINE_RADIUS = 180  # Match the area inspected by map_march_line_toward.
MAX_SAMPLES = 120
REPEATED_SCAN_FRAMES = 12


class HuntDiagnostics:
    def __init__(self, log_dir: Path, limit: int = MAX_SAMPLES):
        self.folder = log_dir / "hunt-diagnostics"
        self.limit = limit
        self.samples = set()
        self.recent_scan = {}
        self.scan_samples = 0

    def record(self, reason: str, image: Image.Image, point: tuple[int, int], *,
               frame: int, detail_image: Image.Image | None = None, **details) -> None:
        """Save an unmarked map crop and its position, with optional clock evidence."""
        x, y = map(int, point)
        sample = (frame, x, y, reason)
        if (len(self.samples) >= self.limit or sample in self.samples
                or not (0 <= x < image.width and 0 <= y < image.height)):
            return
        if details.get("stage") == "scan":
            # Keep repeated observations from consuming the space for later dispatch evidence.
            position = (reason, x // 16, y // 16)
            if (self.scan_samples >= max(1, self.limit // 2)
                    or frame - self.recent_scan.get(position, -REPEATED_SCAN_FRAMES) < REPEATED_SCAN_FRAMES):
                return
            self.recent_scan[position] = frame
            self.scan_samples += 1
        self.samples.add(sample)
        radius = MARCH_LINE_RADIUS
        bounds = (max(0, x - radius), max(0, y - radius), min(image.width, x + radius), min(image.height, y + radius))
        crop = image.crop(bounds).convert("RGB")
        filename = f"{frame:06d}-{uuid4().hex[:12]}.png"
        row = {
            **details,
            "time": datetime.now(timezone.utc).isoformat(),
            "event": "hunt_skip",
            "reason": reason,
            "frame": frame,
            "point": [x, y],
            "crop": filename,
            "crop_box": bounds,
            "crop_point": [x - bounds[0], y - bounds[1]],
        }
        if detail_image is not None:
            detail = detail_image.convert("RGB")
            detail.thumbnail((2 * radius, 80))
            combined = Image.new("RGB", (max(crop.width, detail.width), crop.height + detail.height))
            combined.paste(crop)
            combined.paste(detail, (0, crop.height))
            row["detail_box"] = (0, crop.height, detail.width, combined.height)
            crop = combined

        # An unavailable diagnostic file must not interrupt the hunt.
        try:
            self.folder.mkdir(parents=True, exist_ok=True)
            crop.save(self.folder / filename)
            with (self.folder / "events.jsonl").open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")
        except OSError:
            return
