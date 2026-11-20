# Encoders, calibration and backlash

> **Corrected 2026-11-18.** This file is a design written in October 2026, before any code; it does not describe the running system (see `GUIDE_UTILISATION.md` and the two `config.h`). Its hardware values were aligned with the built arm on 2026-11-18: J2 reduction (53-tooth pulley, 88.33) and the figures derived from it; I²C speed.

Covers REQ-F03, REQ-F08, REQ-F11, REQ-P03. Research basis: research/as5600_calibration.md (TI SBAA539 and the TCA9548A datasheet were read in full; **the AS5600 datasheet itself could not be fetched**, so AS5600 register facts below are from mirrors and background knowledge and are tagged [M] until checked against ams DS000365).

## 1. Why two encoders on J1–J3

| Encoder | Where | Resolution at the joint | Sees backlash? | Absolute? |
|---|---|---|---|---|
| MT6816 inside the Makerbase | motor shaft, before gearbox and belt | 0.022°/R: 0.0006° (J1), 0.0003° (J2), 0.0006° (J3) [D] | no (it is upstream of it) | single-turn only; multi-turn counter resets at power-on [V] |
| AS5600 on the bracket | joint output axis | 0.0879° (12-bit) [V] | yes | yes, single turn |

The motor encoder is fine and fast but blind to everything between the motor and the link: gearbox backlash, belt tooth clearance, belt stretch, pulley play, and a slipped belt. The AS5600 is coarse and slow but tells the truth about the link. The software uses each for what it is good at:

- **Motor encoder**: the Makerbase's own 10 kHz loop, velocity, and the high-resolution *reference* during calibration sweeps.
- **AS5600**: absolute position at boot (no homing), the measurement that defines backlash and belt compliance, a slow trim of the commanded position (optional, REQ-F11), and belt-slip detection.

J4–J6 (ST3215) have their encoder on the output shaft of the servo [V] and need no second encoder; the only backlash left there is in the printed couplings, which calibration of the kinematics (§7) absorbs.

## 2. Ratios and unit math [D]

| Joint | Chain | R | motor counts per joint rev | motor counts per AS5600 LSB |
|---|---|---|---|---|
| J1 | 10:1 planetary × GT2 40T→145T (3.625) | 36.25 | 593 920 | 145 |
| J2 | 50:1 × HTD3M 30T→53T (1.767) | 88.33 | 1 447 253 | 353 |
| J3 | 10:1 × HTD3M 20T→72T (3.6) | 36 | 589 824 | 144 |

The last column is the reason the AS5600 must not close a fast outer loop on the motor: one LSB of joint encoder is 144–353 motor counts, so a naive outer loop would hunt across that band. Belt tooth counts and pulley teeth come from the mechanical guide and BOM; confirm the 72T elbow pulley (the guide notes 72 vs 80 was once discussed).

## 3. AS5600 setup

### 3.1 Registers used [M — verify against DS000365]

RAW ANGLE 0x0C/0x0D (unfiltered by ZPOS/MPOS), ANGLE 0x0E/0x0F, STATUS 0x0B (bits MD magnet detected, ML too weak, MH too strong), AGC 0x1A (0–128 at 3.3 V), MAGNITUDE 0x1B/0x1C, CONF 0x07/0x08 (power mode, hysteresis, output stage, slow-filter, fast-filter threshold, watchdog). The ZPOS/MPOS/MANG registers and the **BURN** commands (one-time programmable) are **never** used: zero and direction are handled in software, and a burn is irreversible.

Configuration: hysteresis **off** (it would add a 1–3 LSB dead band exactly where reversals are measured); slow filter at the default 16× for bring-up, reduce to 8× if the filter latency shows in step responses; fast-filter threshold off. Filtering, unwrapping and rate limiting are done in software.

### 3.2 Magnet and mechanical acceptance (per joint, before calibration)

The guide specifies Ø4 × 2 mm diametral magnets in PETG brackets at a 1–2 mm gap. Acceptance test at assembly:

