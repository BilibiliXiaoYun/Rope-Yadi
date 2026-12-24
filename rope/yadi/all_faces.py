"""One ephemeral source for all detections in a live capture.

A fresh object is published on each source change. Only the capture worker
updates the short-lived spatial matches. No target descriptors are collected.
"""
import time

import numpy as np


class AllFaces:
    def __init__(self, embedding=None, tags=()):
        self.tags = tuple(tags)
        self.source = None
        if embedding is not None:
            vector = np.asarray(embedding, dtype=np.float32).reshape(-1).copy()
            if vector.size != 512 or not np.isfinite(vector).all() or not np.linalg.norm(vector):
                raise ValueError("素材人脸特征无效")
            self.source = vector
        self._previous = []
        self._stamp = 0.0
        self._epoch = None
        self.count = 0

    def assign(self, detections, epoch):
        """Pair each valid detection with a distinct lighting and fidelity cache.

        Match by position only, for adjacent frames. An unmatched detection
        gets a new cache immediately, regardless of where it appeared.
        """
        now = time.monotonic()
        previous = self._previous if self._epoch == epoch and now - self._stamp < .45 else []
        self._stamp, self._epoch = now, epoch
        self._previous = []
        self.count = 0
        if self.source is None:
            return []
        valid = []
        for kps in detections:
            points = np.asarray(kps, dtype=np.float32)
            if points.shape != (5, 2) or not np.isfinite(points).all():
                continue
            size = float(np.linalg.norm(points[1] - points[0]))
            if size < 1:
                continue
            valid.append((points, points[2].copy(), size))
        # Cache reuse is one-to-one even when the detector changes its order.
        distances = []
        for i, (_, center, size) in enumerate(valid):
            for j, (old_center, old_size, _) in enumerate(previous):
                if max(size, old_size) > 1.55 * min(size, old_size):
                    continue
                distance = float(np.linalg.norm(center - old_center)) / max(size, old_size)
                if distance < .85:
                    distances.append((distance, i, j))
        matches, used = {}, set()
        for _, i, j in sorted(distances):
            if i not in matches and j not in used:
                matches[i] = previous[j][2]
                used.add(j)
        pairs = []
        for i, (points, center, size) in enumerate(valid):
            slot = matches.get(i)
            if slot is None:
                slot = {"AssignedEmbedding": self.source, "SourceFaceAssignments": self.tags}
            self._previous.append((center, size, slot))
            pairs.append((points, slot))
        self.count = len(pairs)
        return pairs


def live_source(vm, control):
    if control.get("PreviewModeTextSel") == "Capture" and control.get("SwapFacesButton"):
        return getattr(vm, "yadi_auto", None)
    return None
