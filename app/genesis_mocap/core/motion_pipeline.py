"""Blender-independent pose smoothing and keyframe sampling for Genesis Mocap."""
from __future__ import annotations
import math

BODY_SEGMENTS = {
    "lThighBend": (23, 25), "rThighBend": (24, 26),
    "lShin": (25, 27), "rShin": (26, 28),
    "lFoot": (27, 31), "rFoot": (28, 32),
    "lShldrBend": (11, 13), "rShldrBend": (12, 14),
    "lForearmBend": (13, 15), "rForearmBend": (14, 16),
    "lHand": (15, 19), "rHand": (16, 20),
    "abdomenLower": (23, 11), "neckUpper": (11, 0),
}

def smooth_landmark_sequence(sequence, alpha=0.65):
    """Visibility-aware EMA; keeps the last stable point through brief occlusion."""
    if not 0.0 < alpha <= 1.0:
        raise ValueError("alpha debe estar en (0, 1].")
    output, previous = [], None
    for frame in sequence:
        current = []
        for index, point in enumerate(frame):
            p = [float(v) for v in point[:4]]
            if previous is None or p[3] < 0.20:
                current.append(previous[index][:] if previous is not None else p)
            elif previous[index][3] < 0.20:
                current.append(p)
            else:
                current.append([alpha*p[j] + (1-alpha)*previous[index][j] for j in range(4)])
        output.append(current)
        previous = current
    return output

def sample_keyframes(sequence, frame_step=2, min_motion=0.012):
    """Return source indices, retaining endpoints and meaningful pose changes."""
    if not sequence:
        return []
    chosen = [0]
    last = sequence[0]
    for index in range(max(1, frame_step), len(sequence)-1, max(1, frame_step)):
        current = sequence[index]
        motion = 0.0
        count = min(len(last), len(current))
        for i in range(count):
            if last[i][3] >= 0.2 and current[i][3] >= 0.2:
                motion += sum((current[i][axis]-last[i][axis])**2 for axis in range(3)) ** 0.5
        if count and motion/count >= min_motion:
            chosen.append(index)
            last = current
    if len(sequence) > 1 and chosen[-1] != len(sequence)-1:
        chosen.append(len(sequence)-1)
    return chosen

def validate_sequence(sequence):
    if not sequence or any(len(frame) < 33 for frame in sequence):
        raise ValueError("La captura debe contener al menos un fotograma con 33 landmarks.")
    for frame in sequence:
        if any(len(point) < 4 for point in frame[:33]):
            raise ValueError("Cada landmark debe contener x, y, z y visibility.")
    return True
