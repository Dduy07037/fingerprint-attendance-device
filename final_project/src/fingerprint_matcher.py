"""Explainable experimental 1:1 matcher: masked normalized correlation.

This is an image-derived research template, not a minutiae template or an
industry-certified matcher. Calibration on real genuine/impostor pairs is required.
"""
from dataclasses import dataclass
import io
import zipfile
import cv2
import numpy as np
from .image_quality import analyze

MATCHER_VERSION = 'masked-ncc-v1'
LEVELS = {1: .65, 3: .75, 5: .85}  # Engineering defaults only, NOT calibrated.
PAIR_THRESHOLD = .45  # Same consistency check for both enrollment arms.


@dataclass
class Match:
    score: float
    angle: int = 0
    dx: int = 0
    dy: int = 0
    overlap: int = 0


def extract(image):
    q, gray, mask = analyze(image)
    if mask.sum() < 1024 or float(gray[mask].std()) < 2:
        raise ValueError('Too little ridge information for matching (not a Q screening rule)')
    # Remove slowly varying lighting; preserve local ridge pattern.
    ridge = gray - cv2.GaussianBlur(gray, (0, 0), 3)
    return ridge.astype(np.float32), mask.astype(np.uint8)


def compare(reference, probe):
    """Max NCC after small rigid motions. All comparisons need substantial overlap."""
    r, rm = reference
    p, pm = probe
    best = Match(-1.0)
    required = max(1024, int(.50 * max(int(rm.sum()), int(pm.sum()))))
    for angle in (-10, -5, 0, 5, 10):
        matrix = cv2.getRotationMatrix2D((39.5, 39.5), angle, 1)
        rotated = cv2.warpAffine(p, matrix, (80, 80), flags=cv2.INTER_LINEAR)
        rotated_mask = cv2.warpAffine(pm, matrix, (80, 80), flags=cv2.INTER_NEAREST)
        for dy in range(-8, 9, 2):
            for dx in range(-8, 9, 2):
                ry, rx = slice(max(0,dy), min(80,80+dy)), slice(max(0,dx), min(80,80+dx))
                py, px = slice(max(0,-dy), min(80,80-dy)), slice(max(0,-dx), min(80,80-dx))
                mask = (rm[ry,rx] > 0) & (rotated_mask[py,px] > 0)
                count = int(mask.sum())
                if count < required:
                    continue
                a, b = r[ry,rx][mask].astype(np.float64), rotated[py,px][mask].astype(np.float64)
                a -= a.mean()
                b -= b.mean()
                denom = np.linalg.norm(a)*np.linalg.norm(b)
                if denom < 1e-8:
                    continue
                score = float(np.clip(np.dot(a,b)/denom, -1, 1))
                if score > best.score:
                    best = Match(score, angle, dx, dy, count)
    return best


def pack(samples):
    stream = io.BytesIO()
    np.savez_compressed(stream, ridges=np.stack([x[0] for x in samples]), masks=np.stack([x[1] for x in samples]))
    return stream.getvalue()


def unpack(blob):
    try:
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            if sum(member.file_size for member in archive.infolist()) > 150_000:
                raise ValueError('Template is too large')
        with np.load(io.BytesIO(blob), allow_pickle=False) as z:
            ridges, masks = z['ridges'], z['masks']
            if (ridges.shape != (2,80,80) or masks.shape != (2,80,80)
                or ridges.dtype.kind not in 'fiu' or masks.dtype.kind not in 'buif'
                or not np.isfinite(ridges).all() or not np.isfinite(masks).all()
                or not np.isin(masks,(0,1)).all()
                or any(np.count_nonzero(mask)<1024 for mask in masks)):
                raise ValueError('Invalid template arrays')
            if np.abs(ridges).max()>np.finfo(np.float32).max:
                raise ValueError('Template values overflow the working image type')
            samples=[(a.astype(np.float32), b.astype(np.uint8)) for a,b in zip(ridges,masks)]
            if any(float(a[b>0].std(dtype=np.float64))<1e-8 for a,b in samples):
                raise ValueError('Template contains no ridge variation')
            return samples
    except (ValueError, TypeError, KeyError, OSError, zipfile.BadZipFile) as exc:
        raise ValueError('Invalid template data; delete the fingerprint and enroll again') from exc


def verify(samples, image):
    probe = extract(image)
    return max((compare(s, probe) for s in samples), key=lambda m:m.score)
