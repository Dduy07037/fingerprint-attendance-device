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

MATCHER_VERSION = 'masked-ncc-v2'
SUPPORTED_VERSIONS = ('masked-ncc-v1', MATCHER_VERSION)
REFERENCE_COUNTS = (2, 6)
MAX_TEMPLATE_BYTES = 220_000
LEVELS = {1: .65, 3: .75, 5: .85}  # Engineering defaults only, NOT calibrated.
PAIR_THRESHOLD = .45  # Same consistency check for both enrollment arms.
MIN_OVERLAP = .70  # Conservative gate for the enlarged v2 alignment search.


@dataclass
class Match:
    score: float
    angle: int = 0
    dx: int = 0
    dy: int = 0
    overlap: int = 0
    reference_index: int = 0
    reference_count: int = 1
    required_matches: int = 1
    best_score: float = -1.0
    reference_scores: tuple = ()


def extract(image):
    q, gray, mask = analyze(image)
    if mask.sum() < 1024 or float(gray[mask].std()) < 2:
        raise ValueError('Too little ridge information for matching (not a Q screening rule)')
    # Remove slowly varying lighting; preserve local ridge pattern.
    ridge = gray - cv2.GaussianBlur(gray, (0, 0), 3)
    return ridge.astype(np.float32), mask.astype(np.uint8)


def compare_legacy(reference, probe):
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


def _translation_map(reference, probe, required, radius=24):
    """Masked NCC for ALL integer shifts via six cross-correlations.

    Both masks participate in every sum. Padding never counts as foreground.
    Means/variances are recomputed on the actual overlap at each displacement.
    """
    r, rm = reference
    p, pm = probe
    rm, pm = rm.astype(np.float32), pm.astype(np.float32)
    r = r.astype(np.float32) * rm
    p = p.astype(np.float32) * pm
    def correlation(a,b):
        padded=cv2.copyMakeBorder(a,radius,radius,radius,radius,cv2.BORDER_CONSTANT,value=0)
        return cv2.matchTemplate(padded,b,cv2.TM_CCORR).astype(np.float64)
    count=np.rint(correlation(rm,pm))
    safe=np.maximum(count,1)
    sr,sp=correlation(r,pm),correlation(rm,p)
    vr=correlation(r*r,pm)-sr*sr/safe
    vp=correlation(rm,p*p)-sp*sp/safe
    covariance=correlation(r,p)-sr*sp/safe
    valid=(count>=required)&(vr>1e-6*safe)&(vp>1e-6*safe)
    scores=np.full(count.shape,-1.,dtype=np.float64)
    scores[valid]=np.clip(covariance[valid]/np.sqrt(vr[valid]*vp[valid]),-1,1)
    return scores,count


def compare(reference,probe):
    """Rigid NCC: every integer angle ±25° and pixel shift ±24 px.

    Wider searches need stronger overlap (70% of the larger original mask),
    never a smaller matching threshold. Multiple nearby enrollment views help
    provide that overlap. No scaling or image stitching invents missing ridges.
    """
    r,rm=reference; p,pm=probe
    required=max(1024,int(np.ceil(MIN_OVERLAP*max(int(rm.sum()),int(pm.sum())))))
    best=Match(-1.)
    for angle in range(-25,26):
        matrix=cv2.getRotationMatrix2D((39.5,39.5),angle,1.)
        rotated=cv2.warpAffine(p,matrix,(80,80),flags=cv2.INTER_LINEAR)
        mask=cv2.warpAffine(pm,matrix,(80,80),flags=cv2.INTER_NEAREST)
        scores,counts=_translation_map((r,rm),(rotated,mask),required)
        y,x=np.unravel_index(int(np.argmax(scores)),scores.shape)
        score=float(scores[y,x])
        if score>best.score:
            best=Match(score,int(angle),int(x)-24,int(y)-24,int(counts[y,x]))
    return best


def pack(samples):
    stream = io.BytesIO()
    np.savez_compressed(stream, ridges=np.stack([x[0] for x in samples]), masks=np.stack([x[1] for x in samples]))
    return stream.getvalue()


def unpack(blob):
    try:
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            if sum(member.file_size for member in archive.infolist()) > MAX_TEMPLATE_BYTES:
                raise ValueError('Template is too large')
        with np.load(io.BytesIO(blob), allow_pickle=False) as z:
            ridges, masks = z['ridges'], z['masks']
            if (ridges.ndim!=3 or ridges.shape[0] not in REFERENCE_COUNTS
                or ridges.shape[1:]!=(80,80) or masks.shape!=ridges.shape
                or ridges.dtype.kind not in 'fiu' or masks.dtype.kind not in 'buif'
                or not np.isfinite(ridges).all() or not np.isfinite(masks).all()
                or not np.isin(masks,(0,1)).all()
                or any(np.count_nonzero(mask)<1024 for mask in masks)):
                raise ValueError('Invalid template arrays')
            if np.abs(ridges.astype(np.float64)).max()>255.001:
                raise ValueError('Template values exceed an image-derived ridge range')
            samples=[(a.astype(np.float32), b.astype(np.uint8)) for a,b in zip(ridges,masks)]
            if any(float(a[b>0].std(dtype=np.float64))<1e-8 for a,b in samples):
                raise ValueError('Template contains no ridge variation')
            return samples
    except (ValueError, TypeError, KeyError, OSError, zipfile.BadZipFile) as exc:
        raise ValueError('Invalid template data; delete the fingerprint and enroll again') from exc


def verify(samples, image, version=MATCHER_VERSION):
    if version not in SUPPORTED_VERSIONS:
        raise ValueError('Unsupported matcher version')
    if len(samples) not in REFERENCE_COUNTS or (version=='masked-ncc-v1' and len(samples)!=2):
        raise ValueError('Invalid reference sample count')
    probe = extract(image)
    comparator=compare_legacy if version=='masked-ncc-v1' else compare
    matches=[]
    for index,sample in enumerate(samples):
        result=comparator(sample,probe); result.reference_index=index
        matches.append(result)
    matches.sort(key=lambda match:match.score,reverse=True)
    # A six-view bank needs agreement with two independently acquired views.
    # Legacy two-view references retain their one-vote decision rule.
    votes=2 if len(samples)==6 else 1
    decision=matches[votes-1]
    decision.reference_count=len(samples); decision.required_matches=votes
    decision.best_score=matches[0].score
    decision.reference_scores=tuple(match.score for match in matches)
    return decision
