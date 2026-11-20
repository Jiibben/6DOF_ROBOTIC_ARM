# Bring-up ladder: testing the code step by step

> **Corrected 2026-11-18.** This file is a design written in October 2026, before any code; it does not describe the running system (see `GUIDE_UTILISATION.md` and the two `config.h`). Its hardware values were aligned with the built arm on 2026-11-18: encoder channels and J2 ratio. The `armctl` commands below were never implemented; the real bring-up is in `bringup/` and `JOURNAL_2026-11-17_18.md`.

Each stage adds one piece of hardware or one layer of software and has a
pass criterion. No stage starts before the previous one passes; a failed
stage is a bug in the stage's own modules, nothing above it exists yet.
Commands are the ones the code must provide (CLI `armctl`, daemon `armd`,
web UI pages); they are the acceptance interface of the implementation
order in OPEN_QUESTIONS §4. REQ-D06.

Legend: **HW** = hardware present · **E-stop** = a person at the mushroom ·
**slow** = slow mode (REQ-S05) · T*n* = bench test in OPEN_QUESTIONS §3.

## Stage 0: laptop only, no hardware

| # | Test | Command | Pass |
|---|---|---|---|
| 0.1 | protocol codec, both languages | `uv run pytest tests/proto` · `pio test -e native -f test_proto` | golden frames in `protocol/golden/` decode identically in C++ and Python; CRC vectors match `zlib.crc32` |
| 0.2 | firmware pure logic | `pio test -e native` | clamps, state machine (every transition of ARCHITECTURE §2.5 and every illegal one), heartbeat, setpoint queue (sampling, underflow → hold), fault ring, device codecs against manual examples |
| 0.3 | model | `uv run pytest tests/model` | SI ⇄ device round-trips for all six joints from `joints.yaml`; ratio derivation (36.25 / 88.33 / 36); backlash hysteresis; slow-mode scaling; wrap placement |
| 0.4 | calibration schemas | `uv run pytest tests/calibration` | example files load, hash is stable, a typo in a key is rejected |
| 0.5 | control loop with a fake | `uv run pytest tests/control` | late FEEDBACK → repeat, never extrapolate; client heartbeat loss → `Hold` within one tick; arbiter takeover is logged |
| 0.6 | daemon and UI against the stub sim | `uv run armd --backend sim` then open `http://127.0.0.1:8765` | Overview shows six joints moving when `armctl move-j` is sent; state badge follows ENABLE / DISABLE; Plots stream at 25 Hz; closing the tab mid-jog stops the jog |
| 0.7 | layer rule and typing | `uv run lint-imports` · `uv run mypy` · `uv run ruff check` | clean |

## Stage 1: ESP32 alone on USB (HW: DevKit only)

| # | Test | Command | Pass |
|---|---|---|---|
| 1.1 | flash and talk | `pio run -t upload` · `armctl info` | INFO frame: firmware version, protocol version equal to the host's, `n_ch` from build, `MAX_CHANNELS = 8` |
| 1.2 | heartbeat and state | `armctl state --watch` | BOOT → FAULT (self-test fails: no devices) with the fault naming each missing device; `armctl cmd clear` → stays FAULT (correct: self-test still fails) |
| 1.3 | bench firmware flag | `armd --backend serial --no-devices` (CONFIG with `n_ch = 0`) | BOOT → IDLE → READY; HEARTBEAT both ways; stop the daemon → ESP32 FAULT `HOST_LOST` after 200 ms, LOG line with timestamp |
| 1.4 | serial latency (T2) | `armctl bench t2 --cycles 10000` | round-trip p99 and max printed and written to `docs/bench/T2_serial.md`; decides Q9 |
| 1.5 | tick timing (T1, part 1) | `armctl bench t1 --minutes 10 --no-bus` | tick-start jitter p99 < 500 µs, no skipped tick (REQ-P01) |
| 1.6 | rail sense and E-stop observation (Q16) | press and release the mushroom with only the PSUs on | `rails` bits and `estop` in FEEDBACK follow the button within 50 ms; every transition logged |

## Stage 2: one Makerbase driver, motor free on the bench (HW: + one MKS, 24 V, E-stop)

