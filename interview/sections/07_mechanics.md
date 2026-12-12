# Mechanics: design, transmissions, manufacturing

This section covers everything physical: the six joints and their drive trains, the encoder magnets, the torque sizing, stiffness and backlash, the J1 oscillation seen from the mechanical side, materials and 3D-printing rules, laser-cut plates, assembly and what broke. Control laws and the stream mode (*mode flux*) are in the Control section, the wiring and boards in the Electronics section, the kinematic model in the Kinematics section.

**Where the design lives.** The CAD is in Autodesk Fusion (project "6DOF ARM"), not in the repository. The repo only holds exports: STL in `mechanics/3dprint/`, DXF in `mechanics/lasercut/`, one mesh per link in `webapp/modele/maillages/`, and a geometry file measured in Fusion (`webapp/modele/geometrie_cad.json`). The Fusion documents named in the repo are `arm_final_assembly` (the master assembly, v20 at the 2026-11-18 export), `turntable_assembly_v2` (v37), `forearm_final_assembly` (v18), `wrist_v2_assembly`, `biceps_final_assembly`, `bearing_holder_v2`, `pre_loading_bearingV2`, `frame`, `electronics_plate_layout`, plus several "variant" documents for magnet holders (`mechanics/ASSEMBLY_GUIDE.md:3`, `mechanics/REPRINT_LOG.md:33-79`). An interviewer who asks "show me" will want the CAD open: the checklist of what to have ready is in section 9.

::: numbers
**Key numbers.**

| Quantity | Value | Source |
|---|---|---|
| Reductions (motor turns per joint turn) | J1 36.25, J2 88.33, J3 36 | `firmware/include/config.h:50-52` |
| How | J1 10 × 145/40 · J2 50 × 53/30 · J3 10 × 72/20 | `config.h:46-49` |
| Geometry | shoulder 246.68 mm above the base underside, L1 200, L2 236.5, L3 100.7 mm, reach 537 mm | `tools/cinematique.py:28-31` |
| Motor speed cap | 60 rpm at the motor = 9.9 °/s (J1), 4.1 °/s (J2), 10 °/s (J3) | `config.h:117-119` |
| Measured backlash (sweep 2026-11-24) | J1 1.73°, J2 about 3° (step at vertical), J3 0.22° | `README.md:188-192` |
| Measured ratio seen by the encoder | J1 36.22 (design 36.25), J3 36.06 (design 36) | `README.md:190-192` |
| J1 oscillation | 6.5 to 7 Hz, arm stretched, 3 to 6.5 °/s, absent arm vertical | `JOURNAL_2026-11-24_25.md:29-35` |
| Bearings | 6708-2RS (40×50×6) in pairs on J2, J3, J4, J5; two SKF 30213 tapered rollers on J1 | `mechanics/ASSEMBLY_GUIDE.md:29-32` |
| Inserts | 147 M3 + 25 M4 heat-set inserts | `ASSEMBLY_GUIDE.md:40-41` |
| AS5600 magnets | diametral Ø4 × 2 mm, target gap ≈ 1.5 mm, AGC target 40 to 90 (of 0 to 128) | `FIRMWARE_PLAN.md:43`, `README.md:197` |
:::

## 1. The arm at a glance

### 1.1 Kinematic layout

The arm is a classic anthropomorphic 6R chain:

