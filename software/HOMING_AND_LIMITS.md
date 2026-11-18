# Homing and limits without limit switches

The arm has no limit switches and none are planned. Position at power-up and
joint limits both come from the encoders: the AS5600 on the output of J1–J3
(and the motor encoder behind it, hence "dual"), and the ST3215's own
absolute encoder on J4–J6. This document says exactly how, in which order,
and what the three layers of limit protection are. Requirements: REQ-F03,
REQ-S01, REQ-S10.

Assumption: **all three AS5600 are fitted, including J1** (OPEN_QUESTIONS Q5).
Without the J1 encoder there is no way to know the base angle at boot short
of a homing move against a stop, which this design does not do.

## 1. Why it works

| Joint | Absolute source at power-up | Range vs one turn | Ambiguity |
|---|---|---|---|
| J1–J3 | AS5600 on the joint axis, 12-bit, one turn | ±170° / ±100° / ±130° < 360° | none, provided the AS5600 wrap (4095 → 0) lies in the unused arc (§3.3) |
| J4–J6 | ST3215 internal magnetic encoder, 0–4095 over one turn | ±180° / ±95° / ±180° | J4 and J6 use the full turn: the servo's zero (reg 31) must sit at the centre of the range and the firmware refuses a target that crosses the wrap; power-cycle absoluteness to confirm in T7 |

The motor-side MT6816 in the Makerbase drivers is **not** absolute across
power cycles (manual: cumulative "after power-on", U3). It is the fast,
fine reference for the control loop; the AS5600 gives it its zero.

## 2. "Homing" = boot sequence, no motion

Runs on every entry into IDLE from BOOT, and **again after every ESTOP or
actuator power loss**, because the Makerbase count restarts when driver
power returns while the ESP32 stays powered (buck is upstream of the E-stop).

```
for each MKS joint j (J1–J3):
  1. firmware: self-test — AS5600 MD=1, ML=0, MH=0, AGC in band; MKS answers 40H
  2. host:  raw = median of 16 AS5600 reads (≈ 20 ms)
  3. host:  θ0 = unwrap(map_j(raw)) · dir_enc − zero_j                       (ENCODERS §4)
  4. host:  assert θ_min − margin ≤ θ0 ≤ θ_max + margin  else REFUSE (see §5)
  5. host → RAW: MKS 92H  (current motor position := 0)                     (MOTION §2.4)
  6. host:  limits in counts for CONFIG:
              min_counts = (θ_min − θ0) · k_j · dir_j,  max_counts = (θ_max − θ0) · k_j · dir_j
            limits in encoder LSB:  enc_min, enc_max = the calibrated arc of the joint (constant per calibration)
for each STS joint j (J4–J6):
  7. host:  pos = present position (reg 56); θ0 = (pos − 2048) / 11.378 · dir_j
  8. host:  assert inside limits else REFUSE; angle-limit registers 9–12 were written at calibration time
host → CONFIG (all channels: count window, step/speed/acc caps, enc arc, cal_hash)
ESP32 → ACK with hash → state IDLE → READY on ENABLE
```

Motion then starts from θ0 (REQ-S04). Nothing has moved.

## 3. Limits: three layers, two encoders

### 3.1 Layers

| Layer | Where | Acts on | Reaction |
|---|---|---|---|
| L1 planner | host `model` + `trajectory` | targets and whole trajectories in SI; soft limits = `limits_deg` ± `margin` | reject the request before it starts; clamp jog targets |
| L2 primary firmware | ESP32 `core/Clamp`, motor-count window from CONFIG | every commanded target per tick, plus per-tick step and speed caps | clamp to the window and set a `clipped` flag in FEEDBACK; **measured** motor position beyond window + hard margin → FAULT `LIMIT_HARD` |
| L3 cross-check firmware (J1–J3) | ESP32, AS5600 raw against the calibrated arc `[enc_min, enc_max]` | measured output angle every tick | outside the arc → FAULT `ENC_OUT_OF_RANGE` (controlled stop); also the Δ monitor of ENCODERS §8 (belt slip, wrong zero, wrong sign) |
| L3' device (J4–J6) | ST3215 angle-limit registers 9–12 (hardware guard) | servo-internal | servo refuses the goal; firmware sees `pos` not following and reports |
| not used | Makerbase 88H / 9DH stall and deviation protection | — | off for bring-up (Q6): releasing the shaft under gravity is worse than the fault it prevents |

Both L2 and L3 are evaluated on *measured* values, so a wrong sign in
`joints.yaml` is caught at the first move: the AS5600 leaves the arc or the Δ
monitor fires within a few ticks in slow mode.

