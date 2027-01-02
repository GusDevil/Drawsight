# DrawSight logo: source files

These are the approved DrawSight logo files, supplied by the owner on Jan 1, 2027, for ticket **S1.2** of `docs/COPILOT-SITE-PLAN.md`. They are the originals, unchanged. The navbar uses the full wordmark; browser and app icons use downscaled versions of the primary emblem rather than enlarging the low-resolution badge.

| File | What it is | Size |
|---|---|---|
| `0-primary-emblem.png` | Primary standalone emblem (the "D" reticle with the eye, maple leaf and rising arrow), dark background | 930 × 907 |
| `1-navbar-wordmark-lockup.png` | Horizontal navbar lockup: emblem + "DrawSight" wordmark + "Canada Express Entry Forecasting" | 892 × 210 |
| `2-monochrome-watermark-stamp.png` | Flat monochrome watermark stamp (gold line version) | 356 × 236 |
| `3-light-mode-emblem.png` | Emblem for light backgrounds | 440 × 236 |
| `4-favicon-app-badge.png` | Favicon and app badge (rounded square) | 154 × 154 |

## Cleaned crops

Files 2, 3 and 4 came as cropped screenshots, with part of a heading and the screenshot's card edges in them. Each now has a cleaned copy beside it, cut down to the logo on its own background with even clear space. The crops keep the original pixels: no resizing, redrawing, colour change or lossy compression (lossless PNG, pixel-for-pixel the same as the matching area of the original).

| File | From | Size |
|---|---|---|
| `2-monochrome-watermark-stamp-cropped.png` | `2-monochrome-watermark-stamp.png` | 203 × 189 |
| `3-light-mode-emblem-cropped.png` | `3-light-mode-emblem.png` | 204 × 188 |
| `4-favicon-app-badge-cropped.png` | `4-favicon-app-badge.png` | 120 × 116 |

Build from the cropped copies. The originals stay here untouched.

## Known limits

The three crops are still low resolution, because cropping can't add detail. They're fine for the favicon and other small sizes, but large uses need a higher-resolution (ideally vector) original from the owner. The favicon badge's left and bottom edges are cut off in the source screenshot itself, so a full favicon set needs the original file.

Do not redraw or change the marks: build sizes and formats from these files.

For S2.3, Ian authorized non-generative digital upscaling of the cropped
`../stamp-mono.png`. `../stamp-share-portrait.png` (294 × 276) and
`../stamp-share-landscape.png` (220 × 207) were resized from that PNG with
Pillow's Lanczos resampling, to match the canvas drawing dimensions. These
are raster images, not vectors; upscaling cannot restore lost detail.
