# Questions — Main ESP32 firmware (J1–J3)

## Q-FW-01
- level: basic
- topic: system role
- type: concept

**Question:** What does the main ESP32 actually do? Does it run the motor control loop?

**Expected answer:**
- No. Each stepper has a Makerbase MKS SERVO42D/57D board that runs field-oriented control on its own MT6816 encoder (16384 counts per turn): torque loop at 20 kHz, speed and position loops at 10 kHz.
- The ESP32 is a supervisor:
  - sends position and speed orders over CAN (`F4H` relative, `F5H` absolute);
  - reads the motor position (`31H`) and the joint-side AS5600 encoders through a TCA9548A;
  - enforces limits, the self-test and the holding rule;
  - runs three motion modes: jog, `bouge`, stream mode (`flux`).
- J4–J6 are on a second board (the Waveshare servo board), coordinated by the PC over USB.

**Follow-ups:**
- Why not close the position loop on the ESP32 with the joint encoder?
- What would change if the ESP32 drove STEP/DIR instead of CAN?

**Traps:** Saying the ESP32 "generates step pulses" or "runs a PID on the motors". It only runs a slow outer correction, in stream mode and at the end of a `bouge`.

## Q-FW-02
- level: basic
- topic: CAN physical layer
- type: concept

**Question:** Explain how CAN works electrically and why you need 120 Ω resistors.

**Expected answer:**
- Differential pair CANH/CANL:
  - recessive = both lines ≈ 2.5 V, difference ≈ 0;
  - dominant = CANH ≈ 3.5 V, CANL ≈ 1.5 V, difference ≈ 2 V.
- Wired-AND: one dominant node wins the bus.
- Receivers look only at the difference, so common-mode noise cancels.
- 120 Ω ≈ the characteristic impedance of the twisted pair. One resistor at each end of a **line** (not a star) absorbs reflections and pulls the bus back to recessive.
- Off power you expect ≈ 60 Ω between H and L. The project measured 54.3 Ω.
- Here: SN65HVD230 module → J1 → J2 → J3, 24 AWG twisted pair, terminator on J3 clamped in the terminal.

**Follow-ups:**
- Why is 54.3 Ω and not 60 Ω worth investigating?
- What happens with a stub or with only one terminator?

**Traps:** Saying the resistors are "pull-ups" or that a star topology is fine. Forgetting that you need two terminators, not one per node.

## Q-FW-03
- level: basic
- topic: CAN frame
- type: concept

**Question:** Walk me through a CAN data frame. What are arbitration and the ACK slot?

**Expected answer:**
- Fields: SOF, 11-bit ID, RTR, IDE, r0, DLC (0–8), data, CRC-15, CRC delimiter, ACK slot, ACK delimiter, EOF (7), IFS (3). That is 47 + 8×DLC bits before stuffing (111 bits for 8 bytes; up to about 135 with stuffing).
- **Arbitration**: nodes send the ID bit by bit and read back. Sending recessive but reading dominant means you lost, so you stop. The lowest ID wins, without destroying the winning frame.
- **ACK**: the transmitter sends recessive; any correct receiver forces dominant. No ACK counts as an error and the frame is retransmitted.
- **Bit stuffing**: one opposite bit after 5 identical bits, for resynchronisation.

**Follow-ups:**
- What happens to the ESP32's error counters when all drivers are unpowered?
- In the MKS protocol, which node has priority, given that the ID is just the board ID?

**Traps:** Saying the ID is a destination address in the CAN sense, or that CAN has no CRC.

## Q-FW-04
- level: basic
- topic: MKS frame and checksum
- type: whiteboard

**Question:** Write the CAN frame that sends J2 (ID 2) to absolute position +16384 counts at 60 rpm with acc 236, including the checksum.

**Expected answer:**
- ID = 0x002, DLC 8.
- Data: `F5 00 3C EC 00 40 00 CS`. Speed is 12 bits big-endian (`00 3C` = 60), acc 0xEC = 236, position is signed int24 big-endian (`00 40 00` = 16384).
- CS = (0x02 + 0xF5 + 0x3C + 0xEC + 0x40) & 0xFF = 0x25F & 0xFF = **0x5F**. The ID is included in the sum.
- Code: `mks_can.cpp:58-83` (`echanger`), `:226-238` (`mksAllerAbsolu`).

**Follow-ups:**
- How is a negative position encoded?
- Why would speed 0 with position 0 be dangerous? (It is the stop frame; the code refuses `trMin == 0`, `mks_can.cpp:227-228`.)

**Traps:** Forgetting the ID in the checksum. Using little-endian. Putting the direction in bit 7 of the speed byte (the code always sends 0 there and uses the sign of the int24).

## Q-FW-05
- level: basic
- topic: why a multiplexer
- type: design-choice

**Question:** Why is there a TCA9548A between the ESP32 and the AS5600s?

**Expected answer:**
- The AS5600 has a **fixed** I2C address, 0x36. Three on one bus would collide.
- The TCA9548A at 0x70 connects one downstream channel at a time: write one byte with bit *n* set.
- Channels actually used: 5, 6, 7 for J1, J2, J3, found during bring-up 03 (the plan said 0, 1, 2).
- Alternatives: AS5600L (programmable address), analog OUT into the ESP32 ADC (noisy), PWM out, SPI encoders, a second I2C controller (only 2 for 3 sensors).

**Follow-ups:**
- What does each encoder read cost on the bus at 100 kHz?
- Why 100 kHz and not 400 kHz?

**Traps:** Saying the multiplexer adds "more bandwidth". It is only for addressing.

