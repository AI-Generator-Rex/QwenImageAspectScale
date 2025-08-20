import math
import comfy.utils

ACCEPTABLE_ASPECT_RATIOS = [
    (1, 1),
    (2, 3),
    (3, 2),
    (3, 4),
    (4, 3),
    (9, 16),
    (16, 9),
    (1, 3),
    (3, 1),
]

MULTIPLE = 16

# Gentle bias toward training buckets, and max long-side clamp
ANCHORS = (640, 1328)
MAX_SIDE = 1328
AR_EPS = 0.01  # if current AR is within this of an allowed AR, we can skip resizing


def snap_to_multiple(x, base=MULTIPLE):
    x = int(round(x))
    return max(base, base * int(math.floor(x / base + 0.5)))


class QwenImageAspectScale:
    @classmethod
    def INPUT_TYPES(s):
        return {"required": {"image": ("IMAGE", ),}}

    RETURN_TYPES = ("IMAGE",)
    FUNCTION = "scale"

    CATEGORY = "advanced/conditioning/qwen"
    DESCRIPTION = (
        "Resize to the nearest acceptable aspect ratio for Qwen image, "
        f"snapping both dimensions to multiples of {MULTIPLE}."
    )

    def scale(self, image):
        # Current size
        width = int(image.shape[2])
        height = int(image.shape[1])
        if height <= 0 or width <= 0:
            return (image, )

        aspect = width / height

        # Pick the acceptable ratio closest to the current aspect
        _, rw, rh = min(
            (abs(aspect - (aw / ah)), aw, ah)
            for aw, ah in ACCEPTABLE_ASPECT_RATIOS
        )
        target_ratio = rw / rh

        # No-op fast path: already very close to an allowed AR, already grid-aligned,and not exceeding the max long side
        if (
            abs(aspect - target_ratio) <= AR_EPS
            and (width % MULTIPLE == 0)
            and (height % MULTIPLE == 0)
            and max(width, height) <= MAX_SIDE
        ):
            return (image, )

        # Small neighborhood search around the nearest snapped width/height with a tiny tie-break bias toward anchor long-sides (640 / 1328).
        def best_pair_keep_width():
            center_w = snap_to_multiple(width)
            candidates = []
            for k in (-2, -1, 0, 1, 2):
                W = center_w + k * MULTIPLE
                if W < MULTIPLE:
                    continue
                H_raw = W / target_ratio
                H = snap_to_multiple(int(round(H_raw)))
                # Primary score: minimal total absolute change vs original dims
                score = abs(W - width) + abs(H - height)
                # Tie-break: prefer long sides near anchors (smaller penalty if closer)
                long_cand = max(W, H)
                anchor_penalty = min(abs(long_cand - a) for a in ANCHORS) / 1000.0
                score = score + anchor_penalty
                candidates.append((score, W, H))
            return min(candidates) if candidates else (10**9, width, height)

        def best_pair_keep_height():
            center_h = snap_to_multiple(height)
            candidates = []
            for k in (-2, -1, 0, 1, 2):
                H = center_h + k * MULTIPLE
                if H < MULTIPLE:
                    continue
                W_raw = H * target_ratio
                W = snap_to_multiple(int(round(W_raw)))
                score = abs(W - width) + abs(H - height)
                long_cand = max(W, H)
                anchor_penalty = min(abs(long_cand - a) for a in ANCHORS) / 1000.0
                score = score + anchor_penalty
                candidates.append((score, W, H))
            return min(candidates) if candidates else (10**9, width, height)

        score_w, W1, H1 = best_pair_keep_width()
        score_h, W2, H2 = best_pair_keep_height()

        if score_w <= score_h:
            target_w, target_h = W1, H1
        else:
            target_w, target_h = W2, H2

        # Safety: ensure positive
        target_w = max(MULTIPLE, int(target_w))
        target_h = max(MULTIPLE, int(target_h))

        # Gentle nudge toward the nearest anchor (640 or 1328) if we're already close,
        # rebuilding exact-AR, multiple-of-16 sizes to avoid drift.
        def lcm(a, b):
            return a * b // math.gcd(a, b)

        def ratio_unit(num, den, base=MULTIPLE):
            # Find the smallest scalar M so that (num*M, den*M) are both multiples of `base`
            step_w = base // math.gcd(base, num)
            step_h = base // math.gcd(base, den)
            M = lcm(step_w, step_h)
            return num * M, den * M

        width_is_long = target_w >= target_h
        long_side_now = max(target_w, target_h)
        nearest_anchor = min(ANCHORS, key=lambda a: abs(a - long_side_now))
        if abs(nearest_anchor - long_side_now) <= 2 * MULTIPLE:
            # Build perfect-AR, multiple-of-16 "unit" for this ratio
            uw, uh = ratio_unit(rw, rh, MULTIPLE)

            # Match orientation
            if width_is_long and uw < uh:
                uw, uh = uh, uw
            if (not width_is_long) and uw > uh:
                uw, uh = uh, uw

            long_unit = max(uw, uh)

            # Choose k to land near the anchor, but not exceed MAX_SIDE
            k = max(1, round(nearest_anchor / long_unit))
            k = min(k, MAX_SIDE // long_unit)

            # Rebuild exact-AR dims on grid
            target_w, target_h = uw * k, uh * k

        # Clamp to MAX_SIDE on the long side while preserving ratio, then snap
        max_side_multiple = MULTIPLE * (MAX_SIDE // MULTIPLE)
        current_long = max(target_w, target_h)
        if current_long > MAX_SIDE:
            scale = MAX_SIDE / current_long
            tw = int(round(target_w * scale))
            th = int(round(target_h * scale))
            target_w = snap_to_multiple(tw)
            target_h = snap_to_multiple(th)
            # If snapping pushed us over the multiple-capped MAX, floor once
            if max(target_w, target_h) > max_side_multiple:
                scale = max_side_multiple / max(target_w, target_h)
                target_w = snap_to_multiple(int(math.floor(target_w * scale)))
                target_h = snap_to_multiple(int(math.floor(target_h * scale)))

        # Final snap to exact AR grid near the current target, respecting MAX_SIDE
        uw, uh = ratio_unit(rw, rh, MULTIPLE)
        width_is_long = target_w >= target_h
        if width_is_long and uw < uh:
            uw, uh = uh, uw
        if (not width_is_long) and uw > uh:
            uw, uh = uh, uw

        long_unit = max(uw, uh)
        k = max(
            1,
            min(
                MAX_SIDE // long_unit,
                round(max(target_w, target_h) / long_unit),
            ),
        )
        target_w, target_h = uw * k, uh * k

        # Final safety: ensure positive and at least MULTIPLE
        target_w = max(MULTIPLE, int(target_w))
        target_h = max(MULTIPLE, int(target_h))

        # Resize
        image = comfy.utils.common_upscale(
            image.movedim(-1, 1),
            target_w,
            target_h,
            "lanczos",
            "center"
        ).movedim(1, -1)

        return (image, )

NODE_CLASS_MAPPINGS = {
    "QwenImageAspectScale": QwenImageAspectScale,
}
