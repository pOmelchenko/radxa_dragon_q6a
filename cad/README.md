# Radxa Dragon Q6A V1.21 mechanical reference

Use the [compact STEP](step/Radxa_Dragon_Q6A_V1_21_Compact.step) for
enclosure work in Fusion. It retains all 1,143 fitted placements on a
single board solid. The [full colour STEP](step/Radxa_Dragon_Q6A_V1_21.step)
includes individual pads, plated barrels, solder mask and silkscreen.
Edit individual placements in the [KiCad 10 project](kicad/Radxa_Dragon_Q6A_V1_21.kicad_pro)
or [PCB Editor](kicad/Radxa_Dragon_Q6A_V1_21.kicad_pcb). The
[FreeCAD document](freecad/PCB.FCStd) lets you hide either populated side,
the substrate, pads, solder mask or legend independently.

See the [acceptance criteria for the V1.21 mechanical reference](https://github.com/pOmelchenko/radxa_dragon_q6a/issues/15).

| Processor side | Rear |
| --- | --- |
| [![QCS6490, LPDDR5, M.2, GPIO and peripheral ports](front.png)](front.png) | [![Camera, display, storage and RTC connectors](rear.png)](rear.png) |

**Use for mechanical studies only.** Check the actual board, installed
options and connector heights before releasing an enclosure. Leave room
for mating connectors, latches, cable bends, card insertion, storage,
switch travel, solder joints, cooling hardware and fasteners. The model
contains the board with empty sockets. Component bodies and contact details
are approximations. The design has no signal nets, routing, vias, electrical
pin map or production stackup. Local land numbers identify geometry only.
Use the [hardware reference](../docs/reference/hardware.md) for wiring.

## Coordinate system and assembly alignment

Look at the processor with GPIO at the top and Ethernet on the right.
The origin is at the intersection of the extended left and bottom board
edges on the rear mask plane. X increases to the right, Y towards GPIO
and Z towards the processor. Both faces use the same frame. All dimensions
are in mm. The KiCad grid origin is (104, 132) with Y increasing downwards.

For the original [Radxa STEP][step], align the cylindrical bores MH1
and MH2 and the rear board face. Equivalently, in the vendor board's
**local** coordinate system, translate the new module by
**(+58.67908, +27.464766, 0)** with no rotation. Apply the existing
assembly placement after this translation. The raw [KiCad STEP](step/pcb.step)
uses a different Z datum at the bottom of the dielectric and contains
artwork surfaces. The full colour STEP turns the coatings into closed solids.

| Feature | Module geometry |
| --- | --- |
| Outline | 85 × 56 × 1.60, R3 corners. Rear mask Z = 0, front mask Z = 1.60. Legend adds 0.015 each side |
| MH1–MH4 | Ø3.50 clear. X = 3.5318 or 61.5318, Y = 3.4991 or 52.4991. Pitch 58 × 49 |
| U1 QCS6490 | Front (44.873, 35.033), 12 × 14 substrate, package top Z = 2.600 |
| U2 LPDDR5 | Front (45.871, 20.546), 15 × 12.4 substrate, package top Z = 2.600 |
| J20 GPIO | Front (32.571, 52.230), two rows of 20 pins at 2.54 pitch |
| J13 M.2 Key M and H3 | Front (12.339, 41.978) and (12.3393, 12.1592) |
| J14 CAM 1 | Rear (4.719, 13.858), 31 contacts at 0.3 pitch |
| J16 CAM 2 and J7 CAM 3 | Rear (26.563, 52.644) and (47.798, 52.644), 15 contacts each at 1.0 pitch |
| J10 display and J18 microphone lands (DNP) | Rear (5.456, 42.233) and (45.163, 3.430) |
| J1 storage and U22 microSD | Rear (40.991, 23.031) for the 30 and 34 contact pair, (6.225, 28.573) for microSD |
| Assembled envelope | 88.672 × 58.613 × 21.550. X −0.379 to 88.293, Y −2.613 to 56.000, Z −3.700 to 17.850 |

The mounting centres follow the V1.21 STEP bore axes. The left offset
is about 0.032 greater than the nominal 3.5 in the [dimension drawing][dims].
H3 follows the DXF land centre, about 0.08 from the vendor STEP post
in Y. Verify the M.2 post and screw clearance on the installed module.
Coordinate precision describes the reconstruction. It gives no manufacturing tolerance.

## Placements and assumptions

The [assembly drawing][assembly] supplies 1,312 reference designators.
Page 2 is mirrored in X relative to the module. Both [DXF][dxf] drawings
already share the same axes. Subtract (58.67908, 27.464766) from their
XY coordinates. The board adds four mounting holes and four unassigned
land pairs to the drawing references.

| Side | KiCad library | Local models | DNP | Bare lands and holes | Footprints |
| --- | ---: | ---: | ---: | ---: | ---: |
| Front | 455 | 77 | 50 | 39 | 621 |
| Rear | 561 | 50 | 41 | 47 | 699 |
| Both | 1,016 | 127 | 91 | 86 | 1,320 |

The 1,143 fitted placements represent an inferred population. The
[schematic][schematic] marks 89 positions with `(NC)`. The [board photographs][photo] and
the supplied views indicate bare lands at J18 and J19. All 91 DNP
positions retain their lands.
Check the population against the board revision and memory option.

- Install the KiCad 10 standard 3D libraries. Check that
  `KICAD10_3DMODEL_DIR` points to the directory containing
  `Capacitor_SMD.3dshapes` and the other libraries. The project uses
  22 distinct stock models at 1:1 scale for passives, diodes, LEDs,
  transistors and small ICs.
- Keep the [100 local footprints](kicad/Q6A.pretty),
  [library table](kicad/fp-lib-table) and [56 local STEP files](step/components)
  together. Of these bodies, 53 are fitted and three serve DNP options.
  Some contacts, switches, shields, BGA packages and inductors use
  simplified solids. The STEP and FreeCAD assemblies are self-contained.
- The 3,937 KiCad pads include 79 shared through features represented
  on both DXF faces. J18, U13 and C644 have 39 inferred lands in total.
  Their positions and patterns use the assembly drawing, a 23-contact
  FPC footprint, U19 as a package reference for U13 and a 0402 pair
  for C644. U1 and U2 have package envelopes without individual BGA lands.
  LAND1–LAND4 preserve unassigned pairs without guessing component bodies.
- Pad dimensions, plating and holes are approximate. H3 uses a single
  Ø3.7 land on both faces and a Ø3.2 drill. The DXF front land is Ø6.
  Selected switch and IC pads near adjacent copper or the edge are
  shortened. Simple shapes represent curved and rotated lands. The
  silkscreen identifies selected interfaces. DRC uses mechanical
  clearances of 0.03 between copper features and 0.025 to the edge.

## Connector models and fit

The [Radxa V1.21 STEP][step] provides geometry for 17 local models used
at 19 installed positions. Each extracted body is in its own footprint
frame under [step/components](step/components). A revised body can be
replaced there without moving the KiCad footprint. All sizes below are
in mm. Vendor labels identify CAD geometry. Confirm ordering codes separately.

| References | Source and adaptation |
| --- | --- |
| J2, J5 | Two `484060001` stacked USB-A bodies. Preserve the receptacles, form the tails and mounting tabs from the separate 12- and 17-hole patterns. The vendor repeats the same interior for both sockets. |
| J3 | `LPJG0926HENL` Ethernet housing. Rebuild the below-board pins and locating pegs to fit the 22-hole footprint. |
| J8, J15 | `USB-16PIN-TYPEC_FIN` and `HDMI_1_2_5_1`. Refit shell tabs to the slots. Raise J8 by 0.075 to clear the substrate. |
| J17 | `PJ-332D-6A` body, jack and contacts. The jack axis lies at X = 54.02271, Z = 3.850. Bore Ø3.60 and bezel Ø6.00. |
| J11 | `2PIN` RTC connector. Trim material protruding into the dielectric while retaining the outer face at Z = −3.700. |
| J20, J12, J21 | `1555298` GPIO, four-pin PoE and three-pin header. Reseat the bodies and adapt the through pins to the drills. |
| J13 | `APCI0107_5_5` M.2 socket with contacts and locating pegs. Top at Z = 7.125. H3 is a separate local standoff. |
| J4, J9 | Three `MICRO-RFB01` parts per antenna socket. Reuse the same local model for both footprints. |
| J7, J16 | Reseat the 15-contact FPC socket on the rear mask. One model serves both camera connectors. |
| J10, J14 | Reorient the 39- and 31-contact FPC bodies to match the staggered land rows. The vendor J10 envelope centre lies around X = 2.125. The DXF lands place it at X = 5.456. Check the cable entry on hardware. |
| U22 | `TF-008` microSD housing, shield, spring and contacts. Relieve the moulding around overlapping parts. |
| J1 | The 30-contact board-to-board socket is a solid. The 34-contact half has open surfaces in the source. Extend the repeating section of the 30-contact body by two 0.4-pitch rows to approximate the second socket. |

**J18 is unpopulated.** The rear view shows two staggered rows of bare
lands between the WEEE mark and the controller. The board retains the
footprint with 23 contact lands and two anchors. KiCad marks J18 DNP
and both assemblies omit the housing, latch and contacts.

The optional library model is a [local adaptation](step/components/Mic_FPC23.step) of the
**Hirose FH26-23S-0.3SHW** from [KiCad Libraries][ffc]. The exact connector
part number is unconfirmed. The footprint rotates the part 90° with the latch towards
the board edge. The stock housing, contacts and latch intersected in three
pairs. The local model removes this shared material while preserving
the envelope and contact locations. Its appearance uses a dark latch.

The J18 derivative is distributed under [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/)
with the [KiCad Libraries exception](https://www.kicad.org/libraries/license/).
Credit goes to the KiCad Libraries contributors. The source in the KiCad
10.0.9 installation was
`Connector_FFC-FPC.3dshapes/Hirose_FH26-23S-0.3SHW_2Rows-23Pins-1MP_P0.60mm_Horizontal.step`
with SHA-256 `151f47cebc85b8bd531cf8ab390d8982f4a24bc9476050cd18c92e02fbd34e62`.

The [KiCad FFC/FPC library][ffc] also includes 31- and
39-contact alternatives. The [Hirose catalogue][hirose] lists 3D data
for the FH26W-39S variant. Check the latch, insertion direction and
anchor positions before substituting a similar part.

The moulded packages for U1 and U2 retain the vendor top plane. Pin-one
marks, package text, shield markings, finish and connector colours are
illustrative. No individual BGA ball pattern or lot code was inferred.
The exports share the same component detail. Compact omits the separate
board finishes and pad solids.

[ffc]: https://gitlab.com/kicad/libraries/kicad-packages3D/-/tree/master/Connector_FFC-FPC.3dshapes
[hirose]: https://www.hirose.com/product/p/CL0580-2412-8-60

## Artwork

Both silkscreens use black ink on green solder mask. The full STEP
uses RGB (14, 14, 14) for the legend. The 25 labels are
editable KiCad text. The 43 filled graphics include polarity marks,
alignment corners, outlines, orientation arrows and rear symbols.
The [front](front.png) and [rear](rear.png) views show the assembled
board. The renderer lights the black surfaces, which can look grey.
To inspect the ink alone, plot F.Silkscreen and B.Silkscreen
separately, mirroring the rear plot to read it from the rear of the board.

- The supplied overhead photographs were aligned to the four mounting
  centres on each side. The front has 16 labels and 23 graphics. The
  rear has nine mirrored labels and 20 graphics. The power header
  appears to read `12V GND PWER`. Confirm that small marking on hardware.
- The [V1.21 DXF][dxf] supplies the package markings and the geometry
  for the CE, FCC, crossed-out bin and ESD symbols. The four symbols
  use seven polygons reconstructed by merging the 4,456 strokes on
  `BG_SILKSCREEN_BOTTOM` and simplifying their contours. The intersection
  of the reconstructed and original ink areas divided by their union
  was 97.36% for these symbols together. This compares the vector shapes
  only. The artwork represents the markings visible on the reference.
- The front Radxa wordmark uses five exposed copper shapes with matching
  mask openings. These follow the six contours on `BG_SOLDERMASK_TOP`,
  including the isolated mask diamond in the letter x.
- The KiCad stroke font approximates the original lettering. The lower
  USB and TF CARD labels and adjacent arrow are adjusted for the modelled
  housings. The revision text is shortened slightly in width to clear R86.
  Marks hidden under components and details obscured in the photographs
  are uncertain. This reconstruction is for visual reference.

## Rebuild and verification

Tested with KiCad 10.0.9 and FreeCAD 26.3. In the KiCad 3D Viewer,
enable **Use board stackup colors**. The fabrication layers show package
outlines. Run the following from this directory after editing the board.

1. Export the detailed KiCad assembly.

   ```sh
   kicad-cli pcb export step --grid-origin --no-dnp --no-extra-pad-thickness \
     --include-tracks --include-pads --include-soldermask --include-silkscreen --force \
     -o step/pcb.step kicad/Radxa_Dragon_Q6A_V1_21.kicad_pcb
   ```

2. Run [Rebuild.FCMacro](freecad/Rebuild.FCMacro) from its current
   directory in FreeCAD. Save the new document as
   [freecad/PCB.FCStd](freecad/PCB.FCStd). The macro groups the solids,
   extrudes mask and artwork, places both sides, shares repeated STEP
   points, directions and vectors with [step_values.py](step_values.py),
   then reimports the colour STEP before replacing it.
3. Run `python3 check_cad.py --rebuild-compact` to update the compact
   assembly. The script exports a temporary board with one 1.60 mm core
   and no separate artwork. The temporary model offsets compensate for
   KiCad's mounting offset, preserving the Z planes of the full module.
   It leaves the editable board unchanged.
4. Run `python3 check_cad.py` for verification without replacing any
   files. To check the original drawings too, use
   `python3 check_cad.py --dxf /path/to/radxa_dragon_q6a_2d_dxf_v1.21.zip`.
   [The checker](check_cad.py) uses the Python standard library and
   KiCad CLI. Update the reference counts and dimensions after intentional
   geometry or population changes.
5. Run [CheckFit.FCMacro](freecad/CheckFit.FCMacro) in FreeCAD to check
   the compact STEP. It reads the file independently, checks the four
   mounting paths, the processor and memory top faces, the J17 barrel
   axis and radii, J11, the empty J18 footprint and intersections between the solids.
6. For the preview images, run the following commands.

   ```sh
   kicad-cli pcb render --quality high --use-board-stackup-colors --width 2600 \
     --height 1810 --side top --zoom 1.255 \
     --light-camera 0.26,0.42,0.29 --light-top 0.55 \
     --light-side 0.19,0.14,0.17 --light-side-elevation 36 \
     -o front.png kicad/Radxa_Dragon_Q6A_V1_21.kicad_pcb
   kicad-cli pcb render --quality high --use-board-stackup-colors --width 2600 \
     --height 1810 --side bottom --zoom 1.255 \
     --light-camera 0.26,0.42,0.29 --light-top 0.55 \
     --light-side 0.19,0.14,0.17 --light-side-elevation 36 \
     -o rear.png kicad/Radxa_Dragon_Q6A_V1_21.kicad_pcb
   ```

### Offline results on 2026-12-29 UTC

KiCad reported zero DRC violations. All 2,016 PIN_TOP and 1,957 PIN_BOTTOM
centres in the DXF matched distinct KiCad lands on the corresponding side.
The maximum XY discrepancies were 0.000633 and 0.000635 mm respectively,
rounded up. This checks coordinate transfer only. The stored exports and
a fresh KiCad export contained all 1,143 fitted references and no DNP models.

| STEP | Size | Closed solids after import | Faces |
| --- | ---: | ---: | ---: |
| [Compact](step/Radxa_Dragon_Q6A_V1_21_Compact.step) | 26.5 MiB | 1,770 | 47,157 |
| [Full colour](step/Radxa_Dragon_Q6A_V1_21.step) | 97.9 MiB | 5,970 | 86,115 |

FreeCAD validated both STEP shapes. All 1,769 component solids in the
compact import matched the full FreeCAD assembly by bounding box and
volume rounded to five decimal places. The full assembly groups 908
front and 861 rear component solids, one dielectric, 4,060 pads, barrels and
wordmark solids, three mask solids and 137 legend solids.

On both boards all four mounting bores cleared radius 1.749 probes and
intercepted radius 1.751 probes. In the full FreeCAD document, the
component solids cleared the mounting probes and through pins cleared
the dielectric. Bounding-box screening followed by solid intersections
found no component overlap above 0.00001 mm³. These checks do not
establish physical fit, a production BOM or mass properties.

## Source record

Reviewed on 2026-12-29 UTC. The [Radxa hardware downloads][downloads]
supply the V1.21 geometry. The [vendor record](../docs/vendor/README.md)
and [checksums](../docs/vendor/SHA256SUMS) cover the [assembly drawing][assembly],
[dimensions][dims], [schematic][schematic] and [interface photographs][photo].
The archives below can be retrieved separately.

| Source | SHA-256 |
| --- | --- |
| [V1.21 2D DXF archive][dxf] | `e4c5f022013c3b4c07fb2b4ee7ea850201532eecce2813c6f390ad8e013ad8e8` |
| radxa_dragon_q6a_2d_top_v1.21.dxf | `07aca6e54db12767b3e5d8e996ce79bad500a8036de05ca67ee4ab11bf569120` |
| radxa_dragon_q6a_2d_bottom_v1.21.dxf | `50fa14ba172090b2cefed7539946e628149176af3a217911d9f7b83b04a37582` |
| [V1.21 3D STEP archive][step] | `eca5877e0327504bc5e2a73bd650c3a5ed331f4738ee32243053451484377a52` |
| radxa_dragon_q6a_3d_stp_v1.21.stp | `f5532c580b16a31d149db477ee4a7671c9b41003ee1f7542c1d423a858dc54a8` |

[downloads]: https://docs.radxa.com/en/dragon/q6a/download#hardware-design
[dxf]: https://dl.radxa.com/dragon/q6a/hw/radxa_dragon_q6a_2d_dxf_v1.21.zip
[step]: https://dl.radxa.com/dragon/q6a/hw/radxa_dragon_q6a_3d_stp_v1.21.zip
[assembly]: ../docs/vendor/radxa-q6a-components-v1.21.pdf
[dims]: ../docs/vendor/radxa-q6a-dimensions-v1.21.pdf
[schematic]: ../docs/vendor/radxa-q6a-schematic-v1.21.pdf
[photo]: ../docs/vendor/interfaces.webp
