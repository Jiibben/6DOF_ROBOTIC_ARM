# Questions — Mechanics and project overview

## Q-MECA-01
- level: basic
- topic: kinematic layout
- type: concept

**Question:** Describe the kinematic structure of your arm. Which axes are parallel, and what kind of wrist does it have?

**Expected answer:**
- 6R anthropomorphic arm: J1 vertical base rotation, J2 shoulder and J3 elbow with parallel horizontal axes, J4 forearm roll, J5 wrist pitch, J6 tool roll.
- Link lengths from the CAD: shoulder 246.68 mm above the base underside, L1 200 mm (J2 to J3), L2 236.5 mm (J3 to wrist centre), L3 100.7 mm (wrist centre to flange), reach 537 mm (`tools/cinematique.py:28-31`).
- Near-spherical wrist, but the J4/J6 axis is offset 12.81 mm sideways along the J2 axis (`DECALAGE_LATERAL`, `cinematique.py:32-37`), which the inverse kinematics accounts for.

**Follow-ups:**
- Why does a spherical wrist simplify inverse kinematics?
- How did you find the 12.81 mm offset, and what error did it cause before it was modelled?

**Traps:** Claiming a perfect spherical wrist; giving the October link lengths (200/200/100) instead of the CAD values.

## Q-MECA-02
- level: basic
- topic: actuators per joint
- type: numbers

**Question:** What drives each joint, and what are the reduction ratios?

**Expected answer:**
- J1: NEMA 17 + MG17 10:1 planetary + GT2 belt 40T to 145T: 10 × 145/40 = 36.25.
- J2: NEMA 23 56 mm + EG23 50:1 planetary + HTD3M 30T to 53T: 50 × 53/30 = 88.33.
- J3: NEMA 23 + 10:1 planetary + HTD3M 20T to 72T: 10 × 72/20 = 36.
- J4 to J6: Feetech ST3215 bus servos, direct on the horn (J5 is servo ID 6, J6 is ID 5).
- Values in `firmware/include/config.h:50-52`, with the derivation in the comments above.

**Follow-ups:**
- What joint speed does 60 rpm at the motor give on each axis? (9.9, 4.1, 10 °/s)
- Why is J2's ratio so much higher than J3's?

**Traps:** Quoting the old 42-tooth pulley (ratio 70) or the encoder-measured 37.8 for J3.

## Q-MECA-03
- level: basic
- topic: materials
- type: design-choice

**Question:** Why PETG for the printed parts and not PLA? Where is TPU used?

**Expected answer:**
- PETG: tougher (yields before cracking), better layer adhesion, glass transition around 80 °C versus 55 to 60 °C for PLA, so less creep near warm motors holding load.
- PLA was used for the October casings and was retired (`mechanics/3dprint/_ancien_2026-10/pla/`); the casings became one-piece PETG on 2026-11-10.
- Stiffness comes from 5 mm aluminium core plates, so PETG's lower modulus matters less.
- TPU: four Ø26 × 6 mm feet under the electronics plate (grip, damping).

**Follow-ups:**
- What would you use if PETG creep became a problem? (PETG-CF, PA-CF, metal inserts and spacers)
- Which printed parts are the most critical for creep in your arm?

**Traps:** Saying PETG is stiffer than PLA (it is not); ignoring temperature.

## Q-MECA-04
- level: basic
- topic: bearings
- type: design-choice

**Question:** Which bearings did you use and why those?

**Expected answer:**
- 6708-2RS thin-section (40 × 50 × 6) in pairs on J2, J3, J4, J5: large diameter for moment stiffness in little width, cheap, several given by a teacher (`BOM.md:28`).
- J1: two SKF 30213 tapered roller bearings, back to back, preloaded by 5 × M8: they take the arm weight and the overturning moment together; salvaged, oversized.
- Tensioners: 3 × 6804 in the J2 eccentric idler, 2 × 608 for the J3 idler.
- J6: 6708 per the assembly guide, 6906 per the reprint log of 2026-11-08: check on the arm.

**Follow-ups:**
- Why do the bearings come in pairs, and how is the preload set on J3?
- Why are tapered rollers mounted in opposition?

**Traps:** Not knowing the conflict on J6; claiming the bearings are sized by calculation (they were chosen and salvaged, not computed).

## Q-MECA-05
- level: basic
- topic: printing rules
- type: design-choice

**Question:** You have a rule "45° chamfers, never fillets, on bed-side edges". Why?

**Expected answer:**
- A fillet on a bottom edge starts tangent to the bed: its first layers overhang almost horizontally and cannot print without support; they curl or droop.
- A 45° chamfer respects the usual 45° overhang limit and prints clean; it also hides elephant's foot.
- Applied to the one-piece biceps and forearm casings and the TPU feet (`mechanics/REPRINT_LOG.md:15, 17, 25`); rule in `LLM_HANDOFF_firmware/CLAUDE.md:17`.
- Fillets stay fine on top-side edges.