| # | Test | Command | Pass |
|---|---|---|---|
| 2.1 | CAN alive | `armctl raw can 1 40` | 40H reply with firmware ≥ 1.0.9 and calibrated flag; TWAI error counters stay 0 for 1 min |
| 2.2 | configure | `armctl mks setup --id 1` (82H=05, 8C=00 00, 98H=100 ms, 84H=16, 89H on, 83H current) | each write acked; power-cycle → `armctl mks dump` shows which settings persisted (U3) |
| 2.3 | signs and counts (T4 / P-SIGN) | `armctl mks step --id 1 --counts 1000 --slow` | 31H changes by +1000 ± 5; physical direction noted; `direction` written to `joints.yaml` |
| 2.4 | streaming | `armctl bench t3 --channel 0 --unloaded` | 100 Hz F5 stream for 60 s: no missed reply, 31H follows the profile within 50 counts, no audible stepping (REQ-P05) |
| 2.5 | heartbeat layers | kill `armd` while streaming | ESP32 controlled stop; then Makerbase 98H watchdog stops the motor if the ESP32 is reset while a move is active |
| 2.6 | repeat 2.1–2.3 for IDs 2 and 3 | set 8BH one driver at a time | three drivers answer on one bus; termination check: exactly 60 Ω between CANH and CANL with power off |

## Stage 3: one ST3215 on the Waveshare adapter (HW: + adapter, 12 V, one servo)

| # | Test | Command | Pass |
|---|---|---|---|
| 3.1 | bus alive (T5) | `armctl raw sts 4 ping` | PING answered; if not, swap TX/RX once (WIRING §7 step 8) and record which way works |
| 3.2 | read and torque | `armctl sts read 4` · `armctl sts torque 4 off` | position, voltage, temperature plausible; shaft turns by hand with torque off and holds with torque on |
| 3.3 | speed-zero trap | `uv run pytest tests/model -k sts_speed_zero` and `armctl sts move 4 --deg 10 --speed 20` | a commanded speed of 0 is impossible to produce from the model; the 10° move takes the time the speed implies |
| 3.4 | characterisation (T7) | `armctl bench t7 --id 4` | acc unit, max speed, mid-move re-target behaviour, SYNC READ support written to `calibration/servo_params.yaml` |
| 3.5 | three servos | IDs 5 and 6 set, SYNC WRITE to all | `armctl bench t5` cycle time ≈ 1.3 ms; no missed reply in 10 min |

## Stage 4: one AS5600 through the TCA9548A (HW: + mux, one encoder board, a magnet on a shaft)

| # | Test | Command | Pass |
|---|---|---|---|
| 4.1 | I²C alive | `armctl enc status` | TCA answers at 0x70; AS5600 on the selected channel: MD = 1, AGC 30–100, MAGNITUDE stable |
| 4.2 | angle | turn the shaft by hand, Plots page on `enc_raw[0]` | monotonic 0–4095, no jumps except the wrap; 100 Hz samples, no stale reads |
| 4.3 | bus recovery | pull SDA low for 1 s | firmware logs recovery, counter `i2c_err` increments, readings resume without reboot |
| 4.4 | three encoders | all channels | `armctl enc status` lists three healthy encoders; mapping ch5/6/7 = J1/2/3 confirmed by turning each one |

## Stage 5: everything wired, no joint motion (HW: full electronics, motors free or arm assembled and held)

| # | Test | Command | Pass |
|---|---|---|---|
| 5.1 | full tick budget (T1, part 2) | `armctl bench t1 --minutes 10` | all buses active, tick jitter p99 < 500 µs, per-bus transaction times inside ARCHITECTURE §2.3; `docs/bench/T1_timing.md` written |
| 5.2 | complete FEEDBACK | web Overview | all 6 channels present, 3 encoders healthy, counters 0, state READY after `armctl cmd enable` |
| 5.3 | self-test paths | unplug one CAN node / one servo / one encoder in turn | the missing device is reported within 3 ticks (REQ-S06); self-test refuses READY and names it |
| 5.4 | E-stop with the stack up | press the mushroom in READY | state ESTOP, all MKS nodes vanish, `rails` bits drop; release → still ESTOP; `armctl cmd clear` → self-test → boot sequence re-run → IDLE (HOMING_AND_LIMITS §2) |

## Stage 6: one joint assembled and moving (HW: J3 or J1 first; E-stop; slow)

