from pathlib import Path
import runpy
import cv2
import numpy as np

print("=== GROUP14 QUALITY V2 COMPARISON ===", flush=True)

script = Path(__file__).with_name("elan_view_image.py")
data = runpy.run_path(str(script))
image = data.get("image")

if image is None or image.shape != (80, 80):
    raise SystemExit("ERROR: INVALID IMAGE")

gray = cv2.GaussianBlur(
    image, (3, 3), 0
).astype(np.float32)

global_std = float(gray.std())
threshold = max(12.0, 0.30 * global_std)

# Old foreground: 16x16 blocks.
block_mask = np.zeros((80, 80), dtype=bool)

for y in range(0, 80, 16):
    for x in range(0, 80, 16):
        region = gray[y:y+16, x:x+16]
        if float(region.std()) > threshold:
            block_mask[y:y+16, x:x+16] = True

F_old = float(block_mask.mean())

# New foreground: local 9x9 variance.
mean = cv2.boxFilter(gray, -1, (9, 9))
mean_sq = cv2.boxFilter(gray * gray, -1, (9, 9))

local_var = np.maximum(mean_sq - mean**2, 0)
local_std = np.sqrt(local_var)

pixel_mask = local_std > threshold
F_new = float(pixel_mask.mean())

# Contrast: entire image vs foreground only.
p5, p95 = np.percentile(gray, [5, 95])
C_old = float(np.clip((p95-p5)/255, 0, 1))

if np.count_nonzero(pixel_mask) < 64:
    raise SystemExit("ERROR: TOO LITTLE FOREGROUND")

fg_pixels = gray[pixel_mask]
fg5, fg95 = np.percentile(fg_pixels, [5, 95])
C_new = float(np.clip((fg95-fg5)/255, 0, 1))

# Gradients for ridge coherence.
gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)

old_values = []
new_values = []
new_weights = []

for y in range(0, 80, 16):
    for x in range(0, 80, 16):

        region = gray[y:y+16, x:x+16]
        bx = gx[y:y+16, x:x+16]
        by = gy[y:y+16, x:x+16]
        mask = pixel_mask[y:y+16, x:x+16]

        # Previous block coherence.
        if float(region.std()) > threshold:
            a = float(np.sum(bx*bx))
            b = float(np.sum(by*by))
            c = float(np.sum(bx*by))
            if a+b > 1e-8:
                value = np.hypot(a-b, 2*c)/(a+b)
                old_values.append(float(value))

        # V2: require at least 60% foreground.
        coverage = float(mask.mean())

        if coverage < 0.60:
            continue

        mx = bx[mask]
        my = by[mask]

        a = float(np.sum(mx*mx))
        b = float(np.sum(my*my))
        c = float(np.sum(mx*my))

        # Reject very weak gradient energy.
        mean_energy = (a+b)/max(len(mx), 1)

        if mean_energy <= 100.0:
            continue

        coherence = np.hypot(a-b, 2*c)/(a+b)

        new_values.append(float(coherence))
        new_weights.append(len(mx))

O_old = float(np.mean(old_values)) if old_values else 0.0

if not new_values:
    raise SystemExit("ERROR: NO VALID ORIENTATION BLOCKS")

O_new = float(np.average(
    new_values, weights=new_weights
))

Q_old = 100*(0.25*C_old + 0.35*F_old + 0.40*O_old)
Q_new = 100*(0.25*C_new + 0.35*F_new + 0.40*O_new)

print("\n=== QUALITY COMPARISON ===")
print(f"C_OLD: {C_old:.4f}")
print(f"C_NEW: {C_new:.4f}")
print(f"F_OLD: {F_old:.4f}")
print(f"F_NEW: {F_new:.4f}")
print(f"O_OLD: {O_old:.4f}")
print(f"O_NEW: {O_new:.4f}")
print(f"O_VALID_BLOCKS: {len(new_values)}/25")

print(f"\nQ_OLD: {Q_old:.2f}")
print(f"Q_V2: {Q_new:.2f}")
print(f"Q_DIFFERENCE: {Q_new-Q_old:+.2f}")

print("\nV2 IS EXPERIMENTAL")
print("Q THRESHOLD NOT CALIBRATED")
print("NO BIOMETRIC IMAGE SAVED")