**Follow-ups:**
- And why supports in counterbores that open towards the bed?
- How do you print a precise bearing pocket?

**Traps:** "Chamfers are stronger" as the only reason.

## Q-MECA-06
- level: basic
- topic: heat-set inserts
- type: concept

**Question:** How are printed parts screwed together? How do you choose a screw length?

**Expected answer:**
- Brass heat-set inserts everywhere: 147 M3 (hole Ø4.0 × 6.7) and 25 M4 (Ø5.6 × 9.1) (`ASSEMBLY_GUIDE.md:40-41`), set perpendicular before assembly and left to cool.
- Rule: the screw goes from the head seat to about 1 mm before the bottom of the insert hole (hole = insert length + 1 mm), with at least 3 mm (M3) or 4 mm (M4) engaged (`ASSEMBLY_GUIDE.md:17`).
- Inserts survive repeated assembly and spread the load better than threads in plastic.

**Follow-ups:**
- What happens to preload in a bolted joint through PETG over time?
- Example where the rule failed? (bearing holder: M3 × 30 engages 2.5 mm, M3 × 35 bottoms out, so cut to 33 mm)

**Traps:** Saying self-tapping screws into PETG would be equivalent.

## Q-MECA-07
- level: basic
- topic: laser-cut plates
- type: design-choice

**Question:** Why combine laser-cut aluminium plates with printed casings?

**Expected answer:**
- Aluminium (E ≈ 70 GPa) is about 35 times stiffer than PETG (≈ 2 GPa), does not creep, and holds bearing seats and gearbox flanges flat and aligned.
- Printed casings give shape and close the volume; 22 × M3 bolt the biceps casing to its plate.
- Laser cutting is cheap and accurate; the lab's machine stops at 5 mm, so the 10 mm base top plate becomes two 5 mm plates (`2026-11-23_03_...md`).
- Biceps and forearm plates are aluminium; some others were still MDF or wood at the time (photo shows a wooden base top).

**Follow-ups:**
- What would a fully printed link need to match the stiffness?
- Why is the electronics plate earthed?

**Traps:** Claiming all plates are aluminium today.

## Q-MECA-08
- level: intermediate
- topic: belt length
- type: whiteboard

**Question:** Compute the length of the J1 belt from the pulley tooth counts and the centre distance.

**Expected answer:**
- Pitch diameters: d = z p/π. GT2 (p = 2 mm): 40T → 25.46 mm, 145T → 92.31 mm.
- L ≈ 2C + (π/2)(D + d) + (D − d)²/(4C) with C = 153.8 mm: 307.6 + 185.0 + 7.3 = 499.9 mm, matching the 500 mm belt (`ASSEMBLY_GUIDE.md:33`).
- For J3 (HTD3M, 20T/72T, C = 115 mm): 373.4 mm without idler, the 375 mm belt leaves about 1.6 mm for the idler.

**Follow-ups:**
- Why does an idler on the slack side help?
- How many teeth are in mesh on the 40T pulley, and why does it matter?

**Traps:** Using outside diameter instead of pitch diameter; forgetting the (D − d)²/4C term.

## Q-MECA-09
- level: intermediate
- topic: ratio consequences
- type: numbers

**Question:** What does a 36.25 ratio buy you on J1, and what does it cost?

**Expected answer:**
- Torque × η R at the joint; speed ÷ R (60 rpm → 9.93 °/s); motor encoder resolution at the joint 360/(16384 × 36.25) = 0.0006°.
- Rotor inertia reflected as R² J_rotor; arm inertia seen by the motor divided by R².
- Gearbox backlash divided at the joint by the belt ratio (3.625), belt backlash not divided.
- Cost: low top speed, more stages (backlash, compliance), belt tension hardware.

**Follow-ups:**
- Where would you put the backlash-critical stage: first or last?
- What is the joint resolution of the AS5600 compared to the motor encoder?

**Traps:** Saying the high ratio removes backlash.

## Q-MECA-10
- level: intermediate
- topic: ratio verification
- type: behavioral

**Question:** Tell me about the J3 reduction ratio.

**Expected answer:**
- At bring-up the ratio was measured with the joint encoder over a short travel: 37.9, then 37.8 over 3 motor turns (`FIRMWARE_PLAN.md:266, 289`).
- With 37.8 the first demo stopped at move 15: 7.12° motor/encoder disagreement on a 95° move (`FIRMWARE_PLAN.md:535-536`).
- The design value 10 × 72/20 = 36 was in the assembly guide; Jibs remembered 72 teeth. Switching to 36 dropped corrections from 7-8° to 2.4-2.6° (`FIRMWARE_PLAN.md:550-551`); the full sweep found 36.06.
- Lesson: ratios are mechanical facts, take them from the design (CAD tooth counts); a short measurement with a far magnet is dominated by encoder error (1 count = 0.088°).

**Follow-ups:**
- Why does a measurement over a long sweep give a better ratio?
- How do you know the CAD ratios are right? (full sweep on 2026-11-24: J1 36.22 vs 36.25, J3 36.06 vs 36; J2 87-89 at bring-up vs 88.33; a wrong gearbox ratio would show as a percent-level slope error, none seen)