## Q-FW-06
- level: basic
- topic: holding rule
- type: behavioral

**Question:** Tell me about a design mistake you made on this project and what you learned.

**Expected answer:**
- The first firmware applied "motors disabled at start-up" and released all motors at boot.
- Opening the USB serial port resets an ESP32 DevKit (DTR/RTS). So launching `tools/jog.py` rebooted the board, which released J2, and **J2 fell** (18 Nov, `FIRMWARE_PLAN.md:337`).
- Lesson: for a loaded axis without a brake, "released" is not the safe state. "Stopped and holding" is.
- Result, the holding rule:
  - a powered motor is always held;
  - the firmware never releases on its own;
  - any fault means stop and hold;
  - release needs `libre <axe>`, one named axis.
- Code: `setup()` only reads `3AH`, aborts use `F7H` (the motor stays enabled).

**Follow-ups:**
- Which situation can no software fix? (Power loss or e-stop: J2 and J3 fall because the drivetrain is backdrivable.)
- How do you prevent a reset from happening at all?

**Traps:** Blaming the hardware, or presenting it as someone else's error. The interviewer wants ownership and the generalised lesson.

## Q-FW-07
- level: basic
- topic: self-test
- type: concept

**Question:** What does the self-test check, and why does nothing move before it passes?

**Expected answer:**
- **Multiplexer** answers at 0x70.
- **Each encoder**:
  - answers;
  - magnet detected;
  - 20 reads with spread ≤ 6 counts (≈ 0.5°);
  - zero defined;
  - warning if the magnet is too far or too close.
- **Each board**:
  - answers to `40H`;
  - board **type** matches (42D vs 57D, which catches an ID set on the wrong board);
  - calibrated;
  - mode = 5 (SR_vFOC);
  - stall flag clear;
  - position and enable readable;
  - warning if the motor is released.
- **CAN**: controller running; warning if TEC or REC > 95.
- `diagOk = errors == 0`, checked by jog, `bouge` and `flux`.
- Why: every motion computation depends on these facts. A missing magnet gives a random angle, a wrong zero shifts every limit, a wrong ID moves the wrong motor. The self-test is read-only, so it is always safe to run.

**Follow-ups:**
- When is it rerun automatically? (At boot, on `diag`, and when all boards reappear after power returns.)
- What is not checked? (Absolute encoder accuracy, real coherence over the full range.)

**Traps:** Claiming it checks motor-encoder coherence across the range. The "coherence" line is informational only.

## Q-FW-08
- level: basic
- topic: values
- type: numbers

**Question:** Give me the gear ratios, the speed cap, and the resulting joint speeds.

**Expected answer:**
- J1 = 10 × 145/40 = **36.25**; J2 = 50 × 53/30 = **88.33**; J3 = 10 × 72/20 = **36** (`config.h:46-52`).
- Cap: **60 rpm** at the motor (`MVT_VITESSE_MAX_TR_MIN`, `JOG_VITESSE*`).
- Joint speed = 360 °/s ÷ ratio: J1 ≈ 9.9 °/s, J2 ≈ 4.1 °/s, J3 = 10 °/s.
- Resolution: 0.088° per AS5600 count; motor 0.0006° (J1, J3) and 0.00025° (J2) per count at the joint.

**Follow-ups:**
- Why 60 and not 150 rpm?
- Why design ratios instead of measured ones?

**Traps:** Quoting the measured ratios 37.2 / 87.2 / 37.8, which were abandoned. Saying J2's pulley has 42 teeth (an old assembly guide).

## Q-FW-09
- level: basic
- topic: serial protocol
- type: design-choice

**Question:** Why a text protocol at 115200 baud instead of a binary one?

**Expected answer:**
- Text can be typed by hand during bring-up, the logs are readable, the PC parser is trivial, and it fits the load: a `c` setpoint line ≈ 25 B every 20 ms ≈ 11 % of the link.
- Format: `PREFIX;fields`, and every command ends with one final line (`REP;ok|refus;...` or `...;fin`), so the PC knows when a command is done.
- Same commands on both boards: `bras.py` treats them identically (`qui`, `duree`, `bouge ... t=`), and the planned merge onto one ESP32 changes nothing on the PC side.
- Cost:
  - no CRC on the serial link;
  - parsing work on the ESP32;
  - uplink ≈ 60 % used with the per-cycle `D;` diagnostic;
  - the research note recommended binary COBS + CRC at 921600 baud.

**Follow-ups:**
- When would you switch to binary?
- How do you handle a garbled line? (sscanf fails; in stream mode any non-`c` line stops the mode.)

**Traps:** Claiming text is "too slow" in general, without numbers.

## Q-FW-10
- level: intermediate
- topic: program structure
- type: design-choice

**Question:** How is the firmware structured in time? Tasks, interrupts, loop?

**Expected answer:**
- Arduino-ESP32 2.0.17. One `loop()` on core 1 (priority-1 `loopTask`); no application FreeRTOS tasks.
- `loop()`:
  - builds a line (max 80 characters), calls `traiter()`, retakes the coherence reference;
  - every 500 ms runs `surveiller()` (board presence, coherence at rest, CAN upkeep);
  - `delay(5)`.
- Moves, jog steps and stream mode are blocking loops that poll `Serial.available()` to abort.
- Timing uses absolute `millis()` deadlines; stream mode skips ahead if more than 4 periods late.
- Background: the TWAI interrupt fills a 32-frame queue; the UART interrupt fills a 256 B RX buffer.
- The research note recommended ESP-IDF with pinned tasks. A super-loop was chosen for simplicity: no races, deterministic order, and 11 ms measured within a 20 ms period.

