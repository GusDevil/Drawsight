"""Pin, DrawSight's host (content/cast.json), drawn on cards with Pillow: the same shape as video/src/cast.tsx."""
GOLD, PAPER, INK = (220, 167, 68), (247, 245, 240), (15, 35, 71)


def pin(d, cx, top, r):
    """Pin waving, its head's centre at (cx, top + r); about 2.6 r tall. Supersampled by the caller's card size only."""
    cy = top + r
    d.ellipse([cx - r * 0.6, cy + r * 2.25, cx + r * 0.6, cy + r * 2.45], fill=(9, 24, 52))                      # shadow
    d.polygon([(cx - r * 0.93, cy + r * 0.35), (cx + r * 0.93, cy + r * 0.35), (cx, cy + r * 2.3)], fill=GOLD)   # the point
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=GOLD)
    f = r * 0.66
    d.ellipse([cx - f, cy - f - r * 0.08, cx + f, cy + f - r * 0.08], fill=PAPER)                                # the face
    for ex in (-0.24, 0.24):
        d.ellipse([cx + r * ex - r * 0.09, cy - r * 0.32, cx + r * ex + r * 0.09, cy - r * 0.05], fill=INK)
    d.arc([cx - r * 0.28, cy - r * 0.12, cx + r * 0.28, cy + r * 0.3], 20, 160, fill=INK, width=max(3, int(r * 0.07)))
    w = max(5, int(r * 0.12))
    d.line([(cx - r * 0.93, cy + r * 0.45), (cx - r * 1.4, cy + r * 0.75)], fill=GOLD, width=w)               # arms: one waves
    d.line([(cx + r * 0.93, cy + r * 0.45), (cx + r * 1.38, cy - r * 0.15)], fill=GOLD, width=w)


def hexrgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def person(d, cx, top, r, look, name, font):
    """An example person, tagged EXAMPLE under the drawing so the tag travels with them (never a real person)."""
    cy = top + r
    skin, hair, shirt = (hexrgb(look[k]) for k in ('skin', 'hair', 'shirt'))
    d.ellipse([cx - r * 0.9, cy + r * 2.2, cx + r * 0.9, cy + r * 2.4], fill=(9, 24, 52))
    d.pieslice([cx - r * 1.35, cy + r * 1.05, cx + r * 1.35, cy + r * 3.6], 180, 360, fill=shirt)             # shoulders
    if look.get('style') == 'long': d.rectangle([cx - r * 1.02, cy - r * 0.1, cx + r * 1.02, cy + r * 1.5], fill=hair)
    if look.get('style') == 'bun': d.ellipse([cx - r * 0.42, cy - r * 1.42, cx + r * 0.42, cy - r * 0.6], fill=hair)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=skin)
    d.chord([cx - r * 1.02, cy - r * 1.04, cx + r * 1.02, cy + r * 0.5], 180, 360, fill=hair)                  # hairline
    for ex in (-0.33, 0.33):
        d.ellipse([cx + r * ex - r * 0.11, cy + r * 0.05, cx + r * ex + r * 0.11, cy + r * 0.38], fill=INK)
    d.arc([cx - r * 0.32, cy + r * 0.25, cx + r * 0.32, cy + r * 0.7], 20, 160, fill=INK, width=max(3, int(r * 0.08)))
    label = f'EXAMPLE · {name.upper()}'
    w = d.textlength(label, font=font)
    d.rounded_rectangle([cx - w / 2 - 16, cy + r * 2.5, cx + w / 2 + 16, cy + r * 2.5 + 40], radius=20, fill=INK, outline=GOLD, width=3)
    d.text((cx, cy + r * 2.5 + 20), label, font=font, fill=PAPER, anchor='mm')