**Traps:** Blaming only the AI; claiming the ratio was "calibrated" at 37.8 correctly.

## Q-MECA-11
- level: intermediate
- topic: encoder magnets
- type: concept

**Question:** How are the AS5600 magnets mounted, and what went wrong with their distance?

**Expected answer:**
- Diametral Ø4 × 2 mm magnets in printed carriers that turn with the joint: J1 spacer, J2 cap on the shaft end, J3 in the bearing preload cap; sensor boards on fixed printed brackets; target gap ≈1.5 mm.
- History: AGC 128 (too far, J1 gap 8 mm) → holders +2 mm (J1 +5) → AGC 2 to 7 (too close, J2 almost touching) → shorter holders → J3 AGC 72; J1 and J2 still too close (`REPRINT_LOG.md:31-79`, `A_FAIRE.md:17`).
- Physics: field falls very steeply with distance (dipole ~1/d³), so a millimetre swings the AGC between extremes.
- Pockets had to grow from Ø4.0 to Ø4.25 because printed holes come out small.

**Follow-ups:**
- What does the AGC not tell you? (centring and tilt, which dominate accuracy)
- How would you design the mount next time? (adjustable: thread, slots, shims; Ø6 magnet)

**Traps:** "Low gain means too far" (it is the opposite); claiming gap is what sets accuracy.

## Q-MECA-12
- level: intermediate
- topic: tensioning
- type: design-choice

**Question:** How is each belt tensioned?

**Expected answer:**
- J1: motor on a slider in slots, pulled by two M4 × 40 rods from an anchor, then locked (`ASSEMBLY_GUIDE.md:175-176`).
- J2: eccentric cam idler, Ø36 roller on 3 × 6804, 5 mm eccentricity, path 338.6 to 345.8 mm, locked by one M4 × 45 (`ASSEMBLY_GUIDE.md:184-185`).
- J3: two stacked 608 bearings on an M8 axle in a slot.
- Note: HTD3M belts come in 3 mm steps; the BOM lists a 113T (339 mm) belt for J2.

**Follow-ups:**
- What does belt pre-tension do to joint stiffness?
- Pros and cons of an eccentric idler versus a sliding motor.

**Traps:** Saying tension does not affect stiffness.

## Q-MECA-13
- level: intermediate
- topic: gravity torque
- type: whiteboard

**Question:** Derive the gravity torque on J2 with the arm stretched horizontally and size the motor.

**Expected answer:**
- T_J2 = g [m1 L1/2 + m2 (L1 + L2/2) + mw (L1 + L2) + mp (L1 + L2 + L3)].
- Masses are not measured (CAD materials wrong, `geometrie_cad.json:1978`); with the October assumptions 1.5 / 1.0 / 0.8 kg (`REQUIREMENTS.md:36`): 1.47 + 3.12 + 3.43 ≈ 8.0 N·m; +0.5 kg payload ≈ 10.7 N·m.
- Motor side: T/(η R) = 8.0/(0.8 × 88.33) ≈ 0.11 N·m, against typical 1.0 to 1.3 N·m holding for a 56 mm NEMA 23: about 10× static margin (label not in the repo).
- Dynamic torque at the used ramp (5.3 °/s² at J2, J ≈ 0.27 kg·m²) ≈ 0.025 N·m: negligible.

**Follow-ups:**
- Same for J3 (≈3.0 N·m, 0.1 N·m at the motor).
- Where is the J3 motor mass, and how does it change T_J2?

**Traps:** Presenting assumed masses as measured; forgetting efficiency; forgetting the gearbox output rating.

## Q-MECA-14
- level: intermediate
- topic: torque-speed
- type: concept

**Question:** Why does a stepper lose torque at high speed?

**Expected answer:**
- Per phase v = R i + L di/dt + k_e ω sin(N_r θ); electrical frequency ω_e = 50 ω_m for a 1.8° motor.
- At speed, the impedance √(R² + (ω_e L)²) grows and the back-EMF k_e ω subtracts from the bus voltage, so the driver cannot force the rated current: I_max ≈ (V − k_e ω)/|Z|.
- Torque flat up to the corner speed, then falls roughly as 1/ω; higher bus voltage, lower inductance motors push the corner up.
- A closed-loop FOC driver is still bounded by the bus voltage.

**Follow-ups:**
- What motor data would you need to predict the corner speed of your J2? (current, R, L, holding torque)
- What is mid-band resonance in open-loop steppers?

**Traps:** "The driver limits the speed" without physics; confusing holding torque with pull-out torque.

## Q-MECA-15
- level: intermediate
- topic: no brake
- type: design-choice

**Question:** What happens when you cut the power, and why? What would you change?