**Follow-ups:**
- What can't happen during a `bouge`? (At-rest coherence monitoring, presence monitoring.)
- How would you split it into tasks if you needed 200 Hz?

**Traps:** Claiming it uses both cores or RTOS tasks. Claiming it has a watchdog on the control loop.

## Q-FW-11
- level: intermediate
- topic: bit timing
- type: whiteboard

**Question:** Derive the TWAI bit timing for 500 kbit/s. What is the sample point and why does it matter?

**Expected answer:**
- `TWAI_TIMING_CONFIG_500KBITS()` = BRP 8, TSEG1 15, TSEG2 4, SJW 3.
- 80 MHz APB / 8 = 10 MHz, so TQ = 100 ns.
- Bit = 1 + 15 + 4 = 20 TQ = 2 µs, i.e. 500 kbit/s.
- Sample point = 16/20 = **80 %**. It sits late enough for propagation and ringing to settle, early enough to leave SJW room for resynchronisation. 75–87.5 % is the usual target.
- 500 kbit/s = the MKS `CanRate` default; the bus is a few metres long.

**Follow-ups:**
- What limits the bus length at a given bit rate?
- What if the MKS boards were set to 1 Mbit/s and the ESP32 to 500 kbit/s?

**Traps:** Saying CAN has no clock synchronisation, or confusing the bit rate with the frame rate.

## Q-FW-12
- level: intermediate
- topic: bus load
- type: numbers

**Question:** Estimate the CAN bus load in stream mode.

**Expected answer:**
- Per axis per 20 ms cycle:
  - `31H` request (DLC 2, 63–75 bits);
  - `31H` reply (DLC 8, 111–135 bits);
  - `F5H` order (DLC 8, 111–135 bits);
  - ack (DLC 3, 71–85 bits);
  - total ≈ 356–430 bits.
- ×3 axes ≈ 1070–1290 bits per 20 ms ≈ 53–65 kbit/s ≈ **11–13 %** of 500 kbit/s.
- Conclusion: bandwidth is not the bottleneck. Sequential request-reply latency and the I2C reads are. The measured cycle is 11 ms.

**Follow-ups:**
- How would you cut latency? (Pipeline requests to the three IDs, use MKS periodic auto-report `01H`, skip AGC/STATUS reads each cycle, I2C at 400 kHz.)
- Where does the rest of the 11 ms go?

**Traps:** Treating 500 kbit/s as 500 kB/s. Ignoring stuffing and overhead bits.

## Q-FW-13
- level: intermediate
- topic: ID collision
- type: debugging

**Question:** You connect three new drivers to the bus and it is flooded with traffic nobody asked for. What's going on?

**Expected answer:**
- All MKS boards ship with CAN ID 1.
- In this protocol the reply uses **the same ID as the request**. So each board's reply looks like a command to the others, they reply, and the loop never ends.
- Fix: set IDs 1, 2, 3 one board at a time in each board's menu before chaining them (`FIRMWARE_PLAN.md:219`).
- Check afterwards: `bringup/01_can_lecture` reads `40H` from each ID; the bus shows zero errors.

**Follow-ups:**
- How would a better protocol avoid this? (Separate request and response IDs, like CANopen SDO.)
- How does the firmware avoid mistaking a reply? (One outstanding request; filter on ID + code + checksum; flush stale frames.)

**Traps:** Blaming termination or the bit rate first without looking at the IDs.

## Q-FW-14
- level: intermediate
- topic: sign conventions
- type: debugging

**Question:** On J3, a positive order moves the arm correctly but the position reading goes negative. How did you find it and handle it?

