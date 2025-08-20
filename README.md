QwenImageAspectScale — ComfyUI Node

Resize any input image to the nearest “Qwen-friendly” aspect ratio (found in the Qwen Image technical report), while snapping both dimensions to a multiple of 16 and gently biasing sizes toward common training buckets (640, 1328). Useful when using Qwen Image Edit or generating images to be used with Qwen Image Edit as it aids in avoiding extreme panning or zoom effects. 

What this node does:

Chooses the closest allowed aspect ratio from a small, curated set: 1:1, 2:3, 3:2, 3:4, 4:3, 9:16, 16:9, 1:3, 3:1.

Snaps width & height to multiples of 16, which the Qwen Image pipeline expects.

Clamps the long side to 1328 px by default (configurable in code).

Prefers sizes near 640 or 1328 (tie-breaker bias), to line up with common training buckets.

No-op fast path when the image is already near an allowed ratio, grid-aligned, and ≤ max size.

Resizes using Lanczos resampling with centered alignment for high quality.

Where to find it in ComfyUI

Node name: QwenImageAspectScale

Category: advanced/conditioning/qwen

Inputs: IMAGE

Outputs: IMAGE

Typical placement in a graph:

[Image Loader] → [QwenImageAspectScale] → (your encode/Upscale/Inference nodes)


If the input image is already compliant (near one of the allowed ARs, both dims % 16 == 0, and long side ≤ 1328), the node simply passes it through unchanged.

Why this helps

The Qwen Image Edit model seems to strongly prefer certain aspect ratios of images. The technical report does not provide an exhaustive list of resolutions that work so snapping to a mentioned aspect ratio is the next best thing.

Installation

Copy the folder QwenImageAspectScale into your ComfyUI installation at:

ComfyUI/custom_nodes/QwenImageAspectScale/

or install through ComfyUI Manager

Restart ComfyUI.
The node will appear under advanced/conditioning/qwen.

Usage notes & behavior

Acceptable aspect ratios: The node measures your current image AR and picks the nearest allowed ratio from the list above.

Grid snapping: Both width and height are snapped to multiples of 16.

Max side clamp: If either side would exceed 1328 px, the node scales down proportionally and re-snaps to the grid.

Bucket bias: When there are ties, it slightly prefers long sides near 640 or 1328 to match common training/eval buckets.

Quality: Resizing uses Lanczos with center alignment for minimal blur/aliasing.

Configuration (edit-in-code)

Open QwenImageAspectScale.py and tweak these constants as needed:

ACCEPTABLE_ASPECT_RATIOS: Add/remove tuples like (width_ratio, height_ratio) to change the target AR set.

MULTIPLE: Change the grid (default 16).

MAX_SIDE: Cap the long side (default 1328).

ANCHORS: Preferred long-side sizes (default (640, 1328)); used only as a small tie-break bias.

AR_EPS: Near-equality threshold for the fast no-op path (default 0.01).

Tip: Keep MULTIPLE aligned with your model’s latent/downsampling stride to avoid internal padding.

Example scenarios

Phone photo (3000×4000 ~ 3:4): Snaps to 3:4, scales to stay ≤1328 on the long side, both dims % 16.

Landscape (2048×1152 ~ 16:9): Already allowed; if both dims are %16 and ≤1328, it passes through unchanged.

Tall banner (1024×3072 ~ 1:3): Snaps to 1:3, grid-aligns, and clamps long side if needed.

Credit:

I give credit to ComfyUI maintainers for the FluxKontextImageScale node which this code was based on.