**Expected answer:**
- J2 and J3 fall: no brake, planetary gearboxes at these ratios are back-drivable, no counterweight or spring (`GUIDE_UTILISATION.md` section 2).
- It shaped the safety rules: holding rule, support the arm before cutting 24 V or flashing.
- Options: spring or gas-spring counterbalance on J2, counterweight (move the J3 motor behind J2), spring-applied brake on J2, self-locking worm (efficiency, backlash), gravity feed-forward.
- The E-stop has never been tested on purpose.

**Follow-ups:**
- How does a zero-length spring balance a link at every angle?
- Which option fits a 2-week redesign?

**Traps:** Claiming the gearboxes are self-locking.

## Q-MECA-16
- level: intermediate
- topic: backlash measurement
- type: concept

**Question:** How did you measure backlash, and what are the numbers?

**Expected answer:**
- `tools/balayage_encodeurs.py`: each of J1 to J3 swept over its range in small steps, forward and backward, recording motor position and joint encoder; backlash = difference between directions, encoder accuracy = residual after a linear fit, ratio = slope.
- 2026-11-24: J1 1.73° (0.97 to 2.10), J3 0.22° (0.03 to 0.48), J2 about 3° seen as a step when the arm crosses vertical because gravity holds the backlash on one side (`README.md:188-192`).
- The average of both directions cancels backlash to first order and leaves encoder error.

**Follow-ups:**
- Why does J2 not show its backlash as a forward/backward difference?
- Where is J1's backlash likely located?

**Traps:** Confusing backlash and compliance; claiming J2's 3° is all gearbox.

## Q-MECA-17
- level: intermediate
- topic: tolerances
- type: numbers

**Question:** What fits did you use for bearings and magnets in printed parts, and why?

**Expected answer:**
- 6708: pocket Ø50.25 for a 50 mm outer ring, journal Ø39.8 for a 40 mm bore, inner-ring lip Ø42.75 (`ASSEMBLY_GUIDE.md:163`).
- Magnet pocket Ø4.0 → Ø4.25 because the magnet did not fit (`REPRINT_LOG.md:18-21`); M4 nut pocket 8.40 → 8.15 because nuts turned (`REPRINT_LOG.md:47`).
- Printed internal diameters come out 0.1 to 0.3 mm small (line width, facets, shrinkage); compensate in the CAD or ream.

**Follow-ups:**
- How would you make these fits repeatable across printers?
- Why does the lip bear only on the inner ring?

**Traps:** Giving ISO fit classes as if they applied to FDM.

## Q-MECA-18
- level: intermediate
- topic: J1 oscillation facts
- type: debugging

**Question:** The base wobbles when it turns slowly with the arm stretched. What do you check, in what order?

**Expected answer:**
- Characterise: 6.5 to 7 Hz, 3 to 6.5 °/s, frequency independent of speed, amplitude proportional to speed, absent arm vertical, motor moves about half as much as the joint (`JOURNAL_2026-11-24_25.md:29-35`).
- Rule out cheap software causes with data: PC cadence (20.0 ms), playback delay (80/100/120 ms same), velocity rounding.
- Rule out torque: current 1600 → 3000 mA, no change.
- Visible mechanics: belt tension, tooth jumping, friction, play by hand (done by Jibs, all fine).
- Then loop gains one at a time (J1 tracking gain to 0 and 3, slow correction to 0, driver damping), `FLUX_ACCELERATION = 0`, and only then avoid the band or filter the setpoint (`A_FAIRE.md:9-13`).

**Follow-ups:**
- Why one change per flash and two passes per setting?
- What does "mechanics ruled out" really cover?

**Traps:** Jumping to "tune the PID" without the vertical/stretched comparison.

## Q-MECA-19
- level: deep
- topic: resonance
- type: whiteboard

**Question:** Estimate the stiffness of the J1 drive train from the oscillation frequency.

**Expected answer:**
- Single-mode model: f = (1/2π)√(k/J), so k = J (2πf)².
- J about J1 with the arm stretched ≈ Σ m r² = 1.5 × 0.1² + 1.0 × 0.318² + 0.8 × 0.4365² ≈ 0.27 kg·m² (assumed masses).
- f = 6.75 Hz → k ≈ 0.27 × 42.4² ≈ 480 N·m/rad ≈ 8.4 N·m/°.
- Plausibility: belt and gearbox output see only the last-stage ratio squared (3.625² ≈ 13), giving a few hundred to a thousand N·m/rad; the motor's own stiffness reflected through 36.25² is far stiffer. So a 5 to 10 Hz mode is expected for this architecture.
- Folding the arm cuts J several-fold, raising f, consistent with "absent arm vertical".

**Follow-ups:**
- To double the frequency, by how much must k rise? (4×)
- Check: ripple amplitude if the joint nearly stops each cycle? (v/(2πf) = 0.071° at 3 °/s, measured 0.062 to 0.125°)

**Traps:** Presenting the stiffness as measured; forgetting that J scales with r².

## Q-MECA-20
- level: deep
- topic: mechanical vs control
- type: debugging

**Question:** Is the J1 oscillation a mechanical or a control problem? Defend your answer.

