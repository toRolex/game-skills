# Turnaround consistency and character anatomy

## 1. Anchor-first 4-view generation

Never generate all four views independently from text alone, or clothing seams, facial structure, and proportions will drift. Lock one canonical anchor, inspect it, and condition remaining views on approved anchors.

Studio requirements for [align_turnaround.py](../scripts/align_turnaround.py):

- Use a white background (transparent for white subjects), 5–8% clear margins and soft diffuse light. Omit shadows, ground plane, borders and labels.
- Orthographic facing: `FRONT` (0 degrees) faces camera center. `BACK` (180 degrees) faces directly away with face hidden. `LEFT` (90 degree left profile) shows the left side with face pointing left and back right. `RIGHT` (90 degree right profile) shows the right side with face pointing right and back left.

Order by body plan:

- **Humanoid or biped (T-pose or A-pose).** `FRONT`, then `BACK` and `LEFT` conditioned on `FRONT`, then `RIGHT` conditioned on `LEFT`. Never feed a relaxed or folded-arm reference into `LEFT` generation, or generators paint a phantom folded arm behind the outstretched arm.
- **Quadruped (neutral standing bind).** `LEFT` first to lock length, topline, leg and hock angles, and markings, then `RIGHT`, `FRONT`, and `BACK` conditioned on `LEFT`.
- **Winged creature or bird (dual-mesh).** Set A (open-wing T-pose) uses `FRONT`, then `BACK` and `LEFT`, then `RIGHT`. Set B (closed-wing idle) starts with `CLOSED LEFT` conditioned on `OPEN FRONT` and `OPEN BACK` to lock species identity, then `CLOSED RIGHT`, `CLOSED FRONT`, and `CLOSED BACK`.

## 2. Proportion landmarks

Check head-height (`1H`) ratios on `align_turnaround.py`'s guide strip before sculpting:

| Style | Height | Eye | Chin | Shoulders | Elbow / waist | Crotch / hip | Knee | T-pose armspan |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Realistic adult | 7.5 to 8.0H (1.68 to 1.82 m) | ~93% | ~87% | ~81% | ~62% | ~50% | ~26% | ~1.00 x height |
| Heroic / stylized | 7.0 to 7.5H | ~92% | ~86% | ~80% | ~60% | ~49% | ~25% | ~1.02 x height |
| Compact / toon | 5.0 to 6.0H | ~89% | ~80% | ~74% | ~56% | ~44% | ~22% | ~0.95 x height |

- **Shoulders.** About 2.0 to 2.3H for realistic adult males and 1.7 to 2.0H for females, with deltoid caps cleanly above the ribcage.
- **Hands.** Wrists align near the crotch or upper-thigh line when arms hang. Palm plus fingers equals roughly face height (~0.75H).
- **Feet.** Foot length equals roughly forearm length (~1.0 to 1.15H). Keep ankle malleoli above ground (~4 to 5 percent of height) so foot-roll bones pivot cleanly.

## 3. Face, clothing, and first-person body

- **Face and eyes.** Model spherical eyeballs recessed behind matte eyelids with concentric eye and mouth loops. Do not paint pupils on flat geometry when blinking or look-at tracking is needed.
- **Clothing layers.** Delete or shrink occluded inner skin under opaque garments, or keep at least 4 to 8 mm offset with matched weight transfer, so skin never pokes through during extreme bends.
- **First-person hands and forearms.** Use higher texel density and clean wrist and knuckle deformation loops. Place grip sockets (`HandGrip.R`, `HandGrip.L`) at palm center aligned to item axes, and confirm arms clear the near-plane frustum across idle, sprint, and interact animations.
