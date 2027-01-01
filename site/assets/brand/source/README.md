# DrawSight logo: source files

These are the approved DrawSight logo files, supplied by the owner on Jan 1, 2027, for ticket **S1.2** of `docs/COPILOT-SITE-PLAN.md`. They are the originals, unchanged. The navbar uses the full wordmark; browser and app icons use downscaled versions of the primary emblem rather than enlarging the low-resolution badge.

| File | What it is | Size |
|---|---|---|
| `0-primary-emblem.png` | Primary standalone emblem (the "D" reticle with the eye, maple leaf and rising arrow), dark background | 930 × 907 |
| `1-navbar-wordmark-lockup.png` | Horizontal navbar lockup: emblem + "DrawSight" wordmark + "Canada Express Entry Forecasting" | 892 × 210 |
| `2-monochrome-watermark-stamp.png` | Flat monochrome watermark stamp (gold line version) | 356 × 236 |
| `3-light-mode-emblem.png` | Emblem for light backgrounds | 440 × 236 |
| `4-favicon-app-badge.png` | Favicon and app badge (rounded square) | 154 × 154 |

## Known limits

Files 2, 3 and 4 look like cropped screenshots: they are low resolution, and files 2 and 3 carry part of a heading cut off at the top edge. Crop that text away when building from them, and ask the owner for higher-resolution (ideally vector) versions before shipping the favicon set or any large use of those three.

Do not redraw or change the marks: build sizes and formats from these originals.

For S2.3, Ian authorized non-generative digital upscaling of the cropped
`../stamp-mono.png`. `../stamp-share-portrait.png` (294 × 276) and
`../stamp-share-landscape.png` (220 × 207) were resized from that PNG with
Pillow's Lanczos resampling, to match the canvas drawing dimensions. These
are raster images, not vectors; upscaling cannot restore lost detail.