**Expected answer:**
- Both: the mechanism is a torsional resonance of the stretched arm on a compliant drive (pose-dependent frequency, both motor and joint move).
- Something sustains it: candidates are the ESP32 tracking loop (speed sent swings 15 to 21 rpm, `JOURNAL_2026-11-24_25.md:69`), the driver's internal loop (half the amplitude is at the motor), friction of the preloaded tapered bearings at low speed (fades above 7.5 °/s), and backlash in the J1 gearbox (1.73°) inside the loop.
- Not torque (current change did nothing), not PC timing.
- Fix space: stiffer belt/gearbox, less inertia, driver damping, notch filter, avoid the speed band.

**Follow-ups:**
- Why does classic stick-slip usually change frequency with speed, and what does a constant frequency suggest?
- How would you measure the open-loop frequency response of J1?

**Traps:** "Mechanics was checked, so it's control": the hand check excluded only visible defects.

## Q-MECA-21
- level: deep
- topic: J2 at 150 rpm
- type: debugging

**Question:** J2 dropped during fast 45° jog steps at 150 rpm in loaded poses, but held at 60 rpm. What are the candidate causes and how do you discriminate?

**Expected answer:**
- Static margin is large (≈0.11 N·m needed vs ≈1 N·m class motor) and dynamic torque is negligible, so not simply "too weak".
- Driver protection/reset: stall or position-error protection releasing the shaft; the J2 counter shifted twice by ≈46° (11.2 motor turns ≈ one 45° step of 11.04 turns) and came back within 1°, which fits a board losing its count, not a slip (`FIRMWARE_PLAN.md:378`). Check: read the "Protect" setting, log board restarts.
- Torque-speed collapse if the salvaged motor is high-inductance: read the label (I, R, L), compute the corner speed at 24 V.
- Mechanical slip downstream: witness marks.
- Mitigation in place: everything capped at 60 rpm (`config.h:82-91, 117-119`).

**Follow-ups:**
- Why was the current ceiling raised to 5200 mA and what is the thermal risk?
- What test would you run, safely, to find the speed limit?

**Traps:** Stating a cause as established; forgetting that the faster speed was added without a load test.

## Q-MECA-22
- level: deep
- topic: J2 slip
- type: debugging

**Question:** During a sweep, the shoulder dropped 9.6° in about a second while the motor counter did not move. Where can that happen, and how do you find it?

**Expected answer:**
- Between the motor encoder and the joint encoder: gearbox output, 30T pulley on its shaft, belt jump, 53T PETG pulley, clamp collar on the Ø20 shaft, shaft to biceps.
- One tooth on the 53T pulley is 360/53 = 6.79°; 9.6 ≈ 6.79 + ≈2.8° backlash, so one tooth jump is arithmetically possible, but a jump is sudden and this took a second.
- Friction clamp estimate T ≈ μ 2πF r: with μ 0.2, F 0.5 to 1 kN per screw (PETG-limited), r 10 mm → 6 to 13 N·m, same order as the ≈8 to 10 N·m gravity load: a creeping printed clamp on a smooth shaft is credible.
- Find it: paint-pen witness marks across every interface; then make the joint positive (flat, key, metal collar).
- Status: belt and pulleys checked, nothing found; treated as a one-off, stop and record if it recurs (`A_FAIRE.md:18`).

**Follow-ups:**
- Does the shaft have a flat or a key? (must know from the CAD)
- Why did the firmware not catch it? (rest monitor only, 500 ms; sweep now stops on slip)

**Traps:** Saying "belt checked, so not mechanical".

## Q-MECA-23
- level: deep
- topic: backlash location
- type: whiteboard

**Question:** J1 shows 1.73° of backlash at the joint. If it were all in the 10:1 gearbox, how much would that be at the gearbox output? What do you conclude?

**Expected answer:**
- Backlash of a stage is divided at the joint by the ratio of the stages after it: 1.73° × 145/40 = 6.3° at the gearbox output.
- A healthy budget planetary is usually well under 1° at the output, so either the salvaged gearbox is badly worn or much of the backlash is elsewhere (pulley on shaft, printed pulley on its hub).
- Same for J3: 0.22 × 3.6 = 0.8° (healthy); J2: ≈3 × 1.77 ≈ 5.3° (likely partly belt compliance under a load that flips at vertical).
- Test: lock the joint, rock the motor-side pulley with a dial indicator.

**Follow-ups:**
- Why does the motor encoder see gearbox backlash?
- How would compliance appear differently from backlash in the sweep?

**Traps:** Multiplying instead of dividing; treating all of J2's 3° as clearance.

## Q-MECA-24
- level: deep
- topic: belt compliance
- type: whiteboard

**Question:** Estimate how much the J2 belt stretches under the gravity load.