1. STATUS: MD = 1, ML = 0, MH = 0 across the full joint range.
2. AGC inside 30–100 (of 128 at 3.3 V) across the range; adjust the gap until it sits near mid-range. AGC drifting with angle means the magnet is tilted or off-centre; fix mechanically first, calibrate second.
3. MAGNITUDE stable to within ±10 % over the range.
4. Record AGC/MAGNITUDE per joint in `calibration/` as the baseline for runtime monitoring (§8).

## 4. Absolute position at boot (REQ-F03)

```
θ_joint = unwrap( map_j( raw_AS5600 ) ) · dir_j − zero_j
```
`map_j` is the eccentricity/non-linearity correction from §5, `zero_j` the joint zero from §7, `dir_j` ±1. Then the Makerbase coordinate is set to 0 at the current motor position (`92H`) and the host keeps θ₀ (MOTION_CONTROL §2.4). The joint range never crosses the AS5600's 0/360 wrap: mount each magnet so that the wrap point lies outside the mechanical range (J1 ±170° leaves only 20° — put the wrap in that gap). Unwrap is still implemented as a guard.

## 5. AS5600 eccentricity calibration (per joint)

### 5.1 The error being corrected

A magnet that is off-centre, tilted or at a varying gap produces an angle error that is mostly a **first harmonic** over one revolution (one sine wave per turn), with smaller second and higher harmonics [V, TI SBAA539 §4]. TI's simulations use 0.1 mm eccentricity and 2° tilt as representative cases; peak values are only in figures and depend on the magnet. With PETG brackets, expect visible errors of the order of 0.5–3° [M] — far above the 0.088° LSB, so calibration is mandatory for REQ-P03.

### 5.2 Reference

The Makerbase motor encoder scaled by R is the reference: it has 144–353× the resolution of the AS5600. Its own imperfections (backlash, belt compliance) are *direction-dependent*; the eccentricity error is *direction-independent*. Sweeping in both directions and averaging separates them [D]:

```
e_fwd(θ) = AS5600(θ) − motor(θ)/R        (sweep +)
e_rev(θ) = AS5600(θ) − motor(θ)/R        (sweep −)
eccentricity(θ) = ( e_fwd + e_rev ) / 2
backlash(θ)     =   e_fwd − e_rev          (→ §6)
```

### 5.3 Procedure

1. Joint in slow mode, low gravity load where possible (J2 with the arm pointing up / J3 folded) so belt stretch is small and roughly constant; the arm must be fully assembled (bracket flex is part of what is being calibrated).
2. Sweep the full usable range at constant slow speed (≈ 5°/s) forward, then backward, twice. Log `(motor counts, AS5600 raw, AGC, STATUS)` every tick (100 Hz → ≈ 0.05°/sample).
3. Reject samples with ML/MH set or AGC outside the acceptance band.
4. Compute `eccentricity(θ)` on a grid (0.5° bins, averaged).
5. Fit `a1 sinθ + b1 cosθ + a2 sin2θ + b2 cos2θ` by least squares on the full-turn joint (J1, 340° of 360°); on limited-range joints (J2 ±100°, J3 ±130°) a full-turn Fourier fit is ill-conditioned: use a **lookup table over the used range** (1° bins, linear interpolation, clamped outside) [D, TI §6 recommends LUTs of 8–32 points for the full turn].
6. Validate on a held-out sweep: residual RMS target ≤ 0.1°, peak ≤ 0.2°. If the residual is structured, add harmonics (J1) or halve the bin size (J2/J3).
7. Save `calibration/as5600_Jn.yaml` with the map, the fit residual, AGC baseline, date and the motor-encoder zero used.

### 5.4 What the result is good for

After this step the AS5600 reads the link angle to ≈ ±0.15° anywhere in the range, which is what REQ-P03 (0.2°) needs. It does not change the Makerbase's own loop; it changes how the host interprets the joint encoder and where it places the zero.

## 6. Backlash: measurement and compensation (REQ-F08)

### 6.1 What is in it

Gearbox backlash (budget planetaries: typically specified ≤ 1° or in arcmin [M, check the datasheet of the salvaged MG17/EG23/PLE23 units]), belt tooth clearance and pulley play (small but present), belt stretch under load (compliance: not a dead band but an elastic deflection that depends on torque, so on J2/J3 it depends on the pose), and bracket flex. Dual encoders measure the sum.

