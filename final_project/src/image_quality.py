"""Q old and Q v2, extracted from the original elan_quality_v2.py.

The weights and heuristics are preserved. Invalid foreground returns Q=0
with usable=False instead of terminating the whole application.
"""
from dataclasses import dataclass, asdict
import cv2
import numpy as np

QUALITY_VERSION = 'group14-qv2-1'


@dataclass
class Quality:
    C: float
    F: float
    O: float
    Q: float
    Q_old: float
    valid_blocks: int
    usable: bool
    reason: str

    def values(self):
        return asdict(self)


def validate_image(image):
    if not isinstance(image, np.ndarray) or image.dtype != np.uint8 or image.shape != (80, 80):
        raise ValueError('Expected an original 80 x 80 uint8 grayscale image')


def analyze(image):
    """Return (numeric Quality, blurred float image, pixel foreground mask)."""
    validate_image(image)
    gray = cv2.GaussianBlur(image, (3, 3), 0).astype(np.float32)
    threshold = max(12.0, .30 * float(gray.std()))
    mean = cv2.boxFilter(gray, -1, (9, 9))
    mean_sq = cv2.boxFilter(gray * gray, -1, (9, 9))
    mask = np.sqrt(np.maximum(mean_sq - mean * mean, 0)) > threshold
    F = float(mask.mean())
    C = float(np.clip(np.ptp(np.percentile(gray[mask], [5, 95])) / 255, 0, 1)) if mask.sum() >= 64 else 0.0
    C_old = float(np.clip(np.ptp(np.percentile(gray, [5, 95])) / 255, 0, 1))
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    old, new, weights, foreground = [], [], [], 0
    for y in range(0, 80, 16):
        for x in range(0, 80, 16):
            region = gray[y:y+16, x:x+16]
            bx, by = gx[y:y+16, x:x+16], gy[y:y+16, x:x+16]
            m = mask[y:y+16, x:x+16]
            if region.std() > threshold:
                foreground += 1
                a, b, c = float(np.sum(bx*bx)), float(np.sum(by*by)), float(np.sum(bx*by))
                if a+b > 1e-8:
                    old.append(float(np.hypot(a-b, 2*c)/(a+b)))
            if m.mean() < .60:
                continue
            mx, my = bx[m], by[m]
            a, b, c = float(np.sum(mx*mx)), float(np.sum(my*my)), float(np.sum(mx*my))
            if (a+b)/max(len(mx), 1) <= 100:
                continue
            new.append(float(np.clip(np.hypot(a-b, 2*c)/(a+b), 0, 1)))
            weights.append(len(mx))
    O = float(np.average(new, weights=weights)) if new else 0.0
    Q_old = 100*(.25*C_old + .35*foreground/25 + .40*(float(np.mean(old)) if old else 0))
    usable = bool(mask.sum() >= 64 and new)
    Q = 100*(.25*C + .35*F + .40*O) if usable else 0.0
    reason = '' if usable else 'Insufficient foreground or orientation blocks'
    return Quality(C, F, O, Q, Q_old, len(new), usable, reason), gray, mask