**Expected answer:**
- Tension difference ΔF = T/r with r = 53 × 3/(2π) = 25.3 mm: 8 N·m → 316 N.
- Span stretch Δx = ΔF ℓ/EA with ℓ ≈ 107 mm, EA assumed 30 to 60 kN for a 20 mm HTD3M (take the real specific stiffness from the datasheet).
- Δθ = Δx/r ≈ 0.6° to 2.6° depending on EA and on whether pre-tension lets both spans share the load.
- So belt compliance can explain a good part of J2's apparent backlash, and it grows with payload.

**Follow-ups:**
- How do pre-tension, belt width and span length change this?
- Would a steel-cord belt help?

**Traps:** Presenting the EA value as known.

## Q-MECA-25
- level: deep
- topic: creep and preload
- type: concept

**Question:** Where is PETG in a preload or friction path in your arm, and why does that matter?

**Expected answer:**
- J1: the 5 × M8 preload of the 30213 pair clamps through the printed 145T pulley.
- J2: printed clamp collar on the machined shaft transmits the shoulder torque by friction.
- Bearing preload caps on J3, J4, J5; every insert joint.
- PETG creeps under constant stress: preload relaxes, friction capacity drops, play appears.
- Mitigations: metal spacers in clamped stacks, washers, positive (shape) torque transmission, re-check preloads after some days.

**Follow-ups:**
- Which of these would you change first and how?
- How would you detect preload loss early?

**Traps:** "PETG doesn't creep at room temperature".

## Q-MECA-26
- level: deep
- topic: wrist sizing
- type: numbers

**Question:** Is the wrist strong enough? What payload can it carry?

**Expected answer:**
- ST3215 stall 30 kg·cm ≈ 2.94 N·m at 12 V, stall current 2.7 A (`software/research/st3215.md:142`); continuous use roughly a third of stall, ≈1 N·m (unverified assumption).
- J5 with the tool horizontal: 0.5 kg at 0.1 m = 0.49 N·m plus J6 servo and flange.
- October analysis: continuous wrist payload ≈0.5 to 0.8 kg unless J5 gets a reduction or an STS3250 (`OPEN_QUESTIONS.md:26`); payload never measured; no gripper yet.

**Follow-ups:**
- How would you add a 2:1 stage on J5 and what range would you lose?
- Why do the joints have their own bearings instead of loading the servo shaft?

**Traps:** Quoting stall torque as usable torque.

## Q-PROJ-01
- level: basic
- topic: elevator pitch
- type: behavioral

**Question:** Tell me about your project in two minutes.

**Expected answer:**
- What: six-axis arm built from scratch this semester (mechanics, electronics, two firmwares, planner, web app with 3D twin).
- Key choices: steppers + planetary + belt on J1 to J3 with closed-loop drivers on CAN, bus servos on the wrist, dual encoders on J1 to J3, safety in the firmware.
- One hard problem with data (jitter investigation, J1 oscillation, or the J2 fall and holding rule).
- Process: AI agent for code under written rules, simulation and tests first, journals.
- Honest status and next step.

**Follow-ups:**
- What part are you proudest of?
- What would you remove if you started again?

**Traps:** Listing features without a problem and a decision; overselling (e.g. claiming millimetre accuracy).

## Q-PROJ-02
- level: basic
- topic: specs
- type: numbers

**Question:** Give me the main specs: reach, speed, accuracy, payload.

**Expected answer:**
- Reach 537 mm from shoulder to flange, shoulder 246.68 mm high.
- Speeds capped deliberately: 9.4 / 3.85 / 9.5 °/s on J1 to J3 (60 rpm motor minus 5 %), 33 °/s wrist (`README.md:221`).
- Tracking error < 1° on every axis on the reference square sequence.
- Accuracy, repeatability and payload: **not measured** (no external measurement yet, `README.md:225-227`).

**Follow-ups:**
- How would you measure repeatability cheaply?
- What limits the speed today?

**Traps:** Converting joint errors into "accuracy" without an external reference.

## Q-PROJ-03
- level: basic
- topic: architecture
- type: whiteboard

**Question:** Draw the system architecture.

**Expected answer:**
- Browser (React, three.js) ↔ WebSocket ↔ PC server (FastAPI: planner, kinematics, collisions, 50 Hz setpoints) ↔ two USB serial links.
- ESP32 main: CAN to 3 MKS drivers (J1 to J3), I²C via TCA9548A to 3 AS5600.
- Waveshare ESP32 board: half-duplex 1 Mbit/s bus to 3 ST3215.
- Simulated arm with the same protocol; three control layers (PC plan, board tracking, driver loops).

**Follow-ups:**
- Why two boards? (servo adapter not arrived; single ESP32 is the target)
- Where are the safety checks?

**Traps:** Putting safety on the PC only.

## Q-PROJ-04
- level: basic
- topic: timeline
- type: numbers

**Question:** How long did it take, and what were the milestones?

**Expected answer:**
- October: CAD, BOM, software spec (later archived).
- Early to mid-November: printing, assembly, reprints, machined shoulder shaft.
- 17-18 Nov night: bring-up from zero code to six axes and a 20-move demo.
- 21 Nov web app in simulation; 24 Nov on the real arm; 24-25 Nov jitter investigation; 25 Nov PCB ordered, repo cleaned and pushed.