| # | Test | Command | Pass |
|---|---|---|---|
| 6.1 | zero (P-ZERO) | `armctl calibrate zero --joint J3` | `zero_raw` written; wrap position checked |
| 6.2 | boot absolute | power-cycle the drivers, `armctl state` | θ0 matches the link angle to ±0.5° (protractor) without any motion (REQ-F03) |
| 6.3 | first move | web Jog, step +5° / −5° | link moves the right way by the right amount (AS5600 and ruler agree); Δ between AS5600 and motor stays under `b + 0.3°` at rest |
| 6.4 | limits (P-LIMITS, P-LIMITS-CHECK) | `armctl calibrate limits --joint J3` then `armctl calibrate limits-check --joint J3` | `limits.yaml` written; clamp, `LIMIT_HARD` and `ENC_OUT_OF_RANGE` each fire as specified in HOMING_AND_LIMITS §4 |
| 6.5 | host loss while moving | kill `armd` during a jog | controlled stop within 200 ms + 1 ramp; FAULT logged with the ring buffer; restart → Clear → re-home |
| 6.6 | sweeps (T8) | `armctl calibrate sweep --joint J3` | eccentricity map residual RMS ≤ 0.1°, backlash `b` measured; `as5600_J3.yaml` and `backlash.yaml` written |
| 6.7 | repeat 6.1–6.6 for J2 and J1 | J2 with the gravity-hold test T6 first | `mks_current.yaml` written; J2 holds 10 min at 5 poses without 39H error growth |
| 6.8 | servo joints | P-ZERO and P-LIMITS for J4–J6 by hand with torque off | reg 31 and reg 9–12 written and mirrored in `joints.yaml` |

## Stage 7: all six joints, joint space (HW: full arm; E-stop; slow then full)

| # | Test | Command | Pass |
|---|---|---|---|
| 7.1 | synchronised move | `armctl move-j --deg 10,10,10,10,10,10 --speed 0.3` | all joints start and stop within one tick of each other (REQ-F02); logged profile vs measured: tracking lag constant, no overshoot |
| 7.2 | repeatability | `armctl bench repeat --cycles 20` between two poses | J1–J3 ≤ 0.2°, J4–J6 ≤ 0.1° at the output (REQ-P03) |
| 7.3 | full-speed mode | web Overview → Full (confirm) → same move at 60°/s | smooth, within P07 limits, mode reverts to slow after any fault |
| 7.4 | pose teach and replay | web Poses: teach 3 poses by hand (servos torque off) and by jog, run the sequence | sequence runs, pauses and stops cleanly (REQ-F07) |
| 7.5 | logging | open the MCAP of 7.1 in the Replay page and in rerun | every tick present, both clocks, seq without gaps, run metadata with the hashes (REQ-F09, I05) |

## Stage 8: kinematics (needs URDF and Q1/Q3)

| # | Test | Command | Pass |
|---|---|---|---|
| 8.1 | FK | `armctl fk` at 5 poses, measure the TCP with a ruler/jig | within 5 mm before calibration |
| 8.2 | IK round trip | `uv run pytest tests/kinematics` | IK(FK(q)) returns q (or a valid branch) for 10 000 random q inside limits |
| 8.3 | straight line (T9) | `armctl move-l --line 0.2m --v 0.05` | ≤ 2 mm deviation, CAN and servo joints without visible lag against each other (REQ-P04, MOTION §4) |
| 8.4 | kinematic calibration (T10) | `armctl calibrate kinematic --poses 20` | URDF updated; line test ≤ 1 mm |

## Stage 9: teleop, simulation parity, research extras

| # | Test | Command | Pass |
|---|---|---|---|
| 9.1 | gamepad teleop | `armctl teleop --device gamepad` | input-to-motion ≤ 50 ms, deadman release → hold, no quantisation reaching the joints (REQ-F06, P06) |
| 9.2 | sim parity | run the Stage 7 script with `Arm.local(SimBackend)` and against `armd` | same script, same API, same log schema (REQ-F10) |
| 9.3 | slow trim (REQ-F11) | enable per joint after T8 | no hunting at rest over 10 min; position error at rest ≤ 2 LSB |

## Rules for every stage with motion

- Slow mode, a person at the E-stop, the arm away from people and the table edge, and the script carries the `--i-am-at-the-estop` flag.
- The first move of any new joint is ±2° by step, never continuous.
- A stage that moves the arm is run from a committed script or a `Procedure`, and the MCAP of the run is kept under `docs/bench/`.
