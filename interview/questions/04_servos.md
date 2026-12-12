# Questions — Wrist: ST3215 serial bus servos and the servo board firmware (J4–J6)

## Q-SRV-01
- level: basic
- topic: bus servo basics
- type: concept

**Question:** What is a "smart" serial bus servo, and how is it different from a hobby RC servo?

**Expected answer:**
- Motor + gearbox + driver + **12-bit magnetic encoder on the output** (4096 steps/turn) + a microcontroller running a **position PID loop** and a speed/acceleration profile.
- Commanded over an **addressed half-duplex serial bus** (one data wire, daisy-chained), by reading and writing a **register table**; it **reports back** position, speed, load, voltage, temperature, error flags.
- A hobby servo takes a 1–2 ms pulse at 50 Hz, uses a potentiometer, covers ~180°, gives no feedback, and needs one signal wire per servo.

**Follow-ups:**
- What does the master gain from the feedback in your firmware? (stall detection, friction correction, `diag`, stream-mode tracking)
- What does it *not* tell you? (backlash of the printed parts after the output shaft)

**Traps:** saying the ST3215 is "a stepper" or that it is commanded by PWM; claiming the encoder sees the joint itself.

## Q-SRV-02
- level: basic
- topic: IDs and mapping
- type: numbers

**Question:** Which servo ID drives which joint, and why are they not in order?

**Expected answer:**
- J4 = ID 4 (forearm roll), **J5 = ID 6** (wrist pitch), **J6 = ID 5** (tool roll) (`firmware_servos/include/config.h:30-34`).
- The IDs were already assigned (4, 5, 6) when first scanned; who set them is not documented. Rather than rewrite IDs in EEPROM, a table maps axis → ID.
- The first table had 5 and 6 swapped; Jibs found it by jogging on 18 Nov and the config was corrected.

**Follow-ups:**
- How would you re-ID a servo safely on a shared bus? (one servo connected at a time, unlock reg 55, write reg 5, relock, PING the new ID)
- What else had to be redone after the swap was found? (zeros/limits taught under the wrong name)

**Traps:** inventing a reason like "ID 5 was broken"; not knowing that mapping must be verified physically.

## Q-SRV-03
- level: basic
- topic: resolution
- type: numbers

**Question:** What is the angular resolution of the wrist servos, and how many steps is one degree?

**Expected answer:**
- 12-bit absolute magnetic encoder: 4096 steps per turn → **0.0879° per step**, **11.378 steps per degree**.
- Present position masked to 12 bits (`sts.cpp:98`).
- Telemetry quantisation at the PC: 0.088° at 25 readings/s, which is why a frozen reading at low speed is not a stop.

**Follow-ups:**
- Resolution vs accuracy: what accuracy does the ST3215 have? (not documented)
- At 1°/s, how long does one step take? (≈ 88 ms)

**Traps:** confusing resolution with accuracy or repeatability; quoting 360/4095 without comment.

## Q-SRV-04
- level: basic
- topic: physical layer
- type: concept

**Question:** Describe the physical link between the Waveshare board's ESP32 and the servos.

**Expected answer:**
- UART2 on **GPIO18 = RX, GPIO19 = TX**, **1 000 000 baud 8N1** (`config.h:8-10`) → 10 µs per byte.
- The board merges TX/RX onto **one half-duplex data wire**; the firmware has **no direction GPIO**, so switching is automatic in hardware; bring-up observed **no echo** of the requests.
- 3-wire daisy chain (12 V, GND, DATA): board → J4 → J5 → J6.

**Follow-ups:**
- Why does the driver still filter an echo? (robustness: identical frame skipped, `sts.cpp:56-57`)
- Why `bus.flush()` after writing? (wait until the request has left before listening)

**Traps:** describing it as RS-485 or as full duplex; claiming to know the exact direction circuit (it is not documented in the repo).

## Q-SRV-05
- level: basic
- topic: holding rule
- type: design-choice

**Question:** What happens to the wrist when the servo board boots?

**Expected answer:**
- ST3215s **start free** (torque off). The firmware holds them at boot (`TENIR_AU_DEMARRAGE`, `config.h:42`), then runs `diag`, then waits: nothing moves without an order.
- `tenir()`: read position → write goal = current position at slow speed (200 steps/s, acc 20) → torque on → wait 300 ms → accept if torque on and moved ≤ 12 steps (≈ 1°) (`mouvement.cpp:10-32`).
- Tested on all three and after a reboot: none moved a step.