**Follow-ups:**
- What took longer than planned?
- What did you cut?

**Traps:** Implying the git history covers the whole project (it starts 2026-11-18).

## Q-PROJ-05
- level: intermediate
- topic: AI usage
- type: behavioral

**Question:** You used an AI agent. What exactly did it do, and what did you do?

**Expected answer:**
- Claude Code wrote most of the code (both firmwares, PC tools, web app, tests) and first drafts of docs, in conversation.
- A second agent session ("Cowork") audited docs, exported STL/DXF and meshes, and executed CAD edits in Fusion at Jibs' request, with backups (`REPRINT_LOG.md:79`).
- Jibs: concept, original CAD, sourcing, printing, assembly, wiring, every decision, every hardware test; zeros, limits and directions by hand and eye.
- Controls: written rules loaded every session, firmware-side safety, tests and simulator, journals including the agent's mistakes.

**Follow-ups:**
- Show me one piece of generated code you rejected or changed, and why.
- Would you trust it to tune a controller alone?

**Traps:** Hiding the CAD-side agent; or the opposite, being unable to explain the code.

## Q-PROJ-06
- level: intermediate
- topic: safety rules
- type: behavioral

**Question:** Tell me about the shoulder falling at bring-up and what you changed.

**Expected answer:**
- Opening the USB port resets the ESP32; the first firmware released all motors at start-up, so starting the jog tool dropped J2 (`JOURNAL_2026-11-17_18.md:41`).
- For a gravity-loaded axis, "free" is not a safe state. New holding rule: a powered motor is always held, the firmware never releases on its own, on error it stops and holds, release is an explicit per-axis order (`FIRMWARE_PLAN.md:335-365`).
- Written into the project rules and all docs; the servos are now locked at boot on their current position.

**Follow-ups:**
- When is "torque off" the right fault reaction?
- What remains unsafe? (power cut, E-stop: no brake)

**Traps:** Blaming the tool without stating the design lesson.

## Q-PROJ-07
- level: intermediate
- topic: human in the loop
- type: behavioral

**Question:** Give an example where you caught something the software missed.

**Expected answer:**
- 2026-11-24: the encoders reported a perfect zero; Jibs saw the arm was not straight. The J2 zero was 25° off; a sweep launched from there would have pushed the shoulder to about 119° real.
- Fix: zeros redone by hand; the sweep script gained a "go to zero and wait" mode; the procedure now requires a visual check of the zero before any sweep (`.claude/skills/zeros-et-limites/SKILL.md`).
- Second example: Jibs rejected the "transmission slipping" diagnosis for the 46° counter shift; the test proved him right.

**Follow-ups:**
- Why can a wrong zero not be seen in any reading?
- What could cause the zero to move by 25°?

**Traps:** Claiming the software would have caught it.

## Q-PROJ-08
- level: intermediate
- topic: documentation discipline
- type: design-choice

**Question:** How did you keep track of state across sessions and two machines?

**Expected answer:**
- Ranked sources of truth: `config.h` for settings, board memory for zeros/limits (guide as backup), Fusion for mechanics, `A_FAIRE.md` as the only to-do, dated journals for history.
- Handoff notes and Cowork update notes; reprint log with Fusion backup names; print tracking files.
- Seven skills that load procedures when a task comes up; written conflicts instead of silent fixes.

**Follow-ups:**
- What went wrong with the Drive as a git working copy? (`.conflict` copies)
- What would you do on a team?

**Traps:** "I kept it in my head."

## Q-PROJ-09
- level: intermediate
- topic: telemetry-driven debugging
- type: debugging

**Question:** The arm "trembles" on straight lines. Walk me through how you investigated.

**Expected answer:**
- Logged a line per 20 ms cycle on the PC (setpoint, measurement, error per axis) and a diagnostic line per firmware cycle (motor vs joint).
- Reduced logs with small scripts (`tools/diagnostic_flux/`) to ripple, real stops, lag, dominant frequency.
- Cleared: PC period (20.0 ms, p99 20.6), playback delay, J2 and J3.
- Fixed: wrist stop-and-go by raising servo Kp (J5 64, J6 96).
- Isolated: J1 at 6.5 to 7 Hz, arm stretched only.
- Rule: one change per flash, two passes, < 15 % differences are noise.

**Follow-ups:**
- What metric mistake was made and corrected? (stops counted sensor resolution)
- Why did the "anti stick-slip" fix get reverted?

**Traps:** Describing trial and error without measurements.

## Q-PROJ-10
- level: intermediate
- topic: retraction
- type: behavioral

**Question:** Tell me about a conclusion you had to retract.

**Expected answer:**
- The first "stop" metric counted a frozen reading as a stop even at low speed, where it is just sensor resolution (0.088°); a whole evening of conclusions on J2 and J3 was wrong.
- Redefined: frozen ≥ 80 ms while the setpoint moves > 3 °/s; earlier runs recomputed; retraction written in the journal (`JOURNAL_2026-11-24_25.md:38, 53`).
- Also: an anti stick-slip fix improved mean error but raised J5 real stops from 8 to 36; it was neutralised.