- **J1, base** (*base*, *tourelle* for the turning part): vertical axis.
- **J2, shoulder** (*épaule*) and **J3, elbow** (*coude*): two parallel horizontal axes. The link between them is the biceps (*biceps*), 200 mm.
- **J4, forearm roll** (*rotation de l'avant-bras*): along the forearm (*avant-bras*), 236.5 mm from J3 to the wrist centre.
- **J5, wrist pitch** (*inclinaison du poignet*): perpendicular to the forearm.
- **J6, tool roll** (*rotation du porte-outil*): 100.7 mm from J5 to the tool flange.

The wrist is close to a spherical wrist but not exactly: in the CAD the J4/J6 axis sits 12.81 mm to the side of the plane containing J1, along the J2 axis (`tools/cinematique.py:32-37`, `DECALAGE_LATERAL`). That offset is a real mechanical fact (the forearm is not centred on the turntable), and the kinematics had to be corrected for it on 2026-11-24.

```text
                 J6 roll (ST3215, ID 5)
                  |  tool flange (BCD 40, 4 x M3)
            L3 = 100.7 mm
                  |
                 J5 pitch (ST3215, ID 6) -- yoke + 2 cheeks, 2 x 6708
                  |
            L2 = 236.5 mm   forearm: PETG casing on 5 mm alu core plate
                  |          J4 roll servo (ST3215, ID 4) inside, 2 x 6708
                 J3 elbow  <-- HTD3M 20T->72T belt, 10 mm wide
                  |            NEMA23 + 10:1 planetary on the biceps
            L1 = 200 mm     biceps: one-piece PETG casing on 5 mm alu plate
                  |
                 J2 shoulder <-- HTD3M 30T->53T belt, 20 mm wide
                  |              NEMA23 + 50:1 planetary on the turntable
            246.68 mm        machined shaft, 2 x 6708, eccentric tensioner
                  |
                 J1 base   <-- GT2 40T->145T belt, 15 mm wide
                               NEMA17 + 10:1 planetary on a slider
                               2 x SKF 30213 tapered rollers, preloaded
          ======================================  base: 2 x 5 mm alu plate
          40x40 aluminium profiles, electronics plate below, TPU feet
```

### 1.2 Design philosophy

Four ideas run through the whole mechanical design:

1. **Heavy actuators low, light actuators high.** The three steppers with their gearboxes (each NEMA 23 + planetary is well over a kilogram) drive the base, shoulder and elbow. The J2 motor rides on the turntable, so the shoulder does not carry it. The J3 motor sits on the biceps, close to the shoulder, and drives the elbow through a belt, so its weight is near the J2 axis rather than at the elbow. The wrist uses three 55 g class bus servos (ST3215).
2. **Every stepper joint is "planetary gearbox, then belt".** The gearbox gives most of the reduction in a small volume; the belt moves the motor away from the joint, adds a second reduction stage (×3.6 or ×1.77), and lets the motor sit where its mass hurts least.
3. **Printed shells around stiff cores.** The structural cores of the biceps and forearm are laser-cut aluminium plates (5 mm); printed PETG casings bolt onto them with many M3 screws into heat-set inserts. PETG gives shape, aluminium gives stiffness.
4. **Bought precision where it matters.** Bearings, belts, pulleys on the motor side and one machined shaft at the shoulder are bought or machined; everything else is printed. Several motors, gearboxes and the big tapered bearings were salvaged from an older arm (`BOM.md:12-31`).

::: why
**Why belts after the gearbox instead of a bigger gearbox at the joint.** Three reasons that you can defend with the CAD open: (1) mass placement, the motor goes where it loads the upstream joint least (J3 motor near the shoulder); (2) a second reduction stage for free, which divides the gearbox backlash at the joint by the pulley ratio; (3) a hollow, large-diameter joint is easy to make around a big printed pulley and thin-section bearings, which a motor-on-axis design would not allow. The cost is compliance (belts stretch), tensioning hardware, and one more place for backlash and slip. Alternatives: cycloidal or strain-wave gearboxes directly at the joint (stiffer, near zero backlash, but expensive or hard to print well), or capstan/cable drives (zero backlash, but complex to tension and route).
:::

### 1.3 Joint summary table

| Joint | Actuator | Driver | Reduction chain | Ratio | Bearings | Position feedback | Range in use |
|---|---|---|---|---|---|---|---|
| J1 base | NEMA 17 17HS4401S + MG17 planetary 10:1 (Ø8 output) | MKS SERVO42D, CAN ID 1 | 10 × (145/40), GT2 belt 500 mm, 15 mm wide | 36.25 | 2 × SKF 30213 tapered, back to back, preloaded | motor encoder + AS5600 on the joint (mux ch 5) | −97.48° / +106.09° |
| J2 shoulder | NEMA 23 56 mm (Ø6.35) + EG23 planetary 50:1 (Ø14 output) | MKS SERVO57D, CAN ID 2 | 50 × (53/30), HTD3M belt 20 mm wide | 88.33 | 2 × 6708 in `bearing_holder_v2`; tensioner 3 × 6804 | motor encoder + AS5600 (ch 6) | −94.49° / +94.58° (to recheck) |
| J3 elbow | NEMA 23 56 mm + PLE23/EG23 planetary 10:1 (Ø14) | MKS SERVO57D, CAN ID 3 | 10 × (72/20), HTD3M 375 mm, 10 mm wide | 36 | 2 × 6708; idler 2 × 608 | motor encoder + AS5600 (ch 7) | −121.56° / +117.87° |
| J4 forearm roll | Feetech ST3215 (12 V, 30 kg·cm), ID 4 | Waveshare servo board | direct on the servo horn | 1 | 2 × 6708 | servo internal encoder | ±180° (±178° usable) |
| J5 wrist pitch | ST3215, ID 6 | same | direct, hollow drive plug | 1 | 2 × 6708 in the cheeks | servo internal | −90.36° / +91.86° |
| J6 tool roll | ST3215, ID 5 | same | direct, output flange on the horn | 1 | 6708 per the guide, 6906 per the reprint log (see 2.5) | servo internal | ±180° |

Sources: `mechanics/ASSEMBLY_GUIDE.md:25-46`, `firmware/include/config.h:50-52`, `GUIDE_UTILISATION.md` section 6 (limits), `LLM_HANDOFF_firmware/FIRMWARE_PLAN.md:455-461` (servo IDs).

Watch the servo IDs: **J5 is servo 6 and J6 is servo 5**. They were swapped in the first firmware and corrected by Jibs after a jog test (`FIRMWARE_PLAN.md:463`). An interviewer will not care about IDs, but if you show the config, know why it looks odd.

## 2. Transmissions, joint by joint

### 2.1 Ratio arithmetic

::: theory
**Background: stages in series.** For a chain of reductions, the overall ratio is the product of the stage ratios: $R = \prod_i R_i$. For a timing belt the ratio is exactly the ratio of tooth counts, $R_{belt} = z_{driven}/z_{driver}$, because the belt cannot slip on the teeth (unless it jumps a tooth). A planetary stage with a fixed ring has $R = 1 + z_{ring}/z_{sun}$; the nameplate ratios (10:1, 50:1) are nominal and often slightly off for cheap gearboxes (a "10:1" can be 10.0 or 9.98 depending on tooth counts), which is one reason to count teeth and to measure.

Consequences of a ratio $R$ between motor and joint:

- **Torque** at the joint: $T_{joint} = \eta\, R\, T_{motor}$, with $\eta$ the efficiency of the chain.
- **Speed** at the joint: $\omega_{joint} = \omega_{motor}/R$. In practical units, $\dot q\,[°/s] = 6\, n\,[\text{rpm}] / R$.
- **Resolution**: a motor encoder of $N$ counts per turn gives $360/(N R)$ degrees per count at the joint.
- **Reflected inertia**: the motor rotor inertia appears at the joint as $R^2 J_{rotor}$; the arm inertia appears at the motor as $J_{arm}/R^2$.
- **Backlash** of a stage is divided at the joint by the ratio of all stages that follow it.
:::

Worked numbers for this arm (motor encoder 16 384 counts per turn on the MKS boards, `NOTES_RAPPORT.md:27`):

| Joint | Ratio | Joint speed at 60 rpm | at 150 rpm | Motor-encoder resolution at the joint | One belt tooth at the joint |
|---|---|---|---|---|---|
| J1 | 36.25 | 9.93 °/s | 24.8 °/s | 0.00061° | 360/145 = 2.48° |
| J2 | 88.33 | 4.08 °/s | 10.2 °/s | 0.00025° | 360/53 = 6.79° |
| J3 | 36 | 10.0 °/s | 25.0 °/s | 0.00061° | 360/72 = 5.00° |

The last column matters for debugging: a timing belt that jumps one tooth moves the joint by exactly $360/z_{joint\ pulley}$. Keep it in mind for the J2 slip (section 4.6).

The web app caps the joint speeds slightly lower, 9.4, 3.85 and 9.5 °/s, i.e. 60 rpm minus 5 % (`README.md:221`). J2 is by far the slowest axis because of its 88.33 ratio, and it limits straight lines along X to about 7 mm/s at half speed.

### 2.2 J1, base

**Drive.** A NEMA 17 (17HS4401S per the assembly guide) with an MG17 10:1 planetary gearbox, Ø8 output shaft, carries a bought GT2 40-tooth pulley, 15 mm wide. A closed GT2 belt of 500 mm (250 teeth) drives a **printed** GT2 145-tooth pulley, which is also the preload shaft of the base bearings (`pre_loading_bearingV2`). Centre distance 153.8 mm (`ASSEMBLY_GUIDE.md:25, 33, 36, 39`).

$$R_{J1} = 10 \times \frac{145}{40} = 36.25$$

**Bearings.** Two SKF 30213 tapered roller bearings (65 × 120 × 24.75 mm), mounted in opposition and preloaded by five M8 bolts (85 mm, or threaded rod) through the base plate and the 145T pulley, nylstop nuts in a pocket of the pulley, tightened crosswise "until the axial play is gone, without a hard spot" (`ASSEMBLY_GUIDE.md:30, 172`). Tapered rollers in a back-to-back pair take the arm weight (axial) and the overturning moment of the stretched arm (radial couple) in one compact unit. They are oversized for this arm: they were salvaged ("base conical bearing, salvage on old arm", `BOM.md:31`).

::: pitfall
**The printed pulley is in the preload path.** The five M8 bolts clamp through the PETG 145T pulley. PETG creeps under sustained compressive stress, so the bearing preload will relax with time, and with it the tilt stiffness of the base. If an interviewer asks what you would change: put a steel or aluminium spacer or hub in the preload path and let the printed pulley only carry the belt torque. Also re-check the preload after the first weeks (a torque wrench mark on the nuts helps).
:::

**Tensioning.** The motor sits on `NEMA17_Slider_Mount`, which slides in slots of the frame (4 × M3), pulled by two M4 × 40 tension rods from `Belt_Tension_Anchor`. Tighten the rods, then lock the slider (`ASSEMBLY_GUIDE.md:175-176`). In November the nut pockets of the slider were tightened from 8.40 to 8.15 mm because the M4 nuts turned in them (`REPRINT_LOG.md:43-47`).

**Encoder.** An AS5600 board on `Base_J1_AS5600_Spider_Bracket` above the axis, the magnet in `Base_J1_AS5600_Magnet_Spacer`, a printed spacer that rotates with the turntable (`ASSEMBLY_GUIDE.md:233`). See section 3 for the gap saga.

**Change of 2026-11-18: the 145T pulley grew 4 mm.** The 15 mm belt rubbed against the turntable; the toothed zone was lengthened from 20 to 24 mm upwards, total height 83 → 87 mm, counterbores of the five M8 bolts deepened 15 → 19 mm so the same bolts still fit. Consequence: the whole arm above the base rose 4 mm, and the kinematic model's shoulder height went from 242.68 to 246.68 mm once the part was mounted on 2026-11-25 (`REPRINT_LOG.md:51-59`, `A_FAIRE.md:64`). It is a good example of a mechanical change rippling into software (kinematics, collision model, height guard).

**Range.** J1 has no mechanical stop in the CAD; its range is limited by the cables. The learned limits are −97.48° / +106.09° (`GUIDE_UTILISATION.md` section 6) and Jibs' rule is never more than 360° of travel on any axis (`2026-11-23_05_maillages_et_limites_cad.md:38`).

**Measured.** Backlash 1.73° on average (0.97° to 2.10° along the travel), encoder accuracy 0.71° worst / 0.31° RMS after removing the linear trend, ratio seen by the encoder 36.22 for 36.25 (`README.md:190`). Belt and pulleys checked by hand on 2026-11-25: tight belt, no jumping, no rubbing, no play felt; the remaining suspect for the 1.73° is the 10:1 gearbox (`JOURNAL_2026-11-24_25.md:64`).

### 2.3 J2, shoulder

**Drive.** NEMA 23, 56 mm long, Ø6.35 shaft, with an EG23 50:1 planetary gearbox (Ø14 output) bolted to a laser-cut motor mounting plate (4 × M5 × 20 + nuts) on the turntable. A bought HTD3M 30-tooth pulley, 20 mm wide, Ø14 bore, drives a **printed** HTD3M 53-tooth pulley on the shoulder shaft.

$$R_{J2} = 50 \times \frac{53}{30} = 88.33$$

The 53-tooth pulley caused the first documentation conflict of the project: an old copy of the assembly guide said 42 teeth (ratio 70). The bring-up measurement gave 87 to 89, which matched 53, and Jibs confirmed 53 on the real arm (`FIRMWARE_PLAN.md:550`).

**Shaft and bearings: the November redesign.** The first shoulder used two printed spindles (`Shoulder_Spindle_A` on the biceps side and `Shoulder_Spindle_B` carrying the pulley), clamped together through the bearings by 3 × M4 × 25. On 2026-11-10 they were replaced by a **machined shaft** (`new_shaft`, 150 mm long, Ø20 end), a new printed 53T pulley with a Ø20.2 bore and a 7.8 mm lip on the inner ring of the 6708 bearing, and two printed **clamp collar halves** (`Shoulder_J2_Clamp_Collar_Half_x2`) tightened on the Ø20 shaft by 2 × M5 × 25 + nuts and bolted to the pulley by 4 × M5 × 16 (`REPRINT_LOG.md:13-14, 28-29`). The biceps bolts to the shoulder with 5 × M6 × 16 (`REPRINT_LOG.md:15`). Two 6708 bearings sit in `bearing_holder_v2`, which bolts to `motor_mount` on the turntable.

The repo does not say what the machined shaft is made of, who machined it, or whether it has a flat or a key. **You must know this before the interview**, because it decides the torque path of the shoulder (section 4.6).

**Tensioner.** An eccentric cam idler: three 6804 bearings (20 × 32 × 7) in `Idler_Sleeve` (a Ø36 roller) on the Ø20 journal of `Cam_Core`, closed by `Cam_Cap`, fixed by one M4 × 45 into an insert of the bearing holder. The cam has a 5 mm eccentricity and 22 mm flats to turn it with a spanner; its range moves the belt path from 338.6 to 345.8 mm (`ASSEMBLY_GUIDE.md:184-185`). The guide notes that a 338 mm belt is 0.6 mm too short in theory and only goes on by stretching it, rolling it onto the 53T pulley by turning the motor. In reality HTD3M belts come in multiples of 3 mm: the BOM lists a 113-tooth belt, i.e. 339 mm (`BOM.md:39`).

**Encoder.** A magnet cap (`Shoulder_J2_Magnet_Cap`) fits over the Ø20 end of the shaft, which sticks out of the collar by 1.5 mm: Ø20.2 × 1.5 centring recess, Ø24 × 3 disc, Ø4.25 × 2.1 magnet pocket; the AS5600 sits on a round Ø36 platform of `Shoulder_J2_AS5600_Encoder_Bracket`, which hangs off the bearing holder (`REPRINT_LOG.md:18-19`).

**Range.** Learned limits −94.49° / +94.58° (probably stopped by the old 100° software ceiling, not by a real stop, `FIRMWARE_PLAN.md:392`). CAD first contact ±100.5°, so the firmware ceiling is now ±95° (`config.h:38-41`). The zero of J2 was found 25° wrong on 2026-11-24, so the learned limits are physically shifted by 25° and must be re-checked at the ends of travel (`A_FAIRE.md:44`).

**Measured.** About 2° of backlash at bring-up (the joint moved 1.9° with the motor held, `FIRMWARE_PLAN.md:373`), about 3° in the sweep, seen as a step when the arm crosses vertical because gravity keeps the backlash on one side (`README.md:191, 196`). One slip of 9.6° under load at 55° (section 4.6).

### 2.4 J3, elbow

**Drive.** NEMA 23 56 mm + 10:1 planetary (PLE23 or EG23 depending on the document), Ø14 output, on the 5 mm aluminium biceps plate, inside `NEMA23_Gearbox_Housing`. A bought HTD3M 20-tooth pinion, 10 mm wide, drives a printed 72-tooth pulley which is also the elbow spindle (`Elbow_J3_Spindle_Turntable`). Closed belt HTD3M 375 mm (125 teeth), 10 mm wide, centre distance 115 mm, tensioned by an idler made of two stacked 608 bearings on an M8 axle in a slot (`ASSEMBLY_GUIDE.md:27, 32, 35`).

$$R_{J3} = 10 \times \frac{72}{20} = 36$$

**Bearings and preload.** Two 6708 at the elbow. `Forearm_Output_Flange` (4 × M4 × 20 into the spindle) on one side and `Elbow_Preload_Cap` (4 × M4 × 16) on the other each have a Ø39.85 × 1 mm spigot that centres in the bearing inner ring, with 1 mm of air to the spindle, so that the Ø42.75 lips clamp the inner rings: tightening the screws preloads the pair axially (`ASSEMBLY_GUIDE.md:192`). The magnet sits in the preload cap.

**Measured.** The best joint of the arm: backlash 0.22° on average (0.03° to 0.48°), encoder accuracy 0.91° worst / 0.40° RMS, ratio seen by the encoder 36.06 for 36 (`README.md:192`). Note that this sweep predates the move of the J3 magnet on 2026-11-24, so it must be redone (`README.md:197`).

**Range.** −121.56° / +117.87° learned; CAD first contact −135.5° / +135°, ceiling ±130°.

::: pitfall
**The J3 ratio story (behavioural gold).** At bring-up the elbow ratio was "measured" with the joint encoder over a short travel and found to be 37.8. The firmware used it, and the first demo stopped at move 15 with a 7.12° disagreement between motor and encoder on a 95° elbow move. The design value 36 (10 × 72/20) was in the assembly guide all along, and Jibs remembered 72 teeth. With 36, the end-of-move corrections dropped from 7 to 8° to 2.4 to 2.6°, and the sweep of 2026-11-24 later found 36.06 (`FIRMWARE_PLAN.md:536, 550-551`, `JOURNAL_2026-11-17_18.md:66, 76`). Lesson: a ratio is a mechanical fact, count the teeth; a measurement over a few degrees with a 12-bit encoder whose magnet is too far is dominated by encoder error (one count is 0.088°, 1 % of a 9° move).
:::

### 2.5 J4, J5, J6: the wrist

All three are Feetech ST3215 bus servos, 12 V, 30 kg·cm stall (2.94 N·m) per the C047 datasheet cited in `software/research/st3215.md:142`. They are "direct": the joint is bolted to the servo horn, with the joint loads taken by separate bearings so that the servo output shaft only sees torque. The internal gear ratio of the servo is not documented in the repo.

**J4, forearm roll.** The servo sits in `ST3215_Servo_Cradle` inside the forearm casing, held by a 3 mm retainer plate. `Spindle_Tension_Cap` is screwed to the metal horn (4 × M3 × 16 into the horn, tapped M3 by hand from Ø2.5). The roll spindle turns in two 6708 bearings; three M3 × 16 between the spindle and the cap pull the two halves together and preload the pair, keeping a 2 mm gap between the halves so the preload is set by the screws, not by contact (`ASSEMBLY_GUIDE.md:197-203`). Friction from this preload is real: the J4 servo stops 0.6° to 0.9° short of its target with 6 to 9 % load, which caused a false "stall" alarm at bring-up (`FIRMWARE_PLAN.md:481`).

**J5, wrist pitch.** `Yoke_Base` (the fork, *fourche*) bolts to the roll spindle (4 × M4 × 10), two cheeks (*joues*) carry one 6708 each, and the knuckle (*noix*, `Knuckle_Body`) holding the J5 servo pivots between them. On the right, `Hollow_Drive_Plug` couples the J5 horn (4 × M3 × 20, tightened last) to the right cheek; on the left, a passive preload plug and a thrust spacer. Preload of the pair: `Left_Outer_Bearing_Cap` with 6 countersunk M3 × 10, tightened crosswise "until the play is gone, without closing the whole 0.47 mm gap" (`ASSEMBLY_GUIDE.md:205-213`). Clearance between knuckle and fork was increased to 1.5 mm on 2026-11-04 (`REPRINT_LOG.md:8`).

**J6, tool roll.** Servo in `Tool_Carrier`, `Tool_Output_Flange` on the J6 horn (4 × M3 × 12, which also sets the J6 preload), tool interface on a 40 mm bolt circle with 4 × M3 inserts (`ASSEMBLY_GUIDE.md:125-126`).

::: pitfall
**Documentation conflict on the J6 bearing.** The assembly guide counts 9 × 6708 including 3 at the wrist, but the reprint log of 2026-11-08 says the tool carrier and output flange were redrawn for a **6906** (30 × 47 × 9; pocket Ø47.25 × 9, shaft Ø29.8) (`REPRINT_LOG.md:9, 12`). The Cowork audit raised the same question and it was never answered in the repo (`2026-11-18_02_audit_markdown_et_export_stl.md:48`). Check on the arm which one is mounted.
:::

**Servo range.** A ST3215 counts 0 to 4095 over one turn but cannot cross from 4095 to 0 in position mode, so the usable range is about ±178° around the middle of its scale. All three were "recentred" on 2026-11-24 (a register offset written in the servo so that "wrist straight" reads 2048) (`GUIDE_UTILISATION.md` section 6). J5 is limited mechanically: CAD first contact of the knuckle with the fork at −99° / +98°, firmware ceiling 93° (`firmware_servos/include/config.h:27-33`).

**Known CAD defect.** On `Wrist_J5_Hollow_Drive_Plug` the four horn screw holes are closed by a 0.12 mm skin in the CAD; the fix was never decided (`mechanics/3dprint/TO_PRINT.md:61`). On a print this is a membrane you pierce with the screw, but it is the kind of detail an interviewer may ask about if you show the part.

### 2.6 How the ratios were verified

| Joint | Design | Bring-up, 1 motor turn (2026-11-17) | Bring-up, 3 motor turns | Full sweep (2026-11-24) |
|---|---|---|---|---|
| J1 | 36.25 | 37.2 | not done | 36.22 |
| J2 | 88.33 | 89.0 | 87.2 | not conclusive (backlash step) |
| J3 | 36 | 37.9 | 37.8 | 36.06 |

Sources: `FIRMWARE_PLAN.md:262-266, 289`, `README.md:188-192`.

The early values are 1 to 5 % off because a one-turn motor move is only 4° to 10° at the joint, i.e. 46 to 110 AS5600 counts, and the magnets were far from the chips at the time. The full sweep fits a line through about 40 points over 200° and removes most of that error. The firmware now uses the design values (`config.h:42-52`), computed from the tooth counts in the CAD and the gearbox ratios. They are settled: the full sweep confirms J1 and J3 to better than 0.2 %, and J2's bring-up measurement (87 to 89) brackets 88.33, with the 53-tooth pulley checked on the arm. A wrong gearbox ratio (the only part not taken from the CAD) would show up as a percent-level slope error in the sweep, and none is seen. The 7° divergence seen on J3 on 2026-11-18 was the encoder (magnet too far), not the ratio.

### 2.7 Belt geometry (whiteboard material)

::: theory
**Background: open belt length.** For two pulleys of pitch diameters $d$ and $D$ at centre distance $C$:

$$L \approx 2C + \frac{\pi}{2}(D + d) + \frac{(D-d)^2}{4C}$$

The pitch diameter of a timing pulley is $d = z\,p/\pi$, with $p$ the belt pitch (2 mm for GT2, 3 mm for HTD3M). An idler adds path length, which is how a tensioner works: it lengthens the path the belt must follow until the belt is tight.
:::

Worked example, J1: $d = 40 \times 2/\pi = 25.46$ mm, $D = 145 \times 2/\pi = 92.31$ mm, $C = 153.8$ mm.

$$L = 307.6 + \frac{\pi}{2}(117.77) + \frac{66.85^2}{615.2} = 307.6 + 185.0 + 7.3 = 499.9\ \text{mm}$$

which matches the 500 mm belt. J3: $d = 19.10$, $D = 68.75$, $C = 115$ mm gives 373.4 mm without the idler, so the 375 mm belt leaves about 1.6 mm of path for the idler to take up, consistent with the guide's "≈376 mm with the idler" (`ASSEMBLY_GUIDE.md:228`). Wrap angle on the small pulley also matters (fewer teeth in mesh means a lower torque before the belt jumps); idlers on the slack side increase it.

## 3. Encoders and magnets: the mechanical side

The electronics of the AS5600 (I²C, multiplexer, status bits) are in the Electronics section. Here: how the magnets are held and why their distance was such a struggle.

### 3.1 How each magnet is mounted

| Joint | Magnet carrier (rotates with the joint) | Sensor carrier (fixed) |
|---|---|---|
| J1 | `Base_J1_AS5600_Magnet_Spacer`, a printed spacer with a Ø30 barrel and a Ø4.25 × 2 pocket | `Base_J1_AS5600_Spider_Bracket` above the axis |
| J2 | `Shoulder_J2_Magnet_Cap`, fitted over the Ø20 end of the machined shaft | `Shoulder_J2_AS5600_Encoder_Bracket` on the bearing holder, Ø36 platform |
| J3 | `Elbow_J3_Preload_Cap`, the cap that preloads the elbow bearings | `Elbow_J3_AS5600_Holder` on the biceps casing |

All magnets are diametrally magnetised Ø4 × 2 mm discs, glued in their pockets. The pockets had to be opened from Ø4.0 to Ø4.25 because the magnets did not fit (`REPRINT_LOG.md:18, 20-21`): printed holes come out undersized (see section 6.6).

The research note warns that a Ø4 × 2 magnet is smaller than the usual Ø6 × 2.5 mm recommended for this family of sensors, and that whether it gives the 30 to 90 mT window at the chip was never confirmed (`software/research/as5600_calibration.md:26, 46`).

### 3.2 The gap saga, dated

| Date | What was done | AGC read (0 to 128, target 40 to 90) |
|---|---|---|
| 2026-11-17 | First reading. Gap measured on J1: 8 mm for 1.5 mm targeted | 128 on all three, "field too weak" flag (`FIRMWARE_PLAN.md:43, 254`) |
| 2026-11-18 | Holders lengthened by 2 mm on all three; J1 variants +3 and +5 mm modelled (`REPRINT_LOG.md:31-41`) | |
| 2026-11-23 | Mounted: J1 the +5 mm variant, J2 and J3 the +2 mm caps | J1 5 to 7, J2 6 to 7, J3 2: **now too close**; on J2 the magnet almost touches the chip (`REPRINT_LOG.md:69-71`) |
| 2026-11-23 | Shorter holders drawn: J1 18.25 mm (−0.75), J2 5.4 mm (−1), J3 13 mm (−1) | |
| 2026-11-24 | J3 magnet moved, zero redone | J3 72 (good) |
| 2026-12 (open) | J1 and J2 still to move back by 0.5 to 1 mm | J1 5, J2 7 (`A_FAIRE.md:17`) |

::: theory
**Why the gain jumps from one extreme to the other.** The AS5600 automatic gain control (AGC) raises its gain when the field is weak and lowers it when the field is strong, so a low AGC means "too close". On its axis, a small magnet behaves like a dipole once you are a few diameters away: the field falls roughly as $B \propto 1/d^3$. Going from 3 mm to 1.5 mm multiplies the field by about 8. Close to the magnet the law is softer, but the response remains very steep: a millimetre is the difference between "too weak" and "saturated". That is exactly what happened here, and why the guide says "a few millimetres more made it swing from one extreme to the other" (`GUIDE_UTILISATION.md:320`).
:::

::: pitfall
**Mistake / lesson learned: fixed-length printed holders for a parameter you cannot predict.** Each attempt cost a reprint, a re-assembly and a full re-zero. Better: an adjustable holder (a fine thread, a slotted bracket, or a stack of thin shims) so the gap can be dialled in while reading the AGC live, then locked. Also, the inconsistency between "8 mm measured" and "+5 mm is now too close" suggests the first gap measurement was wrong, or that the spacer does not move the magnet as intended. Know the actual gaps on your arm before the interview, measured with feeler gauges.
:::

### 3.3 What the gap does not tell you

The AGC only says how strong the field is. Accuracy depends mostly on **centring and tilt** of the magnet relative to the chip. An off-centre magnet gives an angle error that is mostly a first harmonic, one sine period per joint revolution (TI SBAA539, cited in `ENCODERS_AND_CALIBRATION.md:59`). On printed parts, 0.1 to 0.2 mm of eccentricity is normal, so errors of the order of a degree are expected, far above the 0.088° LSB. The sweep measured 0.71° (J1) and 0.91° (J3) worst-case after removing the linear trend. Jibs decided on 2026-11-25 to stop checking the centring by eye and to build a per-joint correction table from the sweep (average of the two directions as a function of angle), applied in the main firmware (`A_FAIRE.md:54, 65`).

A different failure mode is a magnet holder that rotates on its shaft: the zero then drifts and no table can fix it. On 2026-11-24 the J2 zero was found 25° off; the cause was never established, and one hypothesis is that the J2 magnet cap turned on the shaft (`GUIDE_UTILISATION.md` section 6). A witness mark (paint pen line across cap and shaft) would answer that question in one glance.

## 4. Static torque sizing

### 4.1 Method

::: theory
**Background: gravity torque on a serial arm.** For a joint with a horizontal axis, the gravity torque is the sum over every mass downstream of that joint of its weight times the horizontal distance from the joint axis to its centre of mass:

$$T_g = g \sum_i m_i\, x_i$$

The worst case is the arm stretched horizontally, where every horizontal lever arm is maximal. For a two-link planar model with link masses $m_1$, $m_2$ at their mid-lengths, a lumped wrist mass $m_w$ at the wrist centre and a payload $m_p$ at the flange:

$$T_{J2} = g\left[m_1 \frac{L_1}{2} + m_2\left(L_1 + \frac{L_2}{2}\right) + m_w (L_1 + L_2) + m_p (L_1 + L_2 + L_3)\right]$$

$$T_{J3} = g\left[m_2 \frac{L_2}{2} + m_w L_2 + m_p (L_2 + L_3)\right]$$

The motor must then deliver $T_{motor} = T_g/(\eta R)$, where $\eta$ is the efficiency when lifting (a planetary stage is roughly 0.9 to 0.95 per stage, a belt 0.95 to 0.98). Dynamic torque $J\ddot q$ is added on top; at the accelerations used here it is negligible (section 4.3).
:::

**The masses are not in the repo.** The Fusion materials are wrong (printed parts declared as steel), so the CAD mass properties were deliberately not exported (`webapp/modele/geometrie_cad.json:1978`). The only mass figures in the repo are the assumptions of the October design notes: upper arm 1.5 kg, forearm 1.0 kg, wrist 0.8 kg, gripper 0.3 kg, "confirm by weighing" (`software/_archive_conception_2026-10/REQUIREMENTS.md:36`). The numbers below use those assumptions. **Before the interview, weigh the biceps, forearm and wrist assemblies (or fix the materials in Fusion and read Inspect → Mass Properties) and redo the table.**

### 4.2 Worked example with labelled assumptions

| Symbol | Value | Status |
|---|---|---|
| $L_1, L_2, L_3$ | 0.200, 0.2365, 0.1007 m | from the CAD (`cinematique.py:29-31`) |
| $m_1$ biceps (incl. J3 motor and gearbox) | 1.5 kg at $L_1/2$ | **assumption** (October notes) |
| $m_2$ forearm (incl. J4 servo) | 1.0 kg at $L_1 + L_2/2$ | **assumption** |
| $m_w$ wrist (J5, J6 servos, knuckle, fork) | 0.8 kg at the J5 axis | **assumption** |
| $m_p$ payload | 0, 0.5, 1.0 kg at the flange | case study |
| $\eta$ | 0.80 (J2: 2-stage planetary + belt), 0.85 (J3) | **assumption** |

Results ($g = 9.81$ m/s²):

| Case | $T_{J2}$ (N·m) | $T_{J3}$ (N·m) | J2 motor torque (N·m) | J3 motor torque (N·m) |
|---|---|---|---|---|
| no payload | 8.0 | 3.0 | 0.11 | 0.10 |
| 0.5 kg | 10.7 | 4.7 | 0.15 | 0.15 |
| 1.0 kg | 13.3 | 6.3 | 0.19 | 0.21 |

Detail for J2 without payload: $1.5 \times 9.81 \times 0.100 = 1.47$; $1.0 \times 9.81 \times 0.318 = 3.12$; $0.8 \times 9.81 \times 0.4365 = 3.43$; total 8.0 N·m. Motor side: $8.0/(0.80 \times 88.33) = 0.113$ N·m.

A refinement you should be ready to discuss: the J3 motor and its gearbox (probably over 1 kg together) are not at the biceps mid-length but closer to the shoulder (115 mm belt centre distance from the elbow, so roughly 85 mm from J2 if the belt runs along the biceps; check in the CAD). Placing a 1.3 kg block at 85 mm instead of spreading it adds about 1.1 N·m to J2, i.e. $T_{J2} \approx 9$ N·m. Placing it *behind* the shoulder axis would have turned it into a counterweight (section 4.8).

### 4.3 Compare with what the motors can give

**Not documented in the repo:** the holding torque, rated current, resistance and inductance of the salvaged motors, and the efficiency and rated output torque of the salvaged gearboxes. Even the NEMA 17 rated current is still on the to-do list ("read the label", `A_FAIRE.md:20`). Typical catalogue values for the frame sizes, **to be replaced by the labels**: a 17HS4401S is around 0.4 N·m holding at 1.7 A; a 56 mm NEMA 23 is around 1.0 to 1.3 N·m.

With those typical values, the static margin at the motor is roughly 10× on J2 and J3 (1.2 N·m available for 0.11 N·m needed). Two things reduce it in practice:

1. **The gearbox output rating.** A budget 50:1 planetary on a NEMA 23 might be rated for something like 10 to 20 N·m at its output; with $T_{J2} = 8$ to 13 N·m at the joint, the gearbox output sees $T_{J2}/1.77 = 4.5$ to 7.5 N·m, comfortable if the rating is in that range. Check the datasheet or the nameplate.
2. **Torque at speed** (next section).

Dynamic torque is negligible at the current settings. The MKS ramp at `acc = 2` is $20000/(256-2) = 78.7$ rpm/s at the motor (`config.h:121-124`), i.e. $78.7 \times 6/88.33 = 5.3$ °/s² = 0.093 rad/s² at J2. With an arm inertia about J2 of roughly $\sum m_i x_i^2 \approx 0.27$ kg·m² (same assumed masses), the inertial torque is $0.27 \times 0.093 = 0.025$ N·m, 300 times less than gravity. So any failure at these speeds is about static torque capacity, torque-speed, protection or slip, not about acceleration.

### 4.4 Why a stepper loses torque with speed

::: theory
**Background: the stepper torque-speed curve.** A hybrid stepper is a two-phase permanent-magnet synchronous motor with many pole pairs ($N_r = 50$ rotor teeth for a 1.8° motor). Per phase:

$$v = R\,i + L\frac{di}{dt} + e, \qquad e = k_e\,\omega_m \sin(N_r \theta)$$

Torque is $T = k_t\, i$ (in SI units $k_t = k_e$ for this idealised model). The driver has a fixed bus voltage $V$ (24 V here). At standstill it can push any current up to its limit. At speed two things fight it:

1. **Inductance.** The electrical frequency is $\omega_e = N_r\,\omega_m$; at 150 rpm, $\omega_m = 15.7$ rad/s and $\omega_e = 785$ rad/s. The winding impedance becomes $|Z| = \sqrt{R^2 + (\omega_e L)^2}$, which for a few millihenries is several ohms.
2. **Back-EMF.** The motor generates $E = k_e\,\omega_m$, which subtracts from the voltage available to drive current.

A crude upper bound on the current the driver can force is

$$I_{max}(\omega) \approx \frac{V - k_e\,\omega_m}{\sqrt{R^2 + (N_r\,\omega_m L)^2}}$$

As long as $I_{max}$ exceeds the current setting, torque is flat; above the **corner speed** it falls, roughly like $1/\omega$, and the motor stalls or (open loop) loses steps when the available torque drops below the load. Higher bus voltage, lower inductance and lower $k_e$ (low-impedance, high-current motors) push the corner speed up. A closed-loop FOC driver like the MKS boards does not change the physics: it controls the current vector optimally, but it is still bounded by the bus voltage.
:::

Illustration with two **invented** NEMA 23 motors of similar holding torque, at 24 V (crude model, phasors aligned, so pessimistic):

| Motor | 60 rpm | 150 rpm | 300 rpm |
|---|---|---|---|
| A: low impedance (2.8 A, 0.9 Ω, 2.5 mH, $k_t$ 0.45) | 100 % of rated torque | 100 % | 87 % |
| B: high impedance (1.0 A, 5 Ω, 15 mH, $k_t$ 1.2) | 100 % | 40 % | 0 % |

The motor label decides which world you are in. One data point: a winding pair was measured at about 0.9 Ω at bring-up (`FIRMWARE_PLAN.md:47`), which points to a low-impedance motor like A, but the repo does not say which motor that was.

### 4.5 The J2 "falls at 150 rpm" incident

**Facts** (`FIRMWARE_PLAN.md:369, 377`, `JOURNAL_2026-11-17_18.md:45`, `GUIDE_UTILISATION.md:309`):

- On 2026-11-18 the jog mode was extended to 45° steps, and steps above 5° ran at 150 rpm instead of 60 (Claude's change, not tested under load).
- In heavily loaded poses, J2 did not hold during a 45° step at 150 rpm and the arm fell. Small steps at 60 rpm were fine. According to Jibs nothing jumped in the transmission.
- Everything was capped back to 60 rpm (`config.h:82-91, 117-119`). Not retried since. Cause not established.
- Around the same time, the J2 motor counter twice shifted by about 46° (11.2 motor turns, i.e. almost exactly one 45° step, which is 11.04 motor turns) relative to the joint encoder, once in each direction, then came back within 1° (`FIRMWARE_PLAN.md:378`).
- Jibs had raised the J2 board current ceiling to 5200 mA, the board maximum (`GUIDE_UTILISATION.md:340`). In SR_vFOC the current is self-adaptive and `Ma` is only a ceiling; "Hold Ma" has no effect (`FIRMWARE_PLAN.md:376`).

**Ranking the explanations** (this is reasoning, not measurement):

1. **Driver protection or driver reset.** The MKS boards have stall / position-error protection that can release the shaft; the "Protect" setting of board 2 was never read (`2026-11-18_02_audit_markdown_et_export_stl.md`, section 5). A counter offset equal to one full step move fits a board that lost or reset its position count, not a belt (a belt slip would not come back to the original value within 1°). This is the most consistent explanation and the cheapest to check: read the menu, log board restarts.
2. **Torque collapse with speed.** Plausible only if the J2 motor is a high-inductance type (motor B above). At 150 rpm the J2 joint moves at only 10 °/s, so the extra torque needed for motion is negligible (section 4.3): the question is purely what the motor can deliver at 150 rpm. Read the label, compute the corner speed.
3. **Mechanical slip downstream of the motor** (clamp collar, pulley set screw, belt jump). Possible in principle (section 4.6), but it would not explain a counter offset that later returns to zero.

::: pitch
**How to say it in the interview (30 s).** "At bring-up, J2 dropped during fast 45° jog steps in loaded poses, at 150 rpm, while small steps at 60 rpm were fine. A quick static check says the motor has about ten times the torque needed, and the dynamic torque at our accelerations is negligible, so it isn't simply 'the motor is too weak'. The candidates are the driver's stall protection releasing the shaft, the torque-speed curve if the salvaged motor has a high inductance, or a slip in the shoulder. We capped everything at 60 rpm, where it always holds, and the next step is to read the motor label and the driver's protection setting rather than guess."
:::

### 4.6 The J2 slip of 9.6°

**Facts** (`GUIDE_UTILISATION.md:330`, `README.md:196`, `A_FAIRE.md:18`): during the sweep of 2026-11-24, at J2 = 55° (arm leaning), the shoulder dropped by itself by 9.6° in about one second, between two steps, while the motor counter did not change. So the slip is between the motor encoder and the joint encoder. Once in the whole sweep. Belt tension and pulleys checked by Jibs on 2026-11-25: nothing abnormal. Decision: treat it as a one-off unless it happens again, stop and record angle and load if it does.

**The torque path of the shoulder**, from the motor to the biceps:

```text
motor shaft --(key/flat?)--> EG23 50:1 --(Ø14 bore, set screw?)--> 30T pulley
   --> HTD3M 20 mm belt (eccentric idler) --> 53T PETG pulley
   --(4 x M5 into inserts)--> PETG clamp collar halves
   --(friction on Ø20 shaft, 2 x M5 clamp)--> machined shaft
   --(5 x M6)--> biceps
```

(The interfaces marked "?" and the shaft-to-collar joint are not described in the repo: check in the CAD and on the part.)

Every arrow is a candidate. Two quick calculations narrow it down:

**Belt tooth jump.** One tooth on the 53T pulley is $360/53 = 6.79°$ of joint rotation. 9.6° is not a multiple of 6.79°, but $6.79° + 2.8° \approx 9.6°$, and the shoulder has about 3° of backlash. So "one tooth jumped, then the backlash was taken up on the other side" is arithmetically possible. A jump is a sudden event, though, while the slip took about one second.

**Friction clamp capacity.** If the collar transmits the torque by friction on a smooth Ø20 shaft, its capacity is roughly (two half-collars, two screws of preload $F$ each, uniform pressure):

$$T_{slip} \approx \mu \cdot 2\pi F \cdot r$$

With $r = 10$ mm, $\mu = 0.2$ (PETG on steel, **assumption**) and $F = 0.5$ to 1 kN per screw (an M5 can be tightened much harder in steel, but the PETG under the head and nut crushes and creeps, so the effective preload is limited, **assumption**): $T_{slip} \approx 6$ to 13 N·m. The estimated gravity load at J2 is 8 to 10 N·m (section 4.2). The two are of the **same order**: a creeping PETG clamp on a smooth shaft is a credible cause of a slow slip under load, and it would be invisible to "check belt tension and pulleys".

::: pitfall
**What to do about it (what an experienced engineer would say).** Put witness marks across every interface of the shoulder train (motor pulley to shaft, collar to shaft, collar to pulley, cap to shaft) so the next slip localises itself. Then make the critical joint positive rather than frictional: a flat or a key on the machined shaft, a steel collar instead of a printed one, or bolt the pulley to a flange of the shaft. Never rely on friction through a printed part for a gravity-loaded joint: PETG relaxes.
:::

### 4.7 The wrist servos

ST3215 stall torque 30 kg·cm = 2.94 N·m at 12 V, stall current 2.7 A (`software/research/st3215.md:142`). Servos are usually good for about a third of stall continuously (the October notes assume about 1 N·m continuous, labelled as unverified, `REQUIREMENTS.md:36`).

Worst case for J5 is the tool horizontal: a 0.5 kg payload at 0.1 m is already 0.49 N·m, plus the J6 servo and flange. That is why the October design limited the continuous wrist payload to about 0.5 to 0.8 kg unless J5 gets a reduction stage or a bigger servo (STS3250 considered, `OPEN_QUESTIONS.md:26`). The arm has no gripper yet; the fourth ST3215 bought for one is unused (`FIRMWARE_PLAN.md:455`).

### 4.8 No brake, no counterbalance, back-drivable gearboxes

- **No counterweight and no spring.** Nothing in the CAD exports or the docs mentions gravity compensation. J2 and J3 hold the full gravity torque with motor current, permanently, which is why the holding rule (*règle de tenue*) exists (`FIRMWARE_PLAN.md:335-365`).
- **The gearboxes are back-drivable.** Planetary stages with these ratios are not self-locking: when the 24 V is cut, J2 and J3 fall (`GUIDE_UTILISATION.md`, section 2, rule 2). This happened for real at bring-up, when the first firmware released the motors at start-up (`JOURNAL_2026-11-17_18.md:41`).
- **Thermal side effect.** A motor holding a load in closed loop draws current continuously. With the J2 ceiling at 5200 mA and the motor mount printed in PETG (glass transition around 80 °C), motor temperature during long holds should be measured; it never was in the repo.

::: why
**Options and their trade-offs** (to discuss, none implemented):

| Option | Effect | Cost |
|---|---|---|
| Tension spring or gas spring on J2 | cancels most of the gravity torque; a "zero-length" spring arrangement balances a single link exactly at every angle | extra parts, the balance is only exact for one load and one J3 pose |
| Counterweight behind J2 (e.g. move the J3 motor behind the shoulder axis) | uses mass that is already there | more inertia about J1 and J2 |
| Brake on J2 (spring-applied, released by power) | arm stays put on E-stop and power loss | cost, wiring, a brake-control output |
| Worm gear or very high ratio | self-locking | low efficiency, low speed, backlash |
| Gravity feed-forward in the controller | less tracking error | needs a mass model (masses not measured) |
:::

## 5. Stiffness, backlash and compliance

### 5.1 Definitions and how the sweep separates them

::: theory
**Background.**

- **Backlash** (*jeu*) is a dead band: over a small range of input motion, the output does not move at all (clearance between gear teeth, between belt teeth and pulley grooves, in a loose set screw). It shows as a direction-dependent offset: forward and backward curves are shifted by a constant.
- **Compliance** (inverse of stiffness) is elastic: the output deflects in proportion to the load ($\Delta\theta = T/k$). It depends on the torque, so on a gravity-loaded joint it depends on the pose.
- **Hysteresis** from friction looks like backlash on a plot but depends on friction, not clearance.

With two encoders per joint (motor side and joint side), a slow sweep forward and backward gives, at each angle, the error forward $e_f$ and backward $e_b$. Their difference is backlash plus friction hysteresis; their average is the encoder error plus any compliance that does not change sign. That is what `tools/balayage_encodeurs.py` computes.
:::

**Referring backlash to its source.** Backlash in a stage is divided at the joint by the ratio of everything after it. The motor encoder is upstream of the gearbox, so gearbox backlash shows up in the sweep.

| Joint | Joint backlash measured | Ratio after the gearbox (pulleys) | Equivalent at the gearbox output if all of it were there |
|---|---|---|---|
| J1 | 1.73° | 145/40 = 3.625 | 6.3° |
| J2 | about 3° | 53/30 = 1.77 | about 5.3° |
| J3 | 0.22° | 72/20 = 3.6 | 0.8° |

A healthy budget planetary is usually specified well under 1° at the output (October notes, labelled as background knowledge, `ENCODERS_AND_CALIBRATION.md:90`). J3 fits that. J1 and J2 do not: either their salvaged gearboxes are worn, or most of the backlash sits elsewhere (pulley on its shaft, printed pulley on its hub, or, for J2, elastic deflection under a torque that flips sign at vertical). This is a good line of reasoning to show an interviewer, and it says what to measure next: lock the joint, rock the motor-side pulley by hand with a dial indicator, and you have the gearbox alone.

### 5.2 Belt stretch on J2 (order of magnitude)

A gravity torque of 8 N·m at the 53T pulley (pitch radius $r = 53 \times 3/(2\pi) = 25.3$ mm) means a tension difference of $\Delta F = T/r = 316$ N between the belt spans. A span of length $\ell$ with axial stiffness $EA$ stretches by $\Delta x = \Delta F\,\ell/EA$. With spans of about 107 mm (the centre distance that gives a 339 mm belt without idler) and $EA$ = 30 to 60 kN for a 20 mm glass-cord HTD3M belt (**assumption**, take the specific stiffness from the belt datasheet):

$$\Delta\theta = \frac{\Delta x}{r} \approx 0.6° \text{ to } 2.6°$$

depending on $EA$ and on whether the pre-tension is high enough for both spans to share the load (which halves the deflection). So the belt alone can account for a good part of the J2 "backlash" seen in the sweep, and this part grows with load and payload. Higher pre-tension (both spans working), a wider or steel-cord belt, or shorter spans increase the stiffness.

### 5.3 PETG creep and preload relaxation

PETG is a thermoplastic below its glass transition: under a constant stress it keeps deforming slowly (creep), and a bolted joint through PETG loses preload over time (relaxation). In this arm, PETG is in the preload path of: the J1 tapered bearings (145T pulley), the J2 clamp collar, every bearing preload cap (J3 preload cap, J4 tension cap, J5 outer bearing cap) and all screws into heat-set inserts. Practical consequences: re-check preloads after some days, prefer metal spacers in the clamped stack, use large washers to spread the load, and prefer positive (shape) connections over friction for torque.

### 5.4 The J1 oscillation at 6.5 to 7 Hz

This is the main open problem of the arm. The control-side investigation is in the Control section; here is the mechanical reading.

**Facts** (`JOURNAL_2026-11-24_25.md:29-35`, `README.md:209-210`):

- J1 oscillates at 6.5 to 7 Hz when it turns slowly (3 to 6.5 °/s) **with the arm stretched**. It fades towards 7.5 °/s.
- The frequency does not depend on speed; the amplitude is proportional to speed. J1 almost stops on every cycle (26 % of samples without progress at 3 °/s).
- It is **absent with the arm vertical**, same J1 speeds.
- Amplitude at the joint encoder 0.062° to 0.125°; at the motor about half (0.033° to 0.065°). Both the motor board and the transmission yield.
- Raising the J1 current ceiling from 1600 to 3000 mA changed nothing.
- At the tool: about ±0.55 mm along the line at half speed, ±1 mm at full speed.
- Present in every firmware version of the day: no software change created or removed it.
- Mechanical check by Jibs on 2026-11-25: belt well tensioned, no jumping, no needless friction, no play felt by hand. "Visible mechanics ruled out" (`JOURNAL_2026-11-24_25.md:64`).

::: theory
**Background: a single-mode torsional resonance.** Model the stretched arm as an inertia $J$ about the J1 axis connected to the motor through a torsional spring $k$ (belt + gearbox + printed parts + the driver's own position-loop stiffness). The undamped natural frequency is

$$f_n = \frac{1}{2\pi}\sqrt{\frac{k}{J}}$$

Stretching the arm moves mass away from the axis: $J = \sum m_i r_i^2$ grows with the square of the radius. Folding the arm up reduces $J$ several-fold and raises $f_n$, which can move the mode out of the band where it is excited or into a range where it is well damped.
:::

**Worked example (assumed masses of section 4.2).** Arm stretched horizontally:

$$J \approx 1.5 \times 0.100^2 + 1.0 \times 0.318^2 + 0.8 \times 0.4365^2 \approx 0.27\ \text{kg·m}^2$$

For $f_n = 6.75$ Hz the implied stiffness is

$$k = J (2\pi f_n)^2 = 0.27 \times 42.4^2 \approx 480\ \text{N·m/rad} \approx 8.4\ \text{N·m/°}$$

Is that plausible? For comparison, the open-loop stiffness of a stepper near equilibrium is about $k_m \approx N_r T_{hold} = 50 \times 0.4 = 20$ N·m/rad for a NEMA 17; reflected through $R^2 = 36.25^2$ that is 26 000 N·m/rad at the joint, far stiffer. The belt and the gearbox output, which sit after most of the reduction, see only the last stage ratio squared ($3.625^2 = 13$). A GT2 15 mm belt with 154 mm spans and a small planetary output shaft give stiffnesses of a few hundred to a thousand N·m/rad at the joint (order of magnitude, with assumed belt and gearbox data). So **a resonance in the 5 to 10 Hz range is what you should expect** from this architecture with the arm stretched; the measured 6.75 Hz is not mysterious.

**A neat consistency check.** If the joint velocity swings between almost zero and about twice the mean on each cycle, as the data says, the position ripple amplitude is about $v/(2\pi f)$. At 3 °/s: $3/(2\pi \times 6.75) = 0.071°$, right inside the measured 0.062° to 0.125°. At 6.5 °/s: 0.15°, close to the top of the range. So the measurements describe a velocity oscillation of 100 % of the mean speed, at the natural frequency of the stretched arm.

**Mechanical versus control causes.**

| Candidate | For | Against / status |
|---|---|---|
| Structural resonance of the J1 drive with the stretched arm | frequency fixed, depends on pose, motor and joint both move | it is the mechanism, but something must excite or sustain it |
| Friction-induced (stick-slip) limit cycle: the preloaded 30213 pair has high breakaway friction | only at low speed, near-stops each cycle, fades above 7.5 °/s (Stribeck region) | classic stick-slip frequency usually changes with speed; here it does not |
| The tracking loop on the ESP32 (P term on the motor position, 6 /s) reacting to the oscillation | the speed sent to the board swings 15 to 21 rpm with the arm stretched (`JOURNAL_2026-11-24_25.md:69`) | to test: J1 gain at 0 and 3 |
| The driver's internal loop (MKS 42D, factory Kp 220, Ki 100, Kd 270, Kv 320) | half the amplitude is at the motor itself | to test, J1 alone, arm vertical first |
| Velocity quantisation (1 rpm steps) and ramp setting | | 1 rpm rounding ruled out; `FLUX_ACCELERATION = 0` never tried |
| Current too low | | 1600 → 3000 mA: no change, so not a torque saturation |

What "mechanics checked, lead ruled out" really means: the **visible** mechanical faults (loose belt, jumping teeth, rubbing, play you can feel) were excluded. What a hand cannot feel is the compliance and the 1.73° of backlash measured by the sweep, which most likely sits in the 10:1 gearbox. Backlash inside a resonant loop is a known source of limit cycles. Be precise about this in an interview: the mechanics was not cleared, the obvious mechanical defects were.

**Fixes, mechanical and control, by cost.** Higher J1 belt pre-tension (stiffer spans, higher $f_n$); a wider or steel-cord belt, shorter spans; replacing the suspect gearbox; reducing $J$ (lighter wrist and forearm, which matters as $r^2$); adding damping in the driver loop (its Kd); a notch filter on the J1 setpoint around 6.5 to 7 Hz; or simply planning trajectories that avoid 3 to 6.5 °/s on J1 with the arm stretched (`A_FAIRE.md:9-13`). Remember the square root: doubling $f_n$ needs four times the stiffness or a quarter of the inertia.

::: pitch
**How to say it in the interview (30 s).** "The base oscillates at about 7 Hz when it turns slowly with the arm stretched, and not when the arm is vertical. That points to a torsional resonance: the stretched arm has several times the inertia, and the J1 drive (belt plus a small planetary) gives a stiffness of a few hundred newton-metres per radian, which lands right around 7 Hz. Telemetry shows the joint nearly stops each cycle, and the ripple amplitude matches v over 2πf. More current didn't help, so it's not torque. I checked the belt and pulleys by hand; what I can't feel is the gearbox backlash, about 1.7° at the joint. Next is tuning the loop gains and the driver's damping one change at a time, and if that's not enough, a stiffer J1 transmission."
:::

## 6. Materials and manufacturing

### 6.1 PETG, PLA, TPU: what goes where and why

| Material | Where in the arm | Why |
|---|---|---|
| PETG (`spot_petg`) | every structural printed part: 39+ STL in `mechanics/3dprint/petg/` (pulleys, casings, bearing holders, wrist, sockets for the electronics) | tougher than PLA (it bends before it cracks), better layer adhesion, higher glass transition (about 80 °C against about 55 to 60 °C for PLA), so it tolerates warm motors and holds inserts and press fits better over time |
| PLA | none any more. The October casings (biceps in two parts, forearm front and rear, the elbow bearing seat) were PLA (`mechanics/3dprint/_ancien_2026-10/pla/`) | stiffer and more accurate than PETG, but brittle and it softens near hot motors; replaced by one-piece PETG casings on 2026-11-10 |
| TPU | four feet Ø26 × 6 mm under the electronics plate (`mechanics/3dprint/tpu/`) | grip on the table, vibration damping, no scratches |

(Typical property values are general knowledge, not measured in this project.)

::: why
**Why not PLA everywhere, since it is stiffer?** PLA's Young's modulus is somewhat higher than PETG's, which matters for stiffness, but three things count more on this arm: (1) NEMA 23 motors holding a load in closed loop get warm, and PLA creeps fast as it approaches its glass transition; (2) PETG fails by yielding rather than shattering, which is safer for a gravity-loaded part; (3) PETG layer adhesion is better, and many parts here are loaded across layers. The stiffness is provided by the aluminium core plates anyway. Alternatives for the next version: PETG-CF or PA-CF (nylon carbon fibre) for the most loaded parts (stiffer, less creep, needs a hardened nozzle and drying).
:::

### 6.2 Printers and profile

- Printers: Prusa Core One (0.4 mm nozzle), MK4S, and the Prusa XL of the lab (DLL) for the big one-piece casings, which do not fit the smaller beds (`LLM_HANDOFF_firmware/CLAUDE.md`, `REPRINT_LOG.md:15, 17`).
- Profile: "0.20mm STRUCTURAL @COREONE 0.4" (0.20 mm layers, a Prusa profile tuned for strength rather than speed).
- Parts that carry bearings or preload screws (spindles, plugs, caps, spacer): 100 % infill or at least 6 perimeters (`ASSEMBLY_GUIDE.md:159`). Small electronics sockets: 2 perimeters, 10 % infill (`TO_PRINT.md:45-48`).
- STL files are exported in the assembly frame; orientation is chosen in the slicer (`TO_PRINT.md:9`).

### 6.3 Orientation and layer anisotropy

::: theory
**Background: anisotropy of FDM parts.** A printed part is a stack of welded layers. Within a layer, the extruded lines are continuous and strong; between layers, strength depends on how well a hot line fused onto a cooler one. Tensile strength across layers (Z) is commonly 50 to 80 % of the in-plane value, and fracture almost always runs along a layer line. Rules: orient so that the main tensile and bending stresses run along the layers; put holes that must be round with their axis vertical (holes printed horizontally come out slightly oval and need bridging at the top); put critical flat faces (bearing seats, flanges) on the bed for flatness.
:::

Examples from the project: the knuckle body on its left side, the cheeks on their inner face, the tool carrier on its flange, plugs and the tool output flange on their collar (`ASSEMBLY_GUIDE.md:158`); the J2 magnet cap printed magnet face on the bed so the pocket is accurate (`REPRINT_LOG.md:18`); the electronics spacer blocks printed upside down, profile face on the bed (`REPRINT_LOG.md:87`). Pulleys are printed with their axis vertical, so the teeth are made of perimeters (strong, smooth) and the bore is round. Be ready to justify the orientation of the biceps casing and the 145T pulley from the slicer project.

### 6.4 Supports in counterbores that open towards the bed

Jibs' rule: always add supports in vertical screw counterbores (*lamages*) that open towards the bed (`LLM_HANDOFF_firmware/CLAUDE.md:26`). Why: when a counterbore opens downwards, the annular shoulder where the screw head will bear is printed over empty space. Without support the printer bridges or overhangs it, the first layers sag, and the bearing face for the screw head becomes rough and uneven. The screw preload then crushes those sagged strands and relaxes, or the head sits crooked. A support (or the "sacrificial layer" trick: a thin bridge printed on purpose and drilled out) gives a flat, dense seat. Example: the J3 preload cap, "magnet pocket and counterbores towards the bed, supports in the counterbores" (`TO_PRINT.md:44`).

### 6.5 45° chamfers instead of fillets on the bed side

Jibs' rule: no fillets on edges on the bed side, use 45° chamfers (`LLM_HANDOFF_firmware/CLAUDE.md:17`). Why: a fillet on a bottom edge starts tangent to the bed, so its first layers overhang almost horizontally (close to 90° from vertical) and cannot be printed without support: they curl or droop. A 45° chamfer respects the usual "45° overhang" limit of FDM and prints cleanly without support. It also hides "elephant's foot" (the first layers squashed slightly wider). Applied for example to the one-piece biceps casing ("transition bas/haut en chanfrein 45° au lieu du congé") and the forearm casing ("S transition replaced by a 45° ramp with chamfers") (`REPRINT_LOG.md:15, 17`), and to the TPU feet (chamfered face towards the table, `REPRINT_LOG.md:25`). Fillets are fine on top-side edges (the J2 encoder bracket has R2 to R4 fillets, `REPRINT_LOG.md:19`).

### 6.6 Fits and tolerances

| Feature | Nominal part | Printed size | Comment |
|---|---|---|---|
| 6708 outer ring pocket | Ø50 | Ø50.25 | +0.25 mm for a firm hand press fit in PETG (`ASSEMBLY_GUIDE.md:163`) |
| 6708 bore journal | Ø40 | Ø39.8 | −0.2 mm, slip fit |
| 6708 inner-ring lip | | Ø42.75 | bears on the inner ring only, so preload does not rub the seals |
| 6906 pocket (J6, per reprint log) | Ø47 × 9 | Ø47.25 × 9 | same +0.25 rule |
| Magnet pocket | Ø4 × 2 | Ø4.25 × 2 (was Ø4.0) | the magnet did not fit at Ø4.0 (`REPRINT_LOG.md:18, 20-21`) |
| J2 shaft bore in pulley and cap | Ø20 | Ø20.2 | clearance |
| M4 nut pocket on the J1 slider | 7 mm across flats | 8.40 → 8.15 mm | nuts turned in the 8.40 pocket (`REPRINT_LOG.md:47`) |
| Heat-set insert holes | | M3: Ø4.0 × 6.7; M4: Ø5.6 × 9.1 | (`ASSEMBLY_GUIDE.md:40-41`) |

::: theory
**Background: why printed holes come out small.** The nozzle path follows the inside contour, but the extruded line has a finite width and bulges slightly inwards; the polygonal approximation of a circle (STL facets) also cuts inside the true circle; and the material shrinks as it cools. Net effect: internal diameters print 0.1 to 0.3 mm undersize on a typical FDM printer, external ones are closer to nominal. The fix is either a calibrated offset in the CAD (as done here, +0.25 mm) or the slicer's hole compensation; for precision bores, print undersize and ream.
:::

### 6.7 Heat-set inserts and the screw-length rule

All screwed joints into printed parts use brass heat-set inserts (*inserts à chaud*): 147 M3 (Ø4.0 × 6.7 hole) and 25 M4 (Ø5.6 × 9.1), buy 160 and 30 (`ASSEMBLY_GUIDE.md:40-41`). Insert all of them before assembly, perpendicular, and let them cool (`ASSEMBLY_GUIDE.md:161`). Why inserts rather than screwing into plastic: metal threads survive repeated assembly, the load is spread by the knurled body into a larger volume of plastic, and the preload is more stable.

Screw length rule used throughout the guide: the screw runs from the head seat (bottom of the counterbore) to about 1 mm before the bottom of the insert hole (hole = insert length + 1 mm); take the longest standard length that fits, with at least 3 mm (M3) or 4 mm (M4) of thread engaged (`ASSEMBLY_GUIDE.md:17`). The guide flags its own problem cases, for example the bearing holder screws where an M3 × 30 only engages 2.5 mm and an M3 × 35 bottoms out, hence "cut M3 × 35 to 33 mm" (`ASSEMBLY_GUIDE.md:226`), and thin walls (0.5 mm) between a pin slot and an insert on the encoder brackets: "insert gently" (`REPRINT_LOG.md:22-23`).

The ST3215 metal horns have Ø2.5 holes that are tapped M3 by hand, giving 2.5 mm of thread per screw (`ASSEMBLY_GUIDE.md:162`): short engagement in aluminium, so do not over-tighten.

### 6.8 Laser-cut plates

Files in `mechanics/lasercut/`:

| Plate | Thickness | Material today | Role |
|---|---|---|---|
| `Biceps_Plate_5mm` | 5 mm | aluminium | structural core of the biceps; J3 gearbox, bearing seat and casing bolt to it |
| `Forearm_Core_Plate_5mm` | 5 mm | aluminium | core of the forearm |
| `Shoulder_J2_Motor_Mounting_Plate_5mm` | 5 mm | MDF at the time of the guide, to move to aluminium | carries the EG23 gearbox on the turntable |
| `Base_Frame_Plate_Top_5mm_alu_trou40` + `Bottom_5mm_alu_trou22` | 2 × 5 mm | aluminium (planned) | replaces a 10 mm wooden plate; the laser cuts 5 mm at most, so two plates are stacked; 40 mm and 22.3 mm holes for the emergency stop, two Ø20 cable holes |
| `Base_J1_Base_Plate_Under_3mm`, `Forearm_Servo_Retainer_Plate_3mm` | 3 mm | | base bearing closure, J4 servo retainer |
| `Electronics_Plate_3mm_400x275_35holes` | 3 mm | aluminium | all the electronics; tapped M3 for the sockets, earthed |

Sources: `ASSEMBLY_GUIDE.md:6, 49`, `2026-11-23_03_plaque_superieure_2x5mm_et_arret_urgence.md`, `mechanics/lasercut/Electronics_Plate_trous.md`. The arm photo (`docs/media/arm_photo.jpg`) still shows a wooden top plate on the base, so the aluminium base plates were not mounted at that time.

::: why
**Why aluminium cores inside printed casings.** Aluminium's modulus is about 70 GPa against about 2 GPa for PETG: a 5 mm plate is 35 times stiffer than the same plate printed, does not creep, and holds the bearing seats and gearbox flanges in a precise plane. The printed casing then only needs to give shape and close the volume. Laser cutting is fast, cheap and accurate (no machining), but limited to flat profiles and, on the lab's machine, to 5 mm. The alternative, a fully printed link, would need much thicker walls for the same stiffness and would creep under the gravity load.
:::

### 6.9 The machined shoulder shaft

The only machined part. It replaced the two printed spindles of J2 on 2026-11-10 (`REPRINT_LOG.md:13, 28`). A shoulder shaft carries the full gravity torque of the arm in torsion and the reaction of the belt pull plus the arm weight in bending between two bearings: a printed shaft is the worst place for PETG (creep, layer lines in bending). The repo does not say why the change was made (a failure? flex? play?) nor the material. Be ready to tell that story yourself.

### 6.10 Print tracking discipline

- `mechanics/REPRINT_LOG.md`: one line per modified part, date, material, exact change in millimetres, checkbox when reprinted. Every CAD change in November is there, including which Fusion parameters changed (for example "d12, d14 (20 → 24 mm), d27, d29" for the 145T pulley, `REPRINT_LOG.md:59`) and the name of the Fusion backup taken before the change.
- `mechanics/3dprint/TO_PRINT.md` → `being_printed.md`: a part moves to "being printed" only when Jibs says he started it, and leaves on his second confirmation; a failed print goes back with a note (`being_printed.md:3-10`).
- Old files are never deleted: `_ancien_2026-10/` folders for STL and DXF.
- Project rule: always back up a critical Fusion file before modifying it; note every modified printed part in the reprint log (`LLM_HANDOFF_firmware/CLAUDE.md`).

## 7. Assembly, base, cables

### 7.1 Assembly order

The guide (`mechanics/ASSEMBLY_GUIDE.md` section 4) builds bottom-up: base and J1 bearings with their preload, motor on its slider, belt and tension; turntable and shoulder (motor mount on the 145T pulley with 8 × M3, gearbox on its plate, bearing holder, shaft, pulley and collar, tensioner, encoder bracket); biceps (gearbox housing, gearbox, bearing seat, elbow spindle with its preload, idler, belt, casing with 22 × M3 × 10 into the plate); forearm (servo cradle, casing, roll spindle preload, then onto the elbow flange with 6 × M4 × 16); wrist (knuckle, carrier, yoke, cheeks, drive plug, preload cap). Final checks: zero axial play and no hard spot on every joint, belt tensions, AS5600 gap and centring, servo zeros (`ASSEMBLY_GUIDE.md:215-219`).

The guide itself says its screw counts are outdated for the zones changed in November (shoulder shaft, one-piece casings) (`ASSEMBLY_GUIDE.md:8-13`): an honest document, and a to-do.

### 7.2 Base and electronics plate

The base frame is made of 40 × 40 aluminium profiles. Under it, the 400 × 275 × 3 mm aluminium electronics plate hangs on four printed spacer blocks 40 × 40 (one M4 into a T-nut of the profile, four M3 through the plate into inserts), on four TPU feet. The spacer blocks went from 20 to 35 mm on 2026-11-23 to leave 85 mm of headroom above the power supplies instead of 70; this lifts the whole arm 15 mm above the table, and the table height in the collision model must change from −69 to −84 mm when they are mounted (`REPRINT_LOG.md:81-87`, `A_FAIRE.md:22`, `geometrie_cad.json:8-10`).

The emergency stop button is in the front-right corner of the top plate, 11 mm from the J1 motor slider (`2026-11-23_03_plaque_superieure_2x5mm_et_arret_urgence.md`). A belt guard for J1 was drawn and abandoned the same day ("too ugly"): the J1 belt is exposed.

### 7.3 Cable management

- No joint is hollow for cables; cables run outside, along the links (photo). That is why J1, J4 and J6 have no mechanical stop in the CAD and are limited by the cables, and why Jibs' rule is never more than 360° on any axis (`2026-11-23_05_maillages_et_limites_cad.md:38`).
- Bridging cable clips (*pontets*, `Shoulder_J2_Cable_Clip_Pontet_D9_D7_x2`) on the shoulder; four M3 inserts added to the bearing holder on 2026-11-18 for them (`REPRINT_LOG.md:61-67`); L-shaped cable guides on the biceps; a cable exit path in the forearm casing for the J4 servo cable.
- Two Ø20 cable holes through the base plates, 30 mm either side of the J1 axis, on the side away from the motor and belt (`2026-11-23_03_...md`).
- Encoder cables: twisted pairs, SDA with GND, SCL with 3.3 V; lengths 0.35 m (J1), 1.2 m (J2), 1.5 m (J3) (`FIRMWARE_PLAN.md:40`).
- The collision model of the web app ignores cables (`2026-11-23_05_maillages_et_limites_cad.md`, "Limites de ce travail"): the learned limits, which do include the real cables, always win over the CAD ceilings.

### 7.4 Joint limits: three layers

| Joint | Learned on the arm (*limites apprises*) | Firmware ceiling (*plafond*) | CAD first contact |
|---|---|---|---|
| J1 | −97.48 / +106.09 | ±180 | none (cables) |
| J2 | −94.49 / +94.58 (to recheck, zero moved 25°) | ±95 | ±100.5 |
| J3 | −121.56 / +117.87 | ±130 | −135.5 / +135 |
| J4 | ±180 (servo ±178) | ±180 | none |
| J5 | −90.36 / +91.86 | ±93 | −99 / +98 |
| J6 | ±180 | ±180 | none |

The working limit is always the tightest of the learned limit and the CAD ceiling (first contact minus 5°); a CAD ceiling can never widen a learned limit (`2026-11-23_05_maillages_et_limites_cad.md:31-37`). Learned limits are stored 5° inside the position shown by jogging (`config.h:96`). The CAD ceilings are measured one axis at a time; combinations (shoulder and elbow folded the same way) hit the base or the table earlier, which is what the mesh-based collision check in the web app covers.

## 8. What failed mechanically, and the fix

| Date | Problem | Fix | Status |
|---|---|---|---|
| Oct to Nov | Shoulder on two printed spindles | machined shaft + printed 53T pulley + printed clamp collar | done 2026-11-10 |
| 2026-11-04 | Wrist knuckle and tool carrier rubbing in the fork | side faces −1 mm, 1.5 mm clearance; more preload on the J5 drive plug lip | printed |
| 2026-11-08 | J6 bearing changed to a 6906 | tool carrier and flange redrawn | conflict with the guide (2.5) |
| 2026-11-10 | Casings in two PLA halves with joints and overlap screws | one-piece PETG casings on the Prusa XL, 45° chamfers | done |
| 2026-11-11 | Magnets did not fit their Ø4.0 pockets | Ø4.25 | done |
| 2026-11-17 | Magnets too far (AGC 128, J1 gap 8 mm) | holders +2 mm, J1 +5 mm | overshot |
| 2026-11-18 | M4 nuts turning in the J1 slider | pockets 8.40 → 8.15 mm | done |
| 2026-11-18 | J1 belt rubbing the turntable | 145T pulley +4 mm, arm 4 mm higher | mounted 2026-11-25 |
| 2026-11-18 | J2 fell during fast jog steps (150 rpm) | all speeds capped at 60 rpm | cause open (4.5) |
| 2026-11-18 | J3 ratio "measured" 37.8 | design value 36 restored (teeth counted from the guide) | confirmed 36.06 |
| 2026-11-23 | Magnets now too close (AGC 2 to 7) | shorter holders | J3 done (AGC 72), J1 and J2 open |
| 2026-11-23 | Not enough room over the power supplies | spacer blocks 20 → 35 mm | printed, not mounted |
| 2026-11-24 | J2 slipped 9.6° under load | belt and pulleys checked, nothing found | open, watched (4.6) |
| 2026-11-24 | J2 zero 25° off, spotted by eye | zeros redone by hand, visual check made mandatory | cause open |
| 2026-11-24/25 | J1 oscillation 6.5 to 7 Hz | visible mechanics checked | open (5.4) |

## 9. What to have ready from the CAD

The interviewer cannot open the repo's CAD because there is none. Have Fusion open, or screenshots and a short screen recording, showing:

1. **The master assembly** `arm_final_assembly`, with a section view through J2 and J3 showing bearings, shaft, pulleys and preload parts.
2. **The torque path of J2** end to end, and whether the machined shaft has a flat or a key; the clamp collar.
3. **The J1 base** in section: the two 30213 bearings, the 145T pulley, the five M8 preload bolts, the motor slider and tension rods.
4. **The wrist**: knuckle in the fork, the drive plug on the J5 horn, the preload cap with its 0.47 mm gap, the J6 bearing (6708 or 6906).
5. **The magnet holders** of J1, J2, J3 and the sensor brackets, with the designed gap.
6. **The parameters** used for the November changes (for example the 145T pulley parameters d12, d14, d27, d29) and the timeline with the backup copies.
7. **Mass properties** once the materials are fixed (PETG ≈ 1.27 g/cm³ with the real infill, aluminium, steel for motors), to replace the assumed masses of section 4.
8. **Interference / motion study** for J2 and J3 limits (the CAD first-contact angles came from the meshes, measured to 0.5°).
9. **Design for printing**: chamfers on bed-side edges, counterbores that need support, how the one-piece casings were oriented on the XL.

Also be ready to say, part by part, who drew what. The original design is yours. Several of the November changes (magnet holders, 145T pulley +4 mm, slider pockets, electronics sockets, base plates in 2 × 5 mm, meshes and CAD limits) were executed in Fusion by a second AI agent session ("Cowork") at your request, with a backup before each change and values sometimes chosen by the agent ("Valeurs choisies par Cowork à la demande de Jibs", `REPRINT_LOG.md:79`). Say so plainly if asked; it is a strength when you can explain each change and why you accepted it.

## Cheat sheet

1. Ratios: J1 10 × 145/40 = **36.25**, J2 50 × 53/30 = **88.33**, J3 10 × 72/20 = **36**; wrist servos direct.
2. Joint speeds at the 60 rpm motor cap: **9.9 / 4.1 / 10 °/s**; J2 is the slow axis.
3. Geometry: shoulder **246.68 mm**, links **200 / 236.5 / 100.7 mm**, reach **537 mm**, forearm offset **12.81 mm**.
4. J1: NEMA 17 + MG17 10:1, GT2 15 mm 500 mm belt, **two SKF 30213** tapered rollers preloaded by 5 × M8 through the printed pulley.
5. J2: NEMA 23 + EG23 50:1, HTD3M 20 mm, **eccentric idler on 3 × 6804**, machined shaft, **printed clamp collar**, 2 × 6708.
6. J3: NEMA 23 + 10:1, HTD3M 375 mm 10 mm wide, **2 × 608 idler**, 2 × 6708, preload cap carries the magnet.
7. Wrist: **ST3215, 30 kg·cm (2.94 N·m) stall**, J5 = servo 6, J6 = servo 5; bearings 6708 (J6: 6708 or 6906, check).
8. Measured backlash: **J1 1.73°, J2 ≈3° (step at vertical), J3 0.22°**; ratios seen by the encoder 36.22 and 36.06.
9. AS5600 magnets **Ø4 × 2 mm**, target gap ≈1.5 mm, AGC target 40 to 90; history 128 → 2 to 7 → J3 72; J1 and J2 still too close.
10. J2 gravity torque ≈ **8 N·m** stretched with assumed masses (1.5 / 1.0 / 0.8 kg): **masses are not measured**.
11. Motor side ≈ **0.11 N·m** on J2: static margin large; the 150 rpm drop is more likely protection, motor inductance or slip than raw torque.
12. Belt tooth at the joint: **J2 6.79°**, J1 2.48°, J3 5.0°; 9.6° slip ≈ one tooth + backlash, or a creeping friction clamp.
13. J1 oscillation **6.5 to 7 Hz**, arm stretched only; $f = \frac{1}{2\pi}\sqrt{k/J}$; implied $k \approx 480$ N·m/rad with $J \approx 0.27$ kg·m²; ripple ≈ $v/(2\pi f)$.
14. **No brake, no counterbalance, back-drivable gearboxes**: J2 and J3 fall on power loss.
15. PETG everywhere structural, TPU feet, PLA retired; aluminium 5 mm cores for biceps and forearm.
16. Print rules: supports in bed-facing counterbores, **45° chamfers** on bed-side edges, bearing pockets +0.25 mm, magnet pocket Ø4.25.
17. 147 M3 + 25 M4 heat-set inserts; screw ends 1 mm before the insert hole bottom, ≥3 mm (M3) / 4 mm (M4) engaged.
18. Limits: tightest of learned and CAD ceiling (first contact − 5°): J2 ±95, J3 ±130, J5 93.

## Open points and honest limits

- **Masses and centres of mass are not known.** All torque and inertia numbers in this section use October assumptions. Weigh the sub-assemblies; it takes ten minutes and turns every estimate into a defensible number. Say in the interview: "these are estimates with assumed masses; here is the method".
- **Motor and gearbox data are not documented** (salvaged parts). Read the labels (current, resistance, inductance). The ratios themselves are settled (CAD values confirmed by the sweep).
- **J2 slip and 150 rpm drop: cause unknown.** Presented honestly, they are good stories: a measured anomaly, a ranked list of hypotheses, and a cheap next experiment (witness marks, read the driver protection setting, log board restarts).
- **J1 oscillation unresolved.** The physics is understood (resonance of the stretched arm on a compliant drive), the fix is not done. Position it as "identified with telemetry, root cause narrowed, fix in progress".
- **Magnets of J1 and J2 still too close; J3 sweep outdated; calibration tables not implemented.**
- **No external measurement** of the tool position (no ruler, dial gauge or camera check): accuracy and repeatability of the arm are unknown. Payload never measured.
- **Documentation drift**: assembly guide screw counts outdated for the November zones; BOM snapshot from 2026-10-27 (bearings 6802 vs 6804, belts 106T vs 125T, supply model); J6 bearing 6708 vs 6906. Knowing where the docs are wrong is better than being surprised by it.
- **Planned but not built**: aluminium base plates and J2 motor plate, 35 mm spacer blocks, gripper, belt guard (abandoned).