**Follow-ups:**
- Why write the goal before enabling torque? (a stale RAM goal could make it jump)
- Why does the main board not need this? (Makerbase drivers lock by themselves at power-up)

**Traps:** "the servos hold because the firmware sends torque on" without the goal-first detail.

## Q-SRV-06
- level: basic
- topic: command set
- type: concept

**Question:** What commands does the servo board accept, and which ones exist only on this board?

**Expected answer:**
- Shared with the main board: `qui`, `diag`, `etat`, `tiens [axe]`, `libre <axe>`, `zeros`, `zero [axe [val]]`, `limites [axe min max]`, `jog`/`pas`/`va`/`limite min|max`/`fin`, `bouge a b c [t=S]`, `duree a b c`, `flux` / `c t a b c` / `stop`.
- Servo-only: `centre <axe>` (recentre) and `kp` / `kp <axe> <0..254>`.
- Replies are parsable: `DIAG;…`, `ETAT;…`, and one final `REP;ok;…` / `REP;refus;…` per motion.

**Follow-ups:**
- Why keep the same command set on both boards? (the PC tools choose the board by axis and treat both alike; the same module was meant to move to the main ESP32)
- What stops a `bouge` in progress? (any character on the serial port)

**Traps:** listing `courant` or `microstep` (main board only).

## Q-SRV-07
- level: basic
- topic: actuator choice
- type: design-choice

**Question:** Why servos at the wrist and steppers at the shoulder, elbow and base?

**Expected answer:**
- Mass at the end of the arm costs torque everywhere upstream: 1 kg at ~0.44 m from J2 (L1 200 + L2 236.5 mm) = ~4.3 N·m at the shoulder.
- ST3215: ~55 g, motor + gearbox + driver + absolute encoder, one daisy-chained cable, 26 CHF; 2.9 N·m stall is enough for a light tool at 100.7 mm (0.5 kg → 0.49 N·m). Continuous wrist payload ~0.5–0.8 kg (design notes).
- J1–J3 need tens of N·m: steppers with 10:1 / 50:1 gearboxes and belts (36.25 / 88.33 / 36), salvaged hardware, closed-loop MKS drivers.

**Follow-ups:**
- Upgrade path for more payload? (STS3250 drop-in on J5, or a 2:1 stage)
- What do you lose with servos? (tunable only through registers, one-turn range with a seam, limited torque)

**Traps:** "servos are more precise than steppers" without nuance.

## Q-SRV-08
- level: intermediate
- topic: packet format
- type: whiteboard

**Question:** Write the packet format of the Feetech STS protocol and derive the checksum. Compute the frame that moves servo ID 6 to raw 2048 at 400 steps/s with acceleration 20, as your firmware sends it.

**Expected answer:**
- `FF FF ID LEN INSTR P1..Pn CHK`, `LEN = n + 2`, `CHK = ~(ID + LEN + INSTR + ΣP) & 0xFF`, little-endian.
- Firmware writes 7 bytes at reg 41: acc, posL, posH, timeL, timeH, speedL, speedH.
- Params `29 14 00 08 00 00 90 01`; LEN 0x0A; INSTR 03; sum = 0xE9; CHK = 0x16.
- Frame `FF FF 06 0A 03 29 14 00 08 00 00 90 01 16`, 14 bytes = 140 µs at 1 Mbit/s.

**Follow-ups:**
- What does the reply look like? (`FF FF 06 02 ERR CHK`, 6 bytes)
- What errors does this checksum miss? (compensating errors in the sum; it is not a CRC)

**Traps:** including `FF FF` in the sum; big-endian position; forgetting the two goal-time bytes.

## Q-SRV-09
- level: intermediate
- topic: control table
- type: concept

**Question:** Explain the EEPROM / RAM split of the servo's register table, with the registers your firmware uses.

**Expected answer:**
- EEPROM (persistent, behind lock reg 55): ID 5, baud 6, return delay 7, response level 8, angle limits 9–12, Kp/Kd/Ki 21/22/23, offset 31, mode 33.
- RAM (volatile): torque 40, acceleration 41, goal position 42–43, goal time 44–45, goal speed 46–47, lock 55, feedback 56–66 (position, speed, load, voltage, temperature, moving).
- Used: 21 (`kp`), 31 (read after `centre`), 33 (diag), 40 (0/1/128), 41–47 (one write), 55, 56–66 (reads).

