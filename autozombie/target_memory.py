"""Remember attempted targets across camera movement using map landmarks.

Feature-poor scenes cannot clear a reservation. Richly observed disjoint map
areas can be searched without clearing reservations in the previous area.
Ambiguous alignments exclude targets near every plausible projection.
"""

from dataclasses import dataclass
from pathlib import Path
import time

import cv2
import numpy as np
from PIL import Image


@dataclass
class Scene:
    points: np.ndarray
    descriptors: np.ndarray | None


def describe(image: Image.Image) -> Scene:
    gray = np.asarray(image.convert("L"))
    mask = np.zeros(gray.shape, np.uint8)
    mask[300:940, 140:590] = 255
    mask[230:620, :300] = 0  # exclude march queue, sidebars and lower HUD
    # Identical zombie sprites are repeated across the world. They are targets,
    # not unique map landmarks, so exclude them from the camera registration.
    from .hunter import map_golden_targets
    for x, y in map_golden_targets(np.asarray(image.convert("RGB"))):
        mask[max(0, y - 85):y + 85, max(0, x - 85):x + 85] = 0
    keypoints, descriptors = cv2.ORB_create(
        nfeatures=1800, edgeThreshold=15, fastThreshold=12).detectAndCompute(gray, mask)
    return Scene(np.float32([p.pt for p in keypoints]).reshape(-1, 2), descriptors)


def map_landmarks(scene: Scene) -> Scene:
    """Also remove HUD features from reservations saved by previous versions."""
    p = scene.points
    keep = ((p[:, 0] >= 140) & (p[:, 0] < 590) & (p[:, 1] >= 300) & (p[:, 1] < 940)
            & ~((p[:, 0] < 300) & (p[:, 1] < 620)))
    return Scene(p[keep], scene.descriptors[keep] if scene.descriptors is not None else None)


def alignments(source: Scene, destination: Scene) -> list[np.ndarray]:
    source, destination = map_landmarks(source), map_landmarks(destination)
    if (source.descriptors is None or destination.descriptors is None
            or min(len(source.points), len(destination.points)) < 12):
        return []
    pairs = cv2.BFMatcher(cv2.NORM_HAMMING).knnMatch(
        source.descriptors, destination.descriptors, k=2)
    matches = [pair[0] for pair in pairs
               if len(pair) == 2 and pair[0].distance < 0.7 * pair[1].distance]
    src = np.float32([source.points[m.queryIdx] for m in matches]).reshape(-1, 2)
    dst = np.float32([destination.points[m.trainIdx] for m in matches]).reshape(-1, 2)
    transforms = []
    # Repeated trees can create several plausible fits. Keep all of them rather
    # than allowing an ambiguous fit to clear a previously attacked target.
    for _ in range(4):
        if len(src) < 12:
            break
        matrix, inliers = cv2.estimateAffinePartial2D(
            src, dst, method=cv2.RANSAC, ransacReprojThreshold=3)
        if matrix is None or inliers is None:
            break
        selected = inliers.ravel().astype(bool)
        if selected.sum() < 12:
            break
        scale = np.hypot(matrix[0, 0], matrix[1, 0])
        angle = abs(np.degrees(np.arctan2(matrix[1, 0], matrix[0, 0])))
        spread = min(np.ptp(src[selected], axis=0).min(), np.ptp(dst[selected], axis=0).min())
        if 0.2 <= scale <= 5 and angle <= 5 and spread >= 60:
            transforms.append(matrix)
        src, dst = src[~selected], dst[~selected]
    return transforms


class TargetMemory:
    def __init__(self, lifetime: float = 300, clock=None, state_path: Path | None = None):
        self.lifetime = lifetime
        self.clock = clock or time.time
        self.state_path = state_path
        self.entries = []
        if state_path is not None and state_path.exists():
            with np.load(state_path, allow_pickle=False) as saved:
                for i, (x, y, created) in enumerate(saved["entries"]):
                    if 0 <= self.clock() - created < lifetime:
                        descriptors = saved[f"descriptors_{i}"]
                        slot = int(saved["slots"][i]) if "slots" in saved else 0
                        self.entries.append((Scene(saved[f"points_{i}"],
                            descriptors if descriptors.size else None), (x, y), created, slot))

    def _save(self):
        if self.state_path is None:
            return
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        data = {"entries": np.array([(*point, created) for _, point, created, _ in self.entries]).reshape(-1, 3),
                "slots": np.array([slot for _, _, _, slot in self.entries], dtype=np.int32)}
        for i, (scene, _, _, _) in enumerate(self.entries):
            data[f"points_{i}"] = scene.points
            data[f"descriptors_{i}"] = (scene.descriptors if scene.descriptors is not None
                                        else np.empty((0, 32), np.uint8))
        temporary = self.state_path.with_suffix(".tmp")
        with temporary.open("wb") as output:
            np.savez_compressed(output, **data)
        temporary.replace(self.state_path)

    def reserve(self, image: Image.Image, point: tuple[int, int], slot: int = 0):
        # Reserve immediately before March, including uncertain confirmation.
        now = self.clock()
        self.entries = [entry for entry in self.entries if now - entry[2] < self.lifetime]
        self.entries.append((describe(image), point, now, slot))
        self._save()

    def observe_squads(self, squads: list[dict]):
        """A squad that is returning or idle has finished its previous attack."""
        available = {s["slot"] for s in squads if s["state"] in ("returning", "idle")}
        remaining = [entry for entry in self.entries if entry[3] not in available]
        if len(remaining) != len(self.entries):
            self.entries = remaining
            self._save()

    def available(self, image: Image.Image, candidates: list[tuple[int, int]]) -> list[tuple[int, int]]:
        now = self.clock()
        self.entries = [entry for entry in self.entries if now - entry[2] < self.lifetime]
        if not candidates or not self.entries:
            return candidates
        current = describe(image)
        free = list(candidates)
        for scene, point, _, _ in self.entries:
            transforms = alignments(scene, current)
            if not transforms:
                # Do not let one reservation block every distinct region of the
                # world. Keep it for a later revisit, but require plentiful map
                # evidence in both scenes before treating them as disjoint.
                landmarks = map_landmarks(scene)
                detailed = all(len(s.points) >= 200 and np.ptp(s.points, axis=0).min() >= 160
                               for s in (landmarks, current))
                if detailed:
                    continue
                return []  # low-detail/occluded view: cannot distinguish areas safely
            for matrix in transforms:
                projected = matrix @ np.array([*point, 1.0])
                radius = max(45, 45 * np.hypot(matrix[0, 0], matrix[1, 0]))
                free = [p for p in free if np.linalg.norm(np.array(p) - projected) > radius]
        return free