**Expected answer:**
- Bring-up 02/04: a +16384 order turned J3's shaft the same physical way as J2's, but `31H` read −16396 to −16400 (`FIRMWARE_PLAN.md:229`).
- Bring-up 05: an absolute `F5H` +16384 went the same physical way; only the *reading* is inverted.
- Handling: a per-axis `signeLecture = -1` (`config.h:52`). Every motor position is used as `signeLecture × 31H`, in the "order scale".
- A separate `signeEncodeur` (−1 for J1 and J3) maps the AS5600 to the same positive direction.
- Root cause not found (possibly the board's `Dir` menu); it is stored as data rather than guessed.

**Follow-ups:**
- Why test absolute and relative separately?
- What would break if the sign were wrong in stream mode? (The P term would push away from the target and run away until the 5°/12° safeties trip.)

**Traps:** Claiming the motor was wired backwards. The order direction was right.

## Q-FW-15
- level: intermediate
- topic: AS5600 principle
- type: concept

**Question:** How does an AS5600 measure an angle, and what does the AGC tell you?

**Expected answer:**
- A diametrically magnetised magnet on the shaft end; Hall plates measure the field components, which vary as sin/cos of the angle; a CORDIC computes atan2. Output is 12 bits = 4096 counts per turn = 0.088°.
- AGC adjusts gain to keep the amplitude constant: **high AGC = weak field (too far), low AGC = strong field (too close)**. At 3.3 V the range is 0–128; target mid-range (project: 40–90).
- STATUS: MD (detected), ML (too weak), MH (too strong).
- Registers read: 0x0B STATUS, 0x0C–0x0D RAW ANGLE, 0x1A AGC (`encodeurs.cpp:30-48`).
- History: AGC 128 "too far" on 17 Nov (J1 gap 8 mm); after longer holders AGC 2–7 "too close"; J3 at 72 after a fix.

**Follow-ups:**
- Does a good AGC mean an accurate encoder? (No. Eccentricity and tilt give a once-per-turn error the AGC doesn't show.)
- Why RAW ANGLE rather than ANGLE with ZPOS burned into the chip?

**Traps:** Saying the AS5600 is optical or incremental. Claiming AGC measures alignment.

## Q-FW-16
- level: intermediate
- topic: angle computation
- type: whiteboard

**Question:** Write the joint-angle computation from a raw AS5600 reading. How do you handle wrap-around and multi-turn?

**Expected answer:**
- `d = raw − zero`; if `d > 2048` then `d −= 4096`; if `d < −2048` then `d += 4096`; angle = `signeEncodeur × d × 360/4096` (`zero.cpp:45-52`).
- Single-turn absolute: every joint travels less than 360°, so no unwrapping or turn counter. The angle is known at power-up without homing.
- ±180° is ambiguous, so jog refuses targets beyond ±178° (`ZONE_MORTE_DEG`).
- The zero is stored in NVS (survives power cycles and reflashes). It is taken as the average of 20 reads, refused if the spread is more than 6 counts.

**Follow-ups:**
- What if a joint needed ±200°?
- Why must the zero be retaken after a magnet is moved?

**Traps:** Using `raw − zero` without folding (a 4095 → 0 crossing gives a 360° jump). Claiming the AS5600 counts turns.

## Q-FW-17
- level: intermediate
- topic: dual encoders
- type: design-choice

**Question:** Why have both a motor encoder and a joint encoder? Which one do you trust for what?

**Expected answer:**
- The motor encoder (16384 counts per turn upstream of a 36–88:1 drivetrain) is very fine and smooth. It is what the driver servoes on. But it can't see backlash, belt slip, or a counter reset at power-up.
- The joint encoder (AS5600) is absolute at power-up and sees the true output, but it is coarse (0.088°) and has 0.7–0.9° residual error.
- Use:
  - trajectories are driven in motor space;
  - **final position, limits and safety follow the joint encoder** (arrival correction in `bouge`, slow integral in stream mode);
  - coherence between the two detects slip or a lost counter (3.5° at rest).

**Follow-ups:**
- How do you separate backlash from encoder error? (Two-direction sweep: mean = encoder error, difference = backlash.)
- What's the risk of correcting from an inaccurate joint encoder?

**Traps:** "The motor encoder is enough because it's closed loop." It cannot see anything after the gearbox.

## Q-FW-18
- level: intermediate
- topic: trapezoid profile
- type: whiteboard

**Question:** Derive the duration of a `bouge` and the speed that makes an axis take exactly T seconds. Apply it to J2 from 0 to 30°.

**Expected answer:**
- Ramp at acc 2: 20000/254 = 78.7 rpm/s = a = 1.312 turns/s²; v = 60 rpm = 1 turn/s.
- If d ≥ v²/a: T = d/v + v/a. Otherwise T = 2√(d/a).
- Inverse: v² − aTv + ad = 0, so v = (a/2)(T − √(T² − 4d/a)) (`mouvement.cpp:35-48`).
- J2, 30°: d = 30/360 × 88.33 = 7.36 turns; T = 7.36 + 0.76 = **8.12 s**. Measured 9.3 s, which adds settling pauses and one correction pass.
- All axes get the longest T, so they arrive together; the PC sends the same `t=` to both boards.

**Follow-ups:**
- Why is the speed rounded up to whole rpm? (The board only takes integer rpm; rounding up keeps T ≤ the target.)
- What would an S-curve profile change?

**Traps:** Forgetting the ramp (T = d/v), or mixing joint degrees and motor turns.

## Q-FW-19
- level: intermediate
- topic: completion detection
- type: debugging

**Question:** Your jog started reporting "the axis is blocked" on J2 although it moved fine. What happened?

**Expected answer:**
- The firmware waited for the board's second `F4H` reply (code 2 = complete). J2's board stopped sending it on 18 Nov (CanRSP on, cause unknown; Ma and Hold Ma had just been changed).
- Fix: don't rely on the optional message. Poll `31H` every 50 ms:
  - done = within 200 counts of the target **and** moved ≤ 20 counts since the last poll;
  - end stop = no progress for 1.5 s before the target.
- The joint-side check applies only for steps larger than 2 × 2.5° of backlash.
- The other false alarms: J1 backlash after a reversal; J4 friction (servo board).

**Follow-ups:**
- What's 200 counts in joint degrees? (≈ 0.12° on J1, 0.05° on J2.)
- What does the manual's `95H` position-reached threshold say about completion messages?

**Traps:** Re-flashing or replacing the board without first checking whether the firmware depended on an optional reply.

## Q-FW-20
- level: intermediate
- topic: limits
- type: design-choice

**Question:** How are joint limits defined and enforced? Can a script disable them?

**Expected answer:**
- Two levels:
  - **compiled ceilings** in `config.h`: J1 ±180, J2 ±95, J3 ±130 (CAD first contact minus 5°);
  - **learned limits** taught by jog, stored in NVS 5° inside the position shown. In force: J1 −97.48/+106.09, J2 −94.49/+94.58, J3 −121.56/+117.87.
- `bouge` and `flux` refuse targets outside the learned limits and stop if a joint goes more than 2° past them.
- Jog only respects the ceiling, because it is used to teach the limits.
- `limites <axe> <min> <max>` can only set values inside the ceiling with min < 0 < max.
- No command disables a check; scripts can only send targets.

**Follow-ups:**
- What happens to the limits if the zero is wrong? (They shift by the same amount physically: J2's zero was 25° off on 24 Nov.)
- How would you make limits robust to a wrong zero?

**Traps:** Saying the PC checks are the safety. They are extra layers; the firmware is the authority.

## Q-FW-21
- level: intermediate
- topic: current
- type: design-choice

**Question:** Why doesn't the firmware set the motor current? And what is `courant J1` then?

**Expected answer:**
- Project rule: current is a hardware-protection setting (motor rating, heating, board max), set in each board's menu by the person at the arm. A firmware bug or a script can't over-drive a motor, and the value survives reflashes.
- In SR_vFOC the current is self-adaptive up to the ceiling `Ma`; `Hold Ma` has no effect.
- Values: J1 1600 mA (factory), J2 raised to 5200 mA (board max), J3 3200 mA.
- `courant J1` (`main.cpp:293-311`) is a temporary experiment hook added on 24 Nov: `83H` with "don't save", bounded 800–3000 mA, J1 only, reverts at the next 24 V cycle. 3000 mA did not change the J1 oscillation.
- Acknowledge this as a deliberate, documented exception to the rule.

**Follow-ups:**
- What is the J1 NEMA17's rated current? (Not documented in the repo: read the label.)
- What does raising current trade off? (Heat, resonance, not stiffness of the belt.)

**Traps:** Claiming the firmware never touches current at all.

## Q-FW-22
- level: intermediate
- topic: microstepping
- type: concept

**Question:** What is microstepping, and does it matter when you command a closed-loop driver in encoder counts?

**Expected answer:**
- Open loop: sin/cos phase currents subdivide each 1.8° full step (16 microsteps = 3200 per turn). It smooths motion but loses steps if the load torque exceeds pull-out torque.
- With `F4H`/`F5H` the unit is encoder counts (16384 per turn), independent of microstep. But the **speed field is calibrated at 16 microsteps**, hence `vitesseEnvoyee()` scaling by subdivision/16 (never validated).
- **(M)** 64 microsteps made J3 lag 5°. Sending `84H` made J1–J3 drift 2–3°, so the arm must be supported. Back at 16.
- `subdivisionDe[]` is not read back at boot: after an ESP32 reset with a board at 64, the firmware would assume 16.

**Follow-ups:**
- Why did a microstep change make the arm drift?
- How would you read the current subdivision from the board?

**Traps:** Saying more microsteps means more precision in this setup; positions are set by the 14-bit encoder.

## Q-FW-23
- level: intermediate
- topic: stream protocol
- type: concept

**Question:** Describe stream mode end to end: what the PC sends, what the board does with it, and what comes back.

**Expected answer:**
- `flux` enters, after the same checks as `bouge` plus: joint still, inside limits, first setpoint within 2°.
- PC sends `c <t_ms> <j1> <j2> <j3>` every 20 ms, even at rest.
- Board side:
  - 24-entry ring buffer;
  - clock offset by min-filter;
  - plays 100 ms late with linear interpolation;
  - each 20 ms cycle reads `31H` and the encoders, computes speed and target, sends `F5H` with acc 236.
- Board sends `T;` at 25 Hz (angles, buffer margin, max cycle time) and `D;` every cycle (diagnostic).
- Exit: `stop`, or any anomaly. Moving axes get `F7H`; everything stays held; a final `REP` line gives the reason and counters.

**Follow-ups:**
- Why must the PC send setpoints even when the arm is still? (The 400 ms silence watchdog.)
- What happens to a duplicate timestamp? (Ignored.)

**Traps:** Saying the board executes each setpoint immediately. It deliberately plays them 100 ms late.

## Q-FW-24
- level: deep
- topic: clock synchronisation
- type: whiteboard

**Question:** How do you align the PC clock with the ESP32 clock without a sync protocol? Why the minimum?

**Expected answer:**
- For each setpoint: `ecart = local_ms − pc_ms` = true offset + one-way delay (≥ 0, variable).
- The smallest value seen is the best offset estimate: the fastest message had the least delay.
- Code: `decalage = min(decalage + 0.002, ecart)` (`flux.cpp:159`). The +0.002 ms per message (≈ 0.1 ms/s at 50 Hz ≈ 100 ppm) lets the estimate follow crystal drift upward. A sudden rise in delay is ignored; a faster message lowers it immediately.
- Playback time `t = now − decalage − 100 ms`; the 100 ms covers delay jitter, like a jitter buffer.
- Measured: PC period 20.0 ms, p99 20.6 ms; 80/100/120 ms delays gave the same line quality; 80 ms gave a few late setpoints.

**Follow-ups:**
- What if the drift went the other way (the ESP32 clock faster)? (The `min` handles it; offsets decrease freely.)
- How would you detect the buffer running dry? (`retards` counter, `T;` buffer margin.)

**Traps:** Averaging the offsets: the average includes the jitter and biases late.

## Q-FW-25
- level: deep
- topic: tracking law
- type: whiteboard

**Question:** Derive the stream-mode control law. Why aim 60 ms ahead instead of at the current setpoint?

**Expected answer:**
- `F5H` runs a trapezoid to a target and stops there. Sending each new point as the target gives accelerate–brake–wait: stop-and-go.
- So the target is r(t + 60 ms) + δ, always ahead, and the **speed** is controlled:
  - v = (r(t+20) − r(t))/0.02 + K_s (r(t) + δ − θ_mot), with K_s = 6 /s;
  - δ = entry offset + c, with c += K_c (r − θ_enc) Δt, K_c = 2 /s, 0.1° dead band, cap 12°.
- Conversion: rpm = |v| × R / 6.
- Slew limit ±3 rpm per cycle (150 rpm/s), cap 60 rpm.
- Board ramp acc 236 (1000 rpm/s): smoothness comes from the setpoints.
- If the target is behind the motor, v = 0.
- If the setpoint is still and the motor within 20 counts, no order is sent.
- Example: J1 at 5°/s with 0.05° motor lag gives 5.3°/s = 32 rpm.

**Follow-ups:**
- What does the integral on the encoder compensate? (Backlash and ratio error.) Why the dead band? (0.088° quantisation, to avoid hunting.)
- What is the closed-loop time constant of the middle loop? (1/K_s ≈ 167 ms.)

**Traps:** Calling it a "PID on the encoder". The fast part runs on the motor counter; the encoder only drives a slow integral.

## Q-FW-26
- level: deep
- topic: J1 oscillation
- type: debugging

**Question:** In stream mode J1 visibly hesitates when the arm is stretched out. Walk me through your investigation.

**Expected answer:**
- **(M)** 6.5–7 Hz, present at 3–6.5°/s, fading by 7.5°/s. The frequency does not depend on speed; the amplitude is proportional to it. Absent with the arm vertical. The same in every firmware version that day.
- Instrumentation: a per-cycle `D;` line at 50 Hz (motor counts, encoder, remaining distance, speed sent, correction, failures, read time). The motor oscillates too, at about half the joint amplitude (0.033–0.065° vs 0.062–0.125°).
- Ruled out: PC cadence (20.0 ms, p99 20.6), board cycle (11 ms), playback delay, rpm rounding, current 1600 → 3000 mA (no change). Belt, pulleys and friction checked by hand.
- Interpretation: arm inertia on drivetrain compliance, f = (1/2π)√(k/J). The ESP32 loop (≈ 1 Hz) is not the oscillator, but it reacts (speed sent oscillates 15–21 rpm).
- Next, one change per flash, two runs each, differences under 15 % ignored:
  - J1 gain to 0 or 3, correction gain to 0;
  - `FLUX_ACCELERATION` to 0;
  - 42D internal gains via `96H`;
  - last resort: avoid or filter the band.

**Follow-ups:**
- How would you confirm resonance rather than stick-slip?
- Why might the gearbox be where the 1.7° of backlash is?

**Traps:** "I'd just lower the gains" without data. Claiming it is fixed.

## Q-FW-27
- level: deep
- topic: J2 at 150 rpm
- type: debugging

**Question:** J2 drops during a 45° step at 150 rpm in a loaded pose, but small steps at 60 rpm are fine. What could cause it and what did you do?

**Expected answer:**
- **(M)** Seen 18 Nov after Claude added a faster jog speed for steps over 5°; small steps at 60 rpm passed. Response: everything capped at 60 rpm, which is why J2 is the slowest axis (≈ 4°/s). Cause not established.
- Hypotheses to check:
  - available torque falls with speed (back-EMF at 24 V limits current rise), while the gravity torque plus acceleration torque is highest in that pose;
  - the board saturates at its 5200 mA ceiling;
  - stall or deviation protection releasing the shaft (state not documented);
  - a board brown-out or reset (the unexplained ≈ 46° counter jumps, ≈ one 45° step of motor turns, also happened that day).
- How to test: arm lightly loaded, read the board current and position error (`39H`), log `EVT` board reappearances, step up in speed.

**Follow-ups:**
- Why can't closed loop "lose steps" in the open-loop sense, and what does it do instead?
- What does 46° of joint correspond to in motor turns on J2? (≈ 11.2 turns.)

**Traps:** Asserting one cause as fact. Proposing to raise the speed without a test plan.

## Q-FW-28
- level: deep
- topic: J2 slip
- type: debugging

**Question:** During the encoder sweep J2 dropped 9.6° between two steps, with the motor counter unchanged. Why didn't the firmware flag it, and what would you change?

**Expected answer:**
- Motor counter unchanged ⇒ slip between motor and joint (belt tooth, pulley on its shaft, gearbox).
- Not flagged because:
  - the at-rest coherence check runs only every 500 ms when no command is running, and its reference is **retaken after every command**;
  - `bouge`'s arrival correction would silently pull the joint back if the error is below 5° + 10 % of the travel.
- What changed: the sweep script now stops on such an event; Jibs inspected belt and pulleys (nothing found); it is treated as a one-off unless it recurs.
- Improvements:
  - flag any arrival correction larger than backlash + encoder error as an event;
  - run coherence during moves (compare motor vs encoder deltas over a window);
  - log the correction size.

**Follow-ups:**
- What threshold would you pick and why? (It must exceed J2's ≈ 3° gravity step.)
- How would you tell slip from encoder error?

**Traps:** "The closed-loop driver prevents slip." It only controls the motor shaft.

## Q-FW-29
- level: deep
- topic: absolute vs relative
- type: debugging

**Question:** After you released J1–J3, moved the arm by hand and re-held, `bouge` worked but stream mode drifted J2 by −12°. Explain.

**Expected answer:**
- **(M)** Six stream attempts drifted J2, each stopped by the board's safeties ("diverge 12°", "5° error"). The motor held perfectly between attempts; `bouge` over ±84° worked just before.
- Hypothesis (unproven): stream mode is the only mode using absolute `F5H`; jog and `bouge` use relative `F4H`. After a hand move with the motor disabled, the board's internal absolute reference may not match the `31H` counter the firmware reads, so `F5H` targets are offset by the hand move.
- Workaround: cycle the 24 V (arm supported) before stream mode.
- Possible fix: re-reference at `tiens`. Test safely on J1 (no gravity).

**Follow-ups:**
- Why did the safeties catch it, and which one would have caught it first?
- How would you design the experiment to prove the hypothesis?

**Traps:** Saying "F5 is broken". The point is two internal references in a black-box driver.

## Q-FW-30
- level: deep
- topic: reset behaviour
- type: debugging

**Question:** A flash under power moved J2 from −15.6° to +2.7°, even though the firmware never sends a motor order at boot. How can that happen?

**Expected answer:**
- The firmware sends nothing at boot, but the hardware does something during reset: GPIO4 (CAN TX) is pulled low. The SN65HVD230 has no dominant timeout, so the bus is held **dominant** continuously. The boards see continuous errors; how they react is unknown (they could disable or re-init).
- DTR/RTS toggling on port open also resets the board, which is why opening the port is itself an event.
- Mitigations:
  - rule: flash with 24 V and 12 V off, arm laid down or supported (exception only on Jibs's explicit request, per flash);
  - R9 = 10 kΩ pull-up on CAN TX on the carrier board;
  - test: hold EN and measure CANH − CANL.
- `microstep` (`84H`) also moved the arm by 2–3°.

**Follow-ups:**
- Which ESP32 pins are unsafe for a CAN TX line at boot?
- Why is flashing with power off safe, and what new risk does it create? (The arm falls, so it must be supported.)

**Traps:** "It's impossible, my code doesn't send anything." The physical layer acts before your code runs.

## Q-FW-31
- level: deep
- topic: no brake
- type: concept

**Question:** Why do J2 and J3 fall when power is cut, and what does the firmware do on an e-stop?

**Expected answer:**
- Planetary gearboxes (10:1, 50:1) plus belts are backdrivable: the gravity torque reflected through the drivetrain exceeds the unpowered motor's detent torque. No brake and no worm gear.
- On e-stop the firmware sees boards disappear:
  - event, `diagOk = false`;
  - CAN TX queue purged (`msgs_to_tx > 2`);
  - bus-off recovered.
- When power returns the boards lock wherever the arm fell, the `31H` counters restart, the coherence reference is invalidated, and the self-test reruns once all three are present.
- **(I)** Never tested deliberately.

**Follow-ups:**
- What hardware would you add? (Spring-applied brake on J2, or a worm gear; counterbalance spring.)
- What could the firmware do before a planned power-off? (A rest pose; not implemented.)

**Traps:** Claiming the firmware "catches" the arm.

## Q-FW-32
- level: deep
- topic: I2C robustness
- type: design-choice

**Question:** The encoder cables are up to 1.5 m. How did you make I2C reliable, and what's missing?

**Expected answer:**
- 100 kHz instead of 400 kHz.
- 2.2–2.7 kΩ pull-ups per channel on the mux side.
- SDA twisted with GND, SCL twisted with 3.3 V.
- Wire timeout 50 ms.
- Failure counters; 3 retries per read in moves; stream mode rejects reading jumps over 3°.
- **(M)** 0 failures in 324 + 134 + 2160 reads.
- Missing: I2C bus-clear (9 SCL pulses), mux reset (RESET not wired to a GPIO), AS5600 CONF tuning (filters/hysteresis left at defaults). A 50 ms timeout would blow a 20 ms stream cycle.
- Each read does mux write + STATUS + RAW + AGC: about 15 bytes, ≈ 1.5–2 ms at 100 kHz.

**Follow-ups:**
- How would you halve the I2C time per cycle?
- Why are long I2C lines a problem at all? (Bus capacitance slows rising edges; I2C is meant for on-board use.)

**Traps:** Proposing 1 MHz on 1.5 m cables.

## Q-FW-33
- level: deep
- topic: telemetry cost
- type: numbers

**Question:** You print a 115-byte diagnostic line every 20 ms at 115200 baud. Is that free?

**Expected answer:**
- 115200 baud 8N1 ≈ 11.5 kB/s, so 115 B ≈ 10 ms of wire time. Per 40 ms: 2 × 115 + ≈ 45 B ≈ 24 ms, about 60 % of the uplink.
- Arduino-ESP32 2.0.17 has **no TX ring buffer by default** (128-byte hardware FIFO only), so `println` blocks once the FIFO is full.
- `cycleMax` is computed *before* printing (`flux.cpp:264`), so the reported 11 ms understates the loop time.
- Fixes: `Serial.setTxBufferSize()`, a higher baud rate, binary telemetry, or `FLUX_DIAGNOSTIC = false` (on the to-do list).

**Follow-ups:**
- How would you measure the true loop time?
- How would you check whether the PC's setpoints ever wait because of this?

**Traps:** Assuming `Serial.print` is non-blocking.

## Q-FW-34
- level: deep
- topic: CAN error handling
- type: concept

**Question:** What do TEC and REC mean, and why is the warning threshold 95?

**Expected answer:**
- Transmit and receive error counters. Each error raises them; good frames lower them.
- States: error-active below 128; error-passive from 128 (passive error flags); bus-off when TEC exceeds 255 (the node disconnects until 128 × 11 recessive bits are seen).
- 96 is the "error warning" level. `DIAG_ERREURS_CAN_MAX = 95` warns just below it (`autodiag.cpp:137-138`).
- Firmware: `canEntretenir()` recovers from bus-off, restarts a stopped controller, and purges the TX queue when nobody ACKs (drivers unpowered).
- Typical cause here: boards unpowered recently (no ACK, TEC rises).

**Follow-ups:**
- Why purge old frames before power returns?
- What would continuous bit errors from a stuck-dominant bus do to every node?

**Traps:** Saying bus-off is permanent, or that the receive counter can cause bus-off.

## Q-FW-35
- level: deep
- topic: arrival correction tolerance
- type: design-choice

**Question:** Why does the arrival correction tolerate 5° plus 10 % of the travel? Isn't that huge?

**Expected answer:**
- History: on 18 Nov a 95° move of J3 left 7.12° between motor and encoder and the demo stopped. Cause: J3's ratio was set to the measured 37.8 instead of the design 36, plus encoder error.
- 10 % of travel was added so long moves wouldn't stop on a systematic ratio or encoder error. With the design ratios, corrections fell to 1.2–2.6°.
- Trade-off: a generous tolerance hides moderate slips (see the 9.6° J2 slip). The right value is backlash + measured encoder error + margin, e.g. J1 1.7 + 0.7 + margin.
- After the planned encoder correction table this can be tightened.

**Follow-ups:**
- What would you set it to now, per axis?
- How would you distinguish "ratio error" from "slip" automatically?

**Traps:** Defending it as optimal. It was a pragmatic fix, to be revisited.

## Q-FW-36
- level: deep
- topic: bring-up order
- type: behavioral

**Question:** How did you bring the electronics up for the first time? Why in that order?

**Expected answer:**
- 01 CAN **read-only**: bus alive, IDs, version 1.0.9, calibrated, mode, current; found the duplicate-ID saturation and that `40H` replies with 7 bytes.
- 02 one motor, one turn, 30 rpm: `F4H` works; boards lock at 24 V; J3's reading is inverted.
- 03 encoders read-only, 24 V off: mux 0x70, channels 5/6/7, all "too far", 0 failures in 324.
- 04 motor + encoder per axis: ID ↔ axis ↔ channel mapping, first ratios, encoder signs, physical directions.
- 05 absolute `F5H`: same scale as orders; only J3's reading inverted.
- Principle: read before write, one bus at a time, one motor at a time, relative before absolute, so each step proves one assumption with minimal risk. Then the self-test was the first module of the real firmware.
- Along the way: CAN first wired on "D0/D1" (rejected), then on RX0/TX0 (the USB pins); a first ESP32 whose USB dropped after 5 s.

**Follow-ups:**
- Which result surprised you most?
- What would you do differently?

**Traps:** "I wrote the full firmware and debugged it on the arm."

## Q-FW-37
- level: deep
- topic: ratios
- type: behavioral

**Question:** Tell me about a time a measurement misled you.

**Expected answer:**
- Gear ratios were first measured with the AS5600 over small moves: 37.2 / 87.2 / 37.8 (one count ≈ 1–3 % over 28°, magnets too far).
- With J3 = 37.8, the demo stopped on a 95° move: 7.12° disagreement. The encoder saw 102° for 95° commanded; the apparent ratio was 34.8–35.6 over large moves vs 37.8 near zero.
- The design ratio from tooth counts, 10 × 72/20 = 36 (assembly guide, Jibs's memory), cut the error to 2.4°.
- The 24 Nov sweep confirmed 36.06 (J3) and 36.22 (J1).
- Lesson: prefer exact-by-construction values; characterise a sensor before using it to measure something else; measure over a long baseline.
- Same story for J2's pulley: the assembly guide said 42 teeth (ratio 70), the arm has 53 (88.33).

**Follow-ups:**
- How would you design the ratio measurement now?
- Why didn't the encoder error average out?

**Traps:** Blaming only the sensor; the method (short baseline) was the issue.

## Q-FW-38
- level: deep
- topic: architecture evolution
- type: design-choice

**Question:** If you had to merge both boards onto one ESP32 and go to 200 Hz, what would you change in this firmware?

**Expected answer:**
- Move to ESP-IDF (or keep Arduino but create tasks):
  - a control task pinned to a core, triggered by `esp_timer` or `vTaskDelayUntil`;
  - separate CAN, I2C and servo-UART tasks feeding a shared snapshot;
  - a safety task above them; a task watchdog.
- Pipeline CAN: send `31H` to all three IDs back to back, or use the MKS periodic report (`01H`); drop ack waits.
- I2C: read only RAW ANGLE each cycle, check STATUS/AGC at a lower rate, 400 kHz if the cables allow, add bus recovery.
- Serial: binary framing (COBS + CRC) at 921600, as the research note suggested; TX buffer.
- Keep: the config table, the holding rule, limits on the board, the same command semantics.
- Pin the PlatformIO platform version.

**Follow-ups:**
- What is the budget at 200 Hz (5 ms) for three CAN round trips?
- How do you keep "any character aborts a move" with a binary protocol? (An explicit STOP frame plus a heartbeat timeout.)

**Traps:** Rewriting everything; the safety semantics should be preserved, not redesigned.

## Q-FW-39
- level: deep
- topic: what is not verified
- type: behavioral

**Question:** What would you not claim about this firmware yet?

**Expected answer:**
- No absolute accuracy: encoders have 0.7–0.9° residual error, J1/J2 magnets are too close, the correction table is not done, and the kinematics have never been checked externally.
- J1 oscillation not fixed. J2's 150 rpm drop, 9.6° slip and 46° counter jumps unexplained.
- E-stop behaviour, the response to a deliberate power cut, and the stall-protection state of the boards: untested or undocumented.
- The at-rest coherence check has never been tested on a real slip.
- Microstep speed scaling never validated; stream-after-manual-move only worked around.
- Way to say it: what's measured, how, and the next test for each.

**Follow-ups:**
- Which of these would you fix first, and why?
- How would you test the e-stop safely?

**Traps:** Overselling ("it's accurate to 0.1°" quotes arrival error against its own encoder, not true position).