**Follow-ups:**
- Why must the hot path only touch RAM? (EEPROM wear)
- Which EEPROM writes does your firmware ever do? (`kp`, `centre` only, both re-read)

**Traps:** saying zeros are stored in the servo (they are in ESP32 NVS; only the centring offset is in the servo).

## Q-SRV-10
- level: intermediate
- topic: own driver
- type: design-choice

**Question:** Why did you write your own 180-line driver (`sts.cpp`) instead of using the Feetech/Waveshare library?

**Expected answer:**
- The repo does not state it explicitly; visible reasons: a **provably read-only** bring-up program, full control of **timeouts, retries and echo handling** on an undocumented half-duplex circuit, no dependency, small enough to audit, meant to move unchanged to the main ESP32.
- It reuses the SDK's register layout (`WritePosEx` = 7 bytes at 41), so behaviour matches the reference.
- Cost: quirks found by hand (load sign bit 10).

**Follow-ups:**
- What would you take from the library if you had to? (SYNC READ/WRITE helpers)
- How did you test the driver without risk? (bring-up 06: PING + READ only)

**Traps:** claiming the library "didn't work" or inventing a measured reason.

## Q-SRV-11
- level: intermediate
- topic: sign conventions in registers
- type: debugging

**Question:** During bring-up the load register read 1088 on a servo that was barely loaded. What was going on?

**Expected answer:**
- Load is **sign-magnitude with the sign in bit 10**, magnitude 0…1000 (0.1 % of max torque). 1088 = 1024 + 64 → **−6.4 %**.
- The bring-up code decoded it with bit 15 (`bringup/06_servos_lecture/src/main.cpp:132`); fixed in `sts.cpp:100-103`.
- Other fields differ: speed bit 15, offset bit 11.

**Follow-ups:**
- How would you have caught it earlier? (push the horn by hand in both directions and watch the raw value)
- Why sign-magnitude rather than two's complement? (vendor choice; you must read the table)

**Traps:** "a sensor glitch"; assuming two's complement for all registers.

## Q-SRV-12
- level: intermediate
- topic: angle mapping
- type: whiteboard

**Question:** Write the conversion between joint angle and raw servo position used by the firmware, and compute the raw goal for J5 = +30°.

**Expected answer:**
- θ = s · (raw − zero) · 360/4096; raw = zero + round(s · θ · 4096/360) (`memoire.cpp:44-56`).
- Refused if raw ∉ [20, 4075]; no wrap-around.
- J5: zero 2048, s = +1 → 2048 + 341 = **2389**.

**Follow-ups:**
- What range does zero 2048 give? (±178.2°)
- Where is the zero stored? (ESP32 NVS, namespace `servos6dof`)

**Traps:** adding modulo-4096 wrap (the servo does not cross the seam in position mode).

## Q-SRV-13
- level: intermediate
- topic: seam and recentring
- type: debugging

**Question:** The wrist pitch could only bend about 30° in one direction, though nothing touched mechanically. Why, and what did you do?

**Expected answer:**
- In position mode the ST3215 does not cross 4095 → 0. J5's zero was raw **360**: reachable negative range = (360 − 20) × 0.0879 = **29.9°**.
- Fix: `centre J5` writes 128 to reg 40; the servo computes an offset (reg 31) so the current position reads 2048; the seam moves half a turn away → ±178°.
- Done 24 Nov on J5 (servo released first, wrist held by hand), then J6, J4; offsets −1333 / −1602 / +1695; survives a 12 V cut.

**Follow-ups:**
- Why was this blocked on 18 Nov? (permanent write into the servo, stopped twice by the permission system)
- What must be redone after `centre`? (zero; `centre` stores a provisional zero automatically)

**Traps:** blaming the mechanics or the limits; saying `zero J5 2048` alone restores it.

## Q-SRV-14
- level: intermediate
- topic: transaction timing
- type: numbers

**Question:** How long does one stream-mode cycle take on the servo bus, and does the bus limit your 50 Hz rate?

**Expected answer:**
- Per axis: READ 8 B + reply 12 B + WRITE 14 B + ack 6 B = 40 B = **400 µs** + turn-arounds.
- Three axes: 120 B ≈ **1.2 ms**; measured board cycle **2 ms** for a 20 ms period → not the bottleneck.
- The hidden cost is the timeout: 8 ms × 2 tries per failed read.

