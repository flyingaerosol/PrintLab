# P004: widened Lab Rax 5U project status

Updated 6 December 2026. Historical local project folder is named Rax-6U; the actual rack uses original 5U posts. This document records design decisions and open checks, not a manufacturing release.

## Current design

- Widened horizontal rail target: 364 mm; widening script preserves the end interfaces and logo. Actual widened source/export meshes are not available in the current checkout, so their joint geometry remains unverified.
- Base cover footprint: 309.8 × 171.5 mm. Equipment supports are separate from the base.
- Latest base candidate v5: 1.2 mm central skin, protected outer 4 mm mounting rim at 2.75 mm thickness, reinforced 8 mm perimeter and 3 mm wide corner-to-corner X ridges, with maximum top height 3 mm. Ventilation uses 44 circular holes of 18 mm diameter. Strength equivalence is not established.
- U1: ARRIS CM8200, reported 44 mm thick lying flat; mounting work deferred.
- U2: Omada ER7412-M2. U3: OC300. Both currently use identical four-side-ear prototype geometry with undrilled device attachment webs. Actual chassis attachment positions, fit and strength remain unverified. U4 allocation is pending.
- Latest offline H2S layout contains the base and eight ears, with broad ear faces down. Planning slice estimate: 5 h 19 min 33 s and 175.26 g. Material/profile choices are planning placeholders; no printer operation or physical acceptance is recorded.

## Reusing existing round-hole frame prints

The selected approach is to drill existing blind sockets through and use M6 bolts with external nuts and suitable washers, subject to access and flat bearing surfaces. The previously explored glued M3 nuts are not the selected assembly route because adhesive would carry axial pull-out force.

Measurements below come from the available round-hole rack 3MF, not the missing widened rail exports or physical printed parts:

| Feature | Mesh measurement |
| --- | --- |
| Post and side-edge corner socket diameter | Approximately 7.59 mm |
| Blind socket depth | 5.5 mm |
| Post receiving section, socket opening to opposite exterior | 7 mm |
| Remaining post socket floor | 1.5 mm |
| One side-edge socket receiving section at its centre | Approximately 6.1 mm |

Correction to the earlier inspection: for the X-axis socket, opening is at -8 mm, floor at -13.5 mm and exterior back at -15 mm in the source coordinates. Opening and floor labels were previously reversed. The socket depth was correct. Equipment mounting holes are separate features and must not be confused with these corner sockets.

The original insert and Nut-Bolted versions use opposite screw directions and are not directly interchangeable. Replacing four posts and four side edges would only suffice if the four widened horizontal members already had matching Nut-Bolted ends. See the [original designer's assembly guide and compatibility comments](https://the-diy-life.com/introducing-lab-rax-a-3d-printable-modular-10-rack-system/).

## Through-bolt length remains conditional

Measure assembled printed grip T between the two washer-bearing surfaces. For a conventional M6 bolt, use:

`minimum length = T + both washer thicknesses + nut height + thread protrusion`

With two 1.6 mm washers, a nut up to 5.2 mm high and 2 mm protrusion, allow approximately T + 10.4 mm, rounded up to an available bolt length. Length is measured under the head for conventional hex, socket or button heads.

| Printed grip T | Candidate fully threaded M6 bolt |
| --- | --- |
| Up to 9 mm | 20 mm |
| Up to 14 mm | 25 mm |
| Up to 19 mm | 30 mm |

M6 × 25 mm is a candidate, not a confirmed purchase specification. Check actual washer/nut dimensions, nut access, bearing surfaces and protruding-bolt clearance before ordering the full quantity. A locking nut can require a different allowance. Avoid crushing PETG when tightening. Thin remaining socket floors require support during drilling.

Dimension references: [DIN 934 nut table](https://www.rcfastener.com/documents/RC_Specs/Metric_Hex_Nut_DIN934.pdf) and [supplier washer catalogue](https://www.fadicousa.com/wp-content/uploads/2024/08/Fasteners_Catalog.pdf).

## Next verification

1. Measure one dry-fitted corner's bearing-face separation and check washer/nut access.
2. Select the matching bolt length, then trial one drilled joint before modifying the remaining prints.
3. Verify actual widened member geometry and complete physical frame/support fit checks.

Third-party designer meshes, print packages, device records and conversation/session records remain local. No model redistribution or print operation is included in this update.