**Follow-ups:**
- How do you validate a metric before trusting it?
- What did that teach you about optimising an average?

**Traps:** Saying nothing was ever wrong.

## Q-PROJ-11
- level: intermediate
- topic: testing strategy
- type: design-choice

**Question:** How do you test software that drives hardware you cannot break?

**Expected answer:**
- A simulated arm that speaks the same serial protocol, used by the web app and tests; serial link tested through a pseudo-terminal.
- 46 tools tests and 41 web app tests: kinematics round trip on 2000 poses, planner limits, sequence parser, collision detector against an independent CAD map, sweep on a simulated arm with known backlash.
- They prove self-consistency, not that the model matches the arm; that is what bench checks are for (`README.md:236-238`).

**Follow-ups:**
- Which hardware behaviour does the simulator not capture?
- What bug did tests catch before hardware?

**Traps:** Claiming tests prove the arm is accurate.

## Q-PROJ-12
- level: intermediate
- topic: decision under uncertainty
- type: behavioral

**Question:** J2 slipped once and you could not find why. What did you decide and why?

**Expected answer:**
- Checked belt tension and pulleys: nothing abnormal.
- Decision (Jibs, 2026-11-25): treat it as a one-off and keep working on J2 (limits, sweep, calibration), but stop and record angle and load if it recurs (`A_FAIRE.md:18`).
- Safety net: the sweep script now stops on a slip; motor/encoder divergence is monitored; speeds capped.
- Next cheap step: witness marks on every interface.

**Follow-ups:**
- When would you stop using the arm instead?
- How would you make the next occurrence diagnose itself?

**Traps:** Either ignoring it or freezing all work on it.

## Q-PROJ-13
- level: deep
- topic: what you would do differently
- type: behavioral

**Question:** If you started again, what would you change?

**Expected answer:**
- Weigh parts and read motor/gearbox labels first; size torque and resonance in the design phase.
- Adjustable magnet mounts, Ø6 magnets.
- No friction joints through printed parts on loaded axes; metal spacers in preload stacks.
- Counterbalance or brake on J2.
- Stiffer J1 drive.
- One controller from the start.
- A written test ladder (hold test, E-stop test, speed ramp) before the first motion; external ground truth for accuracy.

**Follow-ups:**
- Which one would have saved the most time?
- Which would you still not do on a student budget?

**Traps:** Generic answers ("better planning") without a concrete incident behind them.

## Q-PROJ-14
- level: deep
- topic: open problems
- type: behavioral

**Question:** What does not work yet, and how do you present that?

**Expected answer:**
- J1 oscillation (characterised, causes narrowed, fix in progress); J1 and J2 magnets too close; J2 limits to re-check; J2 slip unexplained; no absolute accuracy or payload figure; E-stop never tested; carrier board not received.
- Framing: every claim is measured and traceable to a file; what is not measured is listed; each open point has a next experiment.

**Follow-ups:**
- Which open point worries you most from a safety point of view?
- What would you do in the first day back on the bench?

**Traps:** Hiding open points, or listing them without a plan.

## Q-PROJ-15
- level: deep
- topic: requirements vs reality
- type: design-choice

**Question:** Your October design specified one ESP32, a binary protocol and a daemon. You built something else. Why?

**Expected answer:**
- The October spec was written before any code; reality changed it: the servo adapter did not arrive, so two boards coordinated by the PC; Arduino and text commands at 115200 baud were faster to bring up and debug interactively; the stream mode came later when point-to-point moves were not smooth enough.
- The spec was archived with a warning so nobody codes from it (`software/LISEZ_MOI.md`), and its hardware facts were corrected.
- Some ideas survived: timestamped setpoint queue on the board, dual encoders, limits in three layers, hold on fault.

**Follow-ups:**
- What did you lose by not following the spec?
- What would you keep from it in a v2?

**Traps:** Saying the spec was useless, or that the build follows it.

## Q-PROJ-16
- level: deep
- topic: risk with AI agents on hardware
- type: behavioral

**Question:** What are the specific risks of letting an AI agent work on a physical robot, and how did you mitigate them?

**Expected answer:**
- The agent cannot see the arm: wrong zeros, wrong directions, wrong ratios look fine in the data. Mitigation: visual checks by Jibs written into procedures.
- It proposes untested changes confidently (150 rpm jog speed, release at boot). Mitigation: no motion without explicit request, first motion of each axis validated, one change per flash.
- It can act on hardware through the serial port (flash under power, reading the port during jogging). Mitigation: flashing rules, one program per port, permission prompts that blocked an untested servo write twice.
- Safety enforced in the firmware, independent of generated PC code.

**Follow-ups:**
- Would you let it flash firmware unattended? Under what conditions?
- How do you review generated firmware for safety?

**Traps:** "It was fine because I watched it" without structural safeguards.