**Follow-ups:**
- What dominates on the PC side? (115200 baud: setpoint ~2.6 ms; diagnostic lines ~115 B/cycle ≈ 10 ms)
- What would SYNC WRITE + SYNC READ save? (roughly 1.2 → 0.8 ms and fewer turn-arounds)

**Traps:** forgetting the ack packets; computing with 8 bits per byte instead of 10.

## Q-SRV-15
- level: intermediate
- topic: SYNC WRITE
- type: design-choice

**Question:** Why don't you use SYNC WRITE to command the three servos at once?

**Expected answer:**
- SYNC WRITE (0x83, broadcast) gets **no reply**, so no per-servo acknowledgement; the firmware's safety counts failed writes (5 in a row = stop, `config.h:129`).
- At 50 Hz, three individual writes ~400 µs apart are negligible versus 20 ms; bus load is 2 ms out of 20.
- SYNC READ support on these servos was an open question in the design.

**Follow-ups:**
- When would you switch? (higher rate, or on the merged ESP32 where cycle time is shared)
- How would you keep fault detection with SYNC WRITE? (check each servo's position reply every cycle)

**Traps:** saying the servos don't support SYNC WRITE (they do per the protocol).

## Q-SRV-16
- level: intermediate
- topic: move timing
- type: whiteboard

**Question:** Derive the duration of a point-to-point move with the servo's trapezoidal profile, and the cruise speed that makes it last a given time T.

**Expected answer:**
- Distance p, cruise v, acceleration a: if p < v²/a (triangle) T = 2√(p/a), else T = p/v + v/a (`mouvement.cpp:254-259`).
- Inverse: v² − aT·v + a·p = 0 → v = (a/2)(T − √(T² − 4p/a)), smaller root; fallback √(pa) if T too short; clamp 20…400 (`mouvement.cpp:262-267`).
- Example: 30° = 341 steps, a = 2000, v = 400 → 0.853 + 0.2 = **1.05 s**; to last 4.4 s: v ≈ **79 steps/s**.

**Follow-ups:**
- Where does a = 2000 steps/s² come from? (acc code 20 × ~100 steps/s² per unit, third-party table, not confirmed)
- How do both boards arrive together? (dry run `duree`, common `t=`; measured skew 0.05–0.25 s)

**Traps:** taking the larger root; claiming the acceleration unit was measured.

## Q-SRV-17
- level: intermediate
- topic: friction at arrival
- type: debugging

**Question:** In the jog, J4 kept reporting "the axis forced" (blocked) on small steps, but nothing was in the way. What was it and how did you fix it?

**Expected answer:**
- Friction: the servo stops **7–10 steps (0.6–0.9°) short** with 6–9 % load; the old rule "arrived within 8 steps" called it a stall.
- New logic: finished = stopped (±3 steps for 400 ms); if residual > 3 steps, shift goal by the residual (max 3 passes); stall only if > 34 steps (≈ 3°) (`mouvement.cpp:117-141`, `config.h:79-90`).
- After: ±1 to ±45° steps on J4 all accepted, measured to 0.1°.

**Follow-ups:**
- Why does a P-controlled servo stop short? (torque ∝ error falls below static friction; dead zone)
- What alternative inside the servo? (Ki register 23, or higher Kp)

**Traps:** "the encoder is inaccurate"; raising the tolerance until the error disappears.

## Q-SRV-18
- level: intermediate
- topic: zeros storage
- type: design-choice

**Question:** Where do the wrist zeros and limits live, and why there?

**Expected answer:**
- ESP32 NVS via `Preferences`, namespace `servos6dof`, keys `zeroJx` (raw uint16), `minJx`/`maxJx` (float degrees relative to the zero) (`memoire.cpp:11-25`). Survive power-off and normal flashing.
- Keeps calibration in the firmware's control, readable/settable by command, backed up in the guide; avoids servo EEPROM writes per re-zero.
- Hybrid: the servo offset (reg 31) is used once by `centre` to move the seam; so zero 2048 depends on that offset.

**Follow-ups:**
- What breaks if a servo is replaced? (offset and Kp missing; zero 2048 would be wrong)
- Could you also use the servo's angle limits 9–12? (yes, as defence in depth; the October design planned it)

**Traps:** saying the zero is in the servo; saying NVS is erased by every upload.

## Q-SRV-19
- level: intermediate
- topic: EEPROM wear
- type: concept

**Question:** What is the EEPROM wear risk with these servos, and how does the firmware avoid it?

**Expected answer:**
- EEPROM/flash cells endure a finite number of writes (order 10⁴–10⁶; the ST3215 figure is not documented). Writing one at 50 Hz would wear it out quickly.
- All hot-path registers (goal, speed, acc, torque) are in RAM. EEPROM writes happen only on explicit `kp` and `centre`, with unlock/relock (reg 55) and a re-read.
- ESP32 side uses NVS, which wear-levels.

**Follow-ups:**
- What is the lock register for? (prevents accidental EEPROM writes)
- Does the relock result get checked? (no, `sts.cpp:178`; the caller re-reads Kp)

**Traps:** claiming the zero is rewritten in the servo on each `zero` command.

## Q-SRV-20
- level: intermediate
- topic: limits
- type: concept

**Question:** How many layers of angle limits protect the wrist, and what are their values?

**Expected answer:**
- Raw range guard 20…4075 (`config.h:60-61`).
- Ceilings (*plafonds*) in `config.h`: J4 180°, **J5 93°** (CAD first contact −99/+98 minus 5°), J6 180°.
- Learned limits in NVS, taught 5° back from the shown position; enforced by `bouge`/`flux`; during motion, > 2° beyond a limit stops all axes. In force: J4 ±180, J5 −90.36/+91.86, J6 ±180 (real reach ±178°).

**Follow-ups:**
- Why does the jog only know the ceilings? (it is used to teach the limits)
- Are the J5 limits trustworthy today? (learned on 18 Nov with zero 1216; zero re-taken since, limits not re-checked)

**Traps:** saying J5's ceiling is still 170; forgetting the 2° tolerance in motion.

## Q-SRV-21
- level: intermediate
- topic: signs
- type: behavioral

**Question:** Tell me about the J4 direction confusion on 24 November.

**Expected answer:**
- Two sign layers: firmware sign in `config.h` (physical direction) and model sign `SIGNES` in `tools/cinematique.py` (3D view, IK).
- J4's sign went back and forth three times (firmware −1 in `cd026ea`, back to +1 in `283461b`, model to −1); changing one or the other "fixed" different symptoms.
- Final: firmware +1, model −1, confirmed by Jibs on 25 Nov with `j4_plus45` / `j4_moins45`. Lesson: one documented convention, one motion test, then freeze. A comment in `cinematique.py` is still stale.

**Follow-ups:**
- How do you define "positive" for a roll joint unambiguously? (right-hand rule about an axis pointing towards the tool, with a picture)
- What about J6? (−1 on trial)

**Traps:** blaming someone else; pretending it was all clear from the start.

## Q-SRV-22
- level: intermediate
- topic: stream mode protocol
- type: concept

**Question:** Describe stream mode (*mode flux*) as seen by the servo board.

**Expected answer:**
- `flux` → checks (diag OK, no jog, zero/limits defined, servos held, inside limits) → `REP;ok;…`.
- PC sends `c <t_ms> <j4> <j5> <j6>` every 20 ms with its own timestamps; board buffers 24 setpoints, replays with **100 ms delay**, interpolates linearly; sends `T;…` every 2 cycles and `D;…` diagnostics each cycle.
- Per setpoint checks: limits, raw range, first setpoint within 2° of position, speed < 1.25·vmax + 0.5 (≈ 44°/s).
- Stops: error > 5°, outside limits + 2°, 400 ms silence, 5 failures, any other line. Exit = freeze, servos held.

**Follow-ups:**
- Why timestamp with the planned cycle time on the PC? (a late PC cycle would make two setpoints look too fast)
- Why 100 ms? (80 ms: 6–7 late out of 6100; 100 ms: 0)

**Traps:** saying the servo board computes the trajectory.

## Q-SRV-23
- level: intermediate
- topic: half-duplex debugging
- type: debugging

**Question:** At bring-up of the merged version, no servo answers the main ESP32 through the Bus Servo Adapter (A). What do you check, in order?

**Expected answer:**
- 12 V present on the adapter VIN and the servos (diag error text: "12 V, câble du bus, ID").
- Jumper on **A** (UART), not B (USB).
- **TX→TX, RX→RX** per Waveshare naming; if nothing answers, swap them first (`WIRING.md:388-389`).
- Firmware pins: `config.h` still says GPIO18/19; the carrier board uses **GPIO17 TX / 16 RX** (`A_FAIRE.md:39`); baud 1 Mbit/s; common GND.
- Scan IDs 0–20 with a read-only PING program (like bringup 06); check for echo.

**Follow-ups:**
- What if you see your own frames echoed? (the driver ignores identical frames; check direction circuit)
- Why are GPIO16/17 OK here? (WROOM DevKit; on WROVER they are PSRAM)

**Traps:** jumping to "the servos are dead"; crossing TX/RX by reflex.

## Q-SRV-24
- level: intermediate
- topic: timeouts
- type: debugging

**Question:** In stream mode one servo stops answering. What happens, cycle by cycle?

**Expected answer:**
- `stsLireMouvement` fails: `lire()` tries twice with 8 ms timeouts → ~16 ms lost; the axis is skipped (no write; the servo continues towards its last nearby goal).
- `echecs` increments per failure; reset only by a complete cycle; at 5 → stop "servo muet", freeze the others, `REP;refus;…;ARRET`.
- Cycles may overrun 20 ms; the scheduler resyncs if more than 4 periods late (`flux.cpp:150`).

**Follow-ups:**
- Why would that be a problem on the merged board? (shared cycle with 11 ms of CAN/I2C; shorten the timeout, no retry in-cycle)
- What does the silent servo itself do? (holds its last goal if still powered)

**Traps:** "the firmware releases the servo" (never; holding rule).

## Q-SRV-25
- level: intermediate
- topic: E-stop behaviour
- type: debugging

**Question:** Someone presses the E-stop and releases it. What state is the wrist in afterwards?

**Expected answer:**
- The E-stop cuts the servos' 12 V (switched rail); in the target wiring the ESP32 stays powered. Today the Waveshare board's own supply arrangement is not documented in detail.
- When 12 V returns, ST3215s come back **free** (torque off). The firmware only holds at boot or on `tiens`; it does not detect the power return. `diag` shows "LIBRE" as a warning; `bouge`/`flux` refuse "servo libre", but the wrist hangs limp.
- Never tested on purpose (`GUIDE_UTILISATION.md:343`). Improvement: detect torque off on a responding servo and re-apply the holding rule.

**Follow-ups:**
- Is a limp wrist dangerous? (low mass, but a tool could drop or swing; J2/J3 drop is the bigger risk)
- What about a stream in progress? (tracking error > 5° or silence → stop)

**Traps:** claiming the servos keep torque without power, or that the firmware re-holds automatically.

## Q-SRV-26
- level: intermediate
- topic: error byte
- type: concept

**Question:** What protection does the ST3215 have, and does your firmware see it?

**Expected answer:**
- Overload (> ~80 % stall for 2 s), over-current, over/under-voltage, over-temperature (70 °C) → torque cut or limited; reported in the status byte of every reply.
- Firmware: checked in `diag` (error byte ≠ 0 = error; voltage outside 10–12.8 V; ≥ 65 °C error, ≥ 55 °C warning).
- Not checked in stream mode (`stsLireMouvement` discards it): a trip shows up as tracking error > 5°.

**Follow-ups:**
- How would you add it cheaply? (return the error byte from the same 6-byte read and stop on it)
- Exact bit map? (not documented in the repo)

**Traps:** inventing bit definitions as facts.

## Q-SRV-27
- level: intermediate
- topic: two-board architecture
- type: design-choice

**Question:** Why does the arm have two microcontroller boards today, and what does it cost you?

**Expected answer:**
- The Bus Servo Adapter (A) for the main ESP32 had not arrived; the Waveshare "Servo Driver with ESP32" was available, so the wrist got its own board (factory firmware backed up first).
- Costs: two USB ports (by-id names, `qui` check), two clocks, synchronisation through the PC (dry run + common duration; arrival skew 0.05–0.25 s; in stream, shared PC timestamps), stops relayed by the PC, duplicated `flux.cpp`/`config.h` + simulator.
- Benefit: bring-up was not blocked; the servo code was written to move across unchanged.

**Follow-ups:**
- Which failure mode worried you most? (one board stopping while the other continues until the PC relays `stop`)
- Is the PC a single point of failure? (each board stops after 400 ms of silence and holds)

**Traps:** presenting two boards as the intended final design.

## Q-SRV-28
- level: intermediate
- topic: arrival accuracy
- type: numbers

**Question:** How accurately do the wrist joints reach a target in point-to-point moves?

**Expected answer:**
- 18 Nov first test, on servo 6 (today's J5; it was called "J6" before the ID swap was found): asked +5 / −5 / +1 / −1°, measured 4.92 / −4.92 / 0.79 / −0.97°; about 0.2° (dead zone) before the arrival correction (`FIRMWARE_PLAN.md:478`).
- After correction on J4: steps ±1 to ±45° measured to 0.1°.
- Six-axis series: largest final error 0.17–0.26° (servo encoder reading).
- Caveat: measured by the servo's own encoder, not by an external reference; printed coupling backlash after the output is invisible.

**Follow-ups:**
- How would you measure true joint accuracy? (external: dial gauge, camera, IMU on the tool)
- How do you get tool accuracy from that? (kinematic model, not verified on the arm yet)

**Traps:** quoting these as tool-tip accuracy.
## Q-SRV-29
- level: deep
- topic: clock alignment
- type: whiteboard

**Question:** How does the board align its clock with the PC's timestamps? Why a minimum?

**Expected answer:**
- For each setpoint: ecart = local arrival time − PC stamp. decalage = min(decalage + 0.002, ecart) (`flux.cpp:136-137`).
- Transport delay is always ≥ its minimum, so the minimum of (offset + delay) is the best estimate of offset + minimum latency; jittered late arrivals do not pull it.
- +0.002 ms per setpoint = 0.1 ms/s upward creep to follow clock drift (and recover if a too-small value was seen).
- Playback time t = now − decalage − 100 ms.

**Follow-ups:**
- What is the inter-board skew? (difference of the two boards' estimates; a few ms, not measured)
- What if the ESP32 crystal drifts faster than 0.1 ms/s? (the estimate lags; buffer margin absorbs it)

**Traps:** averaging the offsets (jitter biases the mean); claiming NTP-like round-trip measurement.

## Q-SRV-30
- level: deep
- topic: tracking law
- type: whiteboard

**Question:** Write the tracking law the servo board runs each 20 ms cycle in stream mode and explain each term.

**Expected answer:**
- v = (r(t+20ms) − r(t))/dt + 6·(r + c − θ) [deg/s]: feedforward + P on velocity.
- Goal sent = r(t+60 ms) + c ("carrot" ahead, so the servo cruises instead of braking on each point); speed = |v|·11.378 steps/s, slew-limited ±40 steps/s per cycle, clamp 0…400, floor 20; acceleration 0 (max).
- c: slow integral at rest only (2/s, band 0.15°, clamp ±3°) to beat friction.
- At rest within 1 step: send nothing (no chatter). Target behind the joint: speed to the minimum.

**Follow-ups:**
- Why acceleration 0 here but 20 in `bouge`? (smoothness comes from the setpoints; a ramp would brake before every intermediate goal)
- Is anything odd about c? (not reset when motion resumes; bounded by 3°)

**Traps:** describing it as "send the setpoint as the goal position".

## Q-SRV-31
- level: deep
- topic: stick-slip theory
- type: whiteboard

**Question:** Model why a P-controlled position servo moves in jerks at low speed, and predict the effect of doubling Kp.

**Expected answer:**
- Torque Kp·e vs static friction τs; setpoint moving at ω: stuck until Kp·e = τs → e_break = τs/Kp, t_stick = τs/(Kp·ω); then kinetic friction < static → overshoot → stick again: limit cycle, worst at low ω.
- Doubling Kp halves jump size and stick time.
- Order of magnitude here: friction stop ≈ 8 steps ≈ 0.7° (J4) → at 3°/s ≈ 0.23 s, matching the observed 0.2–0.4° jerks every 0.1–0.4 s.
- Upper bound: too much Kp → hunting at rest (quantisation, backlash, delay).

**Follow-ups:**
- Why not just add Ki? (integral windup through stick phases; also hunting)
- Where would D help? (damping the overshoot after break-away)

**Traps:** calling it "backlash"; claiming J5/J6 friction was measured.

## Q-SRV-32
- level: deep
- topic: Kp tuning
- type: behavioral

**Question:** Walk me through how you fixed the stop-and-go of the wrist servos.

**Expected answer:**
- Symptom: Jibs saw hesitation; telemetry showed J5/J6 advancing by 0.2–0.4° jerks at 1–5°/s.
- First: an outer-loop anti stick-slip (target pushed 0.44°, then 0.88°): RMS error /3, but with the corrected metric, stops went **8 → 36 → 49–69** on J5. Neutralised.
- Metric fix: "real stop" = frozen ≥ 80 ms while setpoint > 3°/s (the old one counted the 0.088° quantisation).
- Kp sweep via new `kp` command: 16 worse; 32→48→64→96 stops J5 14/5/6/4, J6 26/10/3/0; 96 buzzed J5 at rest → **J5 64, J6 96**, J4 32. Result 0–6 / 0–3 stops, no 80 ms stop in 5826 cycles.
- Rules: one change per flash, two passes per setting, < 15 % = noise.

**Follow-ups:**
- Why is the Kp not in the repo, and why is that a risk? (stored in the servo; a replacement servo comes back at 32)
- What would you do differently? (fix the metric first; look at the actuator's own loop before adding an outer patch)

**Traps:** presenting the anti stick-slip as a success; hiding the wrong metric.

## Q-SRV-33
- level: deep
- topic: metric design
- type: debugging

**Question:** Your stop counter says J2 and J3 stop dozens of times per pass at half speed. Do you believe it?

**Expected answer:**
- Check the sensor resolution vs speed: at low speed a reading stays the same for several samples just because the joint has not crossed one LSB. 0.088° at 25 Hz on servos: at 1°/s one step takes 88 ms.
- Only count a stop when frozen ≥ 80 ms **and** setpoint speed > 3°/s (≥ 2–3 steps missed).
- This exact error invalidated an evening of conclusions on J2/J3 on 24 Nov; they turned out to be at the noise floor.

**Follow-ups:**
- How would you choose the threshold for the AS5600-equipped joints? (same reasoning with their LSB at the joint and the sample rate)
- How do you validate a metric? (compare with what the operator sees; recompute old runs)

**Traps:** trusting the number because it is computed by a script.

## Q-SRV-34
- level: deep
- topic: merged design
- type: design-choice

**Question:** Design the merged firmware with the servos on the main ESP32.

**Expected answer:**
- Hardware: adapter (A), jumper A, GPIO17→TX / GPIO16→RX (not crossed), 12 V switched + 1000 µF, GND to star, terminal X3 on the carrier board.
- Firmware: reuse `sts.cpp` with new pins; one 6-axis table (type CAN stepper / STS servo); one `c t j1..j6`, one clock offset, one buffer, one stop decision for 6 axes.
- Budget: CAN + I2C ~11 ms + servos ~1–2 ms in a 20 ms cycle; bound the servo timeout (~2 ms, no in-cycle retry) or make the UART non-blocking / a separate FreeRTOS task; optionally SYNC WRITE.
- Add: re-hold servos after a 12 V return; per-servo settings (Kp, offset) checked against config at `diag`.

**Follow-ups:**
- Which core for what? (control on one core, serial parsing and telemetry on the other)
- How do you migrate safely? (bring-up read-only first, then one axis jog, then `bouge`, then stream; keep the old board as fallback)

**Traps:** keeping the 8 ms × 2 blocking reads in a shared loop without comment.

## Q-SRV-35
- level: deep
- topic: persistence contradiction
- type: behavioral

**Question:** Your sources disagreed on whether the servo's recentring survives a power cut. How did you resolve it?

**Expected answer:**
- Research note (translated datasheet): "not saved at power-off"; `sts.h` comment: offset written in reg 31; guide: "unknown".
- Treated as unknown and risky: first use on one servo (J5) with torque released and the wrist held by hand, readback of position and offset; then J6 and J4.
- Then tested: cut the 12 V, servos still read 0° wrist straight → survives (`A_FAIRE.md:79`). Some docs still say "unknown" (to clean up).

**Follow-ups:**
- What would you do if it had not survived? (re-centre at each boot, or store the zero with wrap-safe logic in the ESP32 and choose servo mounting so the seam is out of range)
- Why was the command blocked on 18 Nov? (permanent write to a device; permission system)

**Traps:** claiming the datasheet was right or that it was known from the start.

## Q-SRV-36
- level: deep
- topic: acceleration unit
- type: debugging

**Question:** The board's predicted duration for a servo move doesn't match the stopwatch. What could be wrong?

**Expected answer:**
- The acceleration unit (≈ 100 steps/s² per unit) is from a third-party table, **not measured**; the internal profile shape and whether speed is a hard cap are unconfirmed.
- The arrival correction passes and the "stopped for 400 ms" criterion add time not in the model.
- Measure: command steps of known size at several acc codes, log position vs time (the `D;` line gives speed read from the servo), fit a and v.

**Follow-ups:**
- Why does it barely matter today? (the main board's slower axes set the common duration)
- How does it matter in stream mode? (it doesn't: acceleration 0 there)

**Traps:** stating 8.7°/s² per unit as a verified spec.

