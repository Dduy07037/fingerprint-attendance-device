"""Reproducible artificial geometry benchmark. No WBF, DB, or biometric metrics."""
import json
from pathlib import Path
import statistics
import sys
from time import perf_counter

import cv2
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'final_project'),str(ROOT/'final_project/tests')]
from test_partial_matching import textured_pattern
from src.fingerprint_matcher import extract,compare,compare_legacy,verify
from src.sensor import synthetic_image


def main():
    image=textured_pattern();reference=extract(image)
    cases=[('identity',image)]
    for dx,dy in ((13,0),(-17,1),(1,-15)):
        cases.append((f'shift_{dx}_{dy}',cv2.warpAffine(image,np.float32([[1,0,dx],[0,1,dy]]),(80,80),borderValue=128)))
    for angle in (-21,17,24):
        cases.append((f'rotation_{angle}',cv2.warpAffine(image,cv2.getRotationMatrix2D((39.5,39.5),angle,1),(80,80),borderValue=128)))
    for seed in (1,2,3,5,13,29):cases.append((f'different_texture_{seed}',textured_pattern(seed)))
    rows=[]
    for name,pixels in cases:
        probe=extract(pixels)
        old,new=compare_legacy(reference,probe),compare(reference,probe)
        rows.append({'case':name,'v1_NCC':round(old.score,6),'v2_NCC':round(new.score,6),
                     'v2_angle':new.angle,'v2_dx':new.dx,'v2_dy':new.dy,'v2_overlap':new.overlap})
    periodic=extract(synthetic_image())
    for seed in (27,42,991):
        probe=extract(synthetic_image(seed))
        rows.append({'case':f'periodic_distractor_{seed}','v1_NCC':round(compare_legacy(periodic,probe).score,6),
                     'v2_NCC':round(compare(periodic,probe).score,6)})
    elapsed=[]
    for _ in range(3):
        start=perf_counter();verify([reference]*6,image);elapsed.append((perf_counter()-start)*1000)
    result={'evidence':'ARTIFICIAL software fixtures only; not human FAR/FRR or sensor performance',
            'thresholds_unchanged':[.65,.75,.85],'v2_six_reference_matching_median_ms':round(statistics.median(elapsed),2),
            'timing_includes':'extraction and six comparisons; excludes sensor, DPAPI, UI, DB',
            'cases':rows}
    folder=ROOT/'audit';folder.mkdir(exist_ok=True)
    (folder/'matcher_benchmark.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