### 3.2 Margins (defaults in `joints.yaml`, tuned by P-LIMITS)

| Joint | Mechanical stop (from guide) | Soft limit margin | Reason |
|---|---|---|---|
| J1 | ±170° | 3° | rigid, low load |
| J2, J3 | ±100°, ±130° | 5° | belt compliance and gravity; the AS5600 lags the motor under load |
| J4–J6 | ±180°, ±95°, ±180° | 2° | servo-internal |

Hard margin for the FAULT threshold in L2 = soft margin + 2°.

### 3.3 Where the AS5600 wrap must be

The AS5600 reads 0…4095 over one turn and wraps. The zeroing procedure
checks that the wrap falls in the unused arc of the joint (J1 has 20° spare,
J2 160°, J3 100°). If it does not, the magnet is rotated in its holder
(it is glued only after this check) or `zero_raw` is chosen so that the
unwrap guard (ENCODERS §4) never sees a wrap inside the usable range. The
firmware's arc test uses modular arithmetic and does not care; the host's
unwrap does.

## 4. Procedures (one-time, arm assembled, person at the E-stop)

All are `Procedure` objects (REQ-D05) runnable from `armctl calibrate …` and
the web Calibration page.

| ID | Procedure | Steps | Output |
|---|---|---|---|
| **P-SIGN** (= T4) | motor and encoder signs | per MKS joint, motors free or arm in a safe pose: F5 +1000 counts in slow mode; read 31H sign and AS5600 delta sign; physical direction by eye; write `direction` and `output_encoder.direction` | `joints.yaml` signs |
| **P-ZERO** | zero pose | per joint: bring the link to its physical reference (jig / spirit level / CAD mark) by slow jog (J1–J3) or by hand with torque off (J4–J6); confirm; record the median of 32 AS5600 reads as `zero_raw`, or write ST3215 reg 31 so that present position = 2048; check the wrap position (§3.3) | `joints.yaml` `zero_raw`, reg 31 mirrored |
| **P-LIMITS** | limit discovery | per joint, slow mode at 2°/s, 1° steps toward each stop; stop when the operator presses "stop" **or** the Δ monitor shows the output no longer following the motor (contact) **or** 39H error exceeds a threshold; back off 2°; record the AS5600 reading of the stop; soft limit = stop − margin. J4–J6: by hand with torque off, read present position at the stop | `limits.yaml` + `limits_deg` updated |
| **P-LIMITS-CHECK** | verification | with the limits configured: (a) command a target 10° past each soft limit → expect clamp + `clipped` flag, no FAULT; (b) temporarily configure a limit 5° *inside* the current position and send ENABLE_MOTION → expect FAULT `LIMIT_HARD` within 3 ticks and a controlled stop; (c) J1–J3: with motors holding, mis-set `enc_max` by 10° below the current reading → expect `ENC_OUT_OF_RANGE` | `docs/bench/limits_check.md` |
| **P-REHOME** | after an E-stop | the boot sequence of §2 re-run from the UI "Clear" button; the UI shows θ0 before and after and refuses Clear if the difference to the last known position exceeds `b + 1°` without an acknowledgement (the arm may have been moved by hand while power was off, which is fine, but should be seen) | log entry |

## 5. Failure cases at boot and what happens

| Observation | Meaning | Behaviour |
|---|---|---|
| AS5600 `MD = 0` or AGC out of band on a joint | magnet missing, bracket moved, cable | self-test fails → stays in BOOT → FAULT; UI names the joint |
| θ0 outside limits + margin on J1–J3 | arm parked past a soft limit (pushed by hand) or wrong zero | refuse READY; offer "recovery jog" at 1°/s away from the limit, only towards the centre, only with a held button |
| ST3215 position outside limits | same | refuse ENABLE for that channel; ask to move it by hand with torque off |
| `cal_hash` mismatch between host files and firmware ACK | stale CONFIG | refuse to run (REQ-I03) |
| Δ between AS5600 and motor grows while moving | belt tooth jump, slipped pulley, wrong sign | FAULT, re-run P-ZERO for that joint |

## 6. What this costs and what it buys

Costs: one AS5600 and bracket per large joint (already in the design), the
P-ZERO and P-LIMITS procedures once, a 20 ms read at boot, and the rule that
every actuator power loss re-runs the boot sequence.

Buys: no homing motion ever (the arm can be enabled in any pose), limit
protection that acts on the *link* and not only on the motor, and detection
of belt slip and wrong calibration on the first slow move instead of at the
first crash.