### 6.2 Measurement

From the §5 sweeps: `backlash(θ) = e_fwd − e_rev`. Expect it nearly constant over the range (dead band b) plus a slowly varying part on J2/J3 (compliance). Also do a dedicated reversal test at 5 angles: move +5° then −5° in 0.1° steps; the motor-angle interval over which the AS5600 does not move is b directly. Report b per joint, and the compliance slope (°/N·m) if the arm's weight makes it visible.

### 6.3 Compensation model (baseline)

Classic dead-band model: the link lags the motor by b/2 in the current direction of motion.

```
motor_cmd = ( θ_target + (b_j/2)·s_j ) · k_j         s_j = sign of the last commanded motion on joint j
```

- At boot `s_j` is unknown: initialise to 0 (mid-band) and let the first move resolve it; the first-move error is at most b/2.
- Direction changes are applied only when the commanded motion actually reverses by more than a hysteresis of b/4, to avoid flipping on noise.
- For pick-and-place final positions, an optional **consistent approach direction** per joint (overshoot by b and come back) removes the residual entirely at the cost of cycle time (REQ-F07 taught poses store the approach direction).

### 6.4 Slow trim with the AS5600 (REQ-F11, optional)

When a joint is at rest (profile velocity 0 for > 200 ms), compare the calibrated AS5600 angle with the target; if |error| > 2 LSB apply a one-shot correction of the motor target, limited to ±b and rate-limited to one correction per 500 ms. This absorbs belt stretch and the boot-time band ambiguity without any risk of hunting during motion. It is off by default until TEST T8 shows it is stable.

### 6.5 What this cannot do

Compensation acts on the *command*; during a motion the link still crosses the dead band at every reversal, which shows as a brief pause of the link while the motor moves. Paths that reverse a joint mid-stroke (drawing) will show it. The real cure is mechanical (belt preload, better gearbox); the software measures it so the mechanical decision is informed.

## 7. Joint zero and kinematic calibration

- **Joint zero** (`zero_j`): defined in the URDF zero pose. For J1–J3 set by placing the arm in a mechanical reference (jig, spirit level on the links, or a dial on the base) and recording the calibrated AS5600 value. For J4–J6 written into the servo's position-offset register *and* mirrored in `calibration/`.
- **Kinematic calibration** (REQ-P04): after the joints are correct, link lengths and axis offsets of the printed structure are fitted by least squares from ≥ 20 poses touching a fixed point with a pointed tool, or from AprilTags seen by a fixed camera (research/kinematics_motion.md §8). The fitted parameters update the URDF's joint origins; the CAD values are the initial guess.

## 8. Runtime monitoring with the two encoders

Per tick on J1–J3 the host computes `Δ = AS5600_cal − (motor/R − θ₀_offset)`.

| Condition | Meaning | Action |
|---|---|---|
| |Δ| ≤ b + 0.3° | normal | — |
| |Δ| grows by > 1° within 1 s while moving | belt tooth jump / slip | FAULT (controlled stop), re-zero needed |
| |Δ| steady but > b + 0.5° at rest | compliance under load or calibration drift | log; trim (§6.4) if enabled |
| AGC leaves the baseline band, or ML/MH, or MD = 0 | magnet/bracket problem | FAULT, encoder stale |
| Makerbase 39H angle error > threshold | motor losing its own loop (stall) | FAULT |

Thresholds are initial values to be set from the TEST T8 data.

## 9. TCA9548A notes [V, TI datasheet rev H]

Address 0x70 (A0–A2 to GND); one control byte, bit n = channel n, 0x00 = none (power-up default); 400 kHz max (100 kHz as built); RESET active-low with pull-up, wired to a GPIO for recovery; per-channel pull-ups (2.2 kΩ in the electrical design); the three AS5600 share address 0x36, one per channel. Cost per encoder read ≈ 0.2 ms at 400 kHz [D]. After any reset the channel must be re-selected.
