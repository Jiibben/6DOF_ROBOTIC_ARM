# Questions — Electronics: power, buses, wiring and the carrier board

## Q-ELEC-01
- level: basic
- topic: system overview
- type: concept

**Question:** Walk me through the electronics of the arm, from the wall socket to the actuators and sensors.

**Expected answer:**
- 230 V AC to two Mean Well supplies: RSP-320-24 (24 V, 13.4 A) for the three MKS stepper drivers, LRS-150-12 (12 V, 12.5 A) for the servo board and a 12→5 V LM2596 buck (`WIRING.md:17-39`).
- E-stop with two NC poles, one per actuator rail; buck tapped upstream so the ESP32 stays powered.
- Main ESP32 DevKit (30 pins): CAN at 500 kbit/s via SN65HVD230 to MKS SERVO42D (J1, ID1) and two SERVO57D (J2, J3); I²C at 100 kHz via TCA9548A (0x70) to three AS5600 (0x36) on channels 5, 6, 7.
- Servos J4–J6 (ST3215) today on a separate Waveshare "Servo Driver with ESP32" board; the PC coordinates both boards over USB. Target: one ESP32 + Bus Servo Adapter (A).
- Star ground joining both supply commons and the logic.

**Follow-ups:**
- Why two ESP32s today, and what does that cost you?
- Which signals cross between the 24 V and 12 V domains?

**Traps:** Saying the servos are on the main ESP32 today (they are not); saying fuses protect the rails (designed, not fitted).

## Q-ELEC-02
- level: basic
- topic: power rails
- type: design-choice

**Question:** Why two power supplies instead of one?

**Expected answer:**
- Different voltages: ST3215 accepts 6–12.6 V only; MKS drivers take 12–24 V and give more torque at speed at 24 V (more voltage to push current against back-EMF).
- One 24 V supply would need a 12 V converter sized for 8.1 A servo stall; two off-the-shelf supplies are cheaper and simpler.
- Separate rails also separate the noise of the two actuator families and let the E-stop break each independently.

**Follow-ups:**
- Why does a stepper give more torque at speed with a higher supply voltage?
- What must the two supplies share, and why?

**Traps:** Claiming the steppers "need" 24 V (they accept 12 V); forgetting the common ground requirement.

## Q-ELEC-03
- level: basic
- topic: E-stop
- type: concept

**Question:** What exactly does your emergency stop cut, and what happens to the arm when you press it?

**Expected answer:**
- DECA A20 mushroom, 2 NC contacts: pole 11-12 breaks +24 V to the three Makerbase drivers, pole 21-22 breaks +12 V to the servo board (`WIRING.md:198-200`).
- The buck feeding the ESP32 is tapped before the stop: controller stays alive, keeps zeros and state, sees the drivers vanish from CAN.
- No brake: J2 (shoulder) and J3 (elbow) fall under gravity because steppers only hold while energised and the gearboxes are back-drivable. Hence: support the arm before cutting power.
- It is a Category 0 stop; never tested deliberately (`GUIDE_UTILISATION.md:343`).

**Follow-ups:**
- Is this stop "safe"? What would you change?
- What does the firmware see on the CAN bus when the 24 V disappears?

**Traps:** Saying the motors hold position on E-stop; claiming it has been validated.

## Q-ELEC-04
- level: basic
- topic: CAN termination
- type: numbers

**Question:** Where are your CAN termination resistors, and what do you measure between CAN_H and CAN_L with the power off?

**Expected answer:**
- Two terminations, one at each end: the 120 Ω on the SN65HVD230 module, and R_T clamped in J3's terminal block; on-board terminations of the drivers disabled (57D DIP SW1-1 OFF, 42D no jumper) (`WIRING.md:122-128`).
- Expected 60 Ω (two 120 Ω in parallel); 120 Ω = one missing, 40 Ω = one too many.
- Measured 54.3 Ω (`WIRING.md:127-128`), slightly low; e.g. a 100 Ω R_T would give 54.5 Ω; still within what drivers tolerate.

**Follow-ups:**
- Why terminate at all on a 2 m bus at 500 kbit/s?
- What would 40 Ω do to the dominant level?

**Traps:** "One 120 Ω resistor is enough"; putting the terminations on every node.

## Q-ELEC-05
- level: basic
- topic: I²C multiplexer
- type: design-choice

**Question:** Why do you need a TCA9548A at all?

**Expected answer:**
- The AS5600 has a fixed address 0x36 and no address pin; three on one bus would collide (`config.h:21`).
- The TCA9548A (0x70, A0–A2 grounded) connects one of 8 downstream segments per control byte `1 << canal` (`encodeurs.cpp:33-34`).
- Bonus: each long encoder cable is its own segment, so capacitance does not add up across encoders.
- Alternatives: AS5600L (programmable address), two hardware I²C controllers (only two on ESP32), analog/PWM output (lose diagnostics, ESP32 ADC is poor).

**Follow-ups:**
- Why are the encoders on channels 5, 6, 7 and not 0, 1, 2?
- What happens if two channels are enabled at once?

**Traps:** Saying the mux "changes the address".

## Q-ELEC-06
- level: basic
- topic: ESP32 pins
- type: numbers

**Question:** Which GPIOs do you use for CAN and I²C, and which pins did you avoid?

**Expected answer:**
- TWAI TX = GPIO4, RX = GPIO5; I²C SDA = GPIO21, SCL = GPIO22 (`config.h:10-13`); servo UART2 target GPIO17 TX / GPIO16 RX.
- Avoid GPIO1/3 (USB serial), 0, 2, 12, 15 (strapping), 6–11 (internal flash), 34–39 (input only) (`FIRMWARE_PLAN.md:21-23`).
- GPIO5 is a strapping pin but is fine as CAN RX because the transceiver idles high.
- The validated wiring is the inverse of the original plan (GPIO5 TX / GPIO4 RX).

**Follow-ups:**
- What does GPIO12 do at boot, and what happens if a peripheral pulls it high?
- Can TWAI be on any pin?

**Traps:** Claiming CAN must be on specific fixed pins (GPIO matrix allows any output-capable pin).

## Q-ELEC-07
- level: basic
- topic: servo UART wiring
- type: concept

**Question:** You wired the servo adapter TX to TX and RX to RX. Isn't that a mistake?

**Expected answer:**
- Waveshare's docs for the Bus Servo Adapter (A) say "RX-RX, TX-TX": the pads are named after the MCU pin they connect to, so no crossover (`WIRING.md:149-152`).
- The first drawing revision had the usual crossover and was corrected after reading the docs (`WIRING.md:233-235`).
- Plan B at bring-up: if no servo answers, swap the two wires first.
- The carrier board's X3 is labelled accordingly (TX, RX, GND, NC).

**Follow-ups:**
- How does a single-wire half-duplex bus work with separate TX/RX on the MCU?

**Traps:** Insisting TX always goes to RX without checking the vendor convention.

## Q-ELEC-08
- level: basic
- topic: carrier board
- type: concept

**Question:** What is the carrier board, and what is on it?

**Expected answer:**
- Two-layer 85.09 × 64.77 mm board replacing the perfboard and jumpers: female headers for the ESP32 DevKit 30 pins and the TCA9548A module, R1–R8 2.2 kΩ I²C pull-ups, R9 10 kΩ CAN TX pull-up, D1 1N5819 in series with 5 V, terminals X1 (5 V), X2 (CAN module), X3 (servo adapter), X4–X6 (encoders), 4 M3 holes (`PCB_HANDOFF:111`).
- Off the board: CAN transceiver module, buck, all 12 V and 24 V; max voltage on the board is 5 V; no motor power passes through it.
- v0.5 ordered at PCBWay on 2026-11-25, not yet assembled.

**Follow-ups:**
- Why not put the CAN transceiver chip directly on the board?
- Why through-hole only?

**Traps:** Saying it is built and tested; saying it distributes motor power.

## Q-ELEC-09
- level: basic
- topic: flashing rule
- type: concept

**Question:** Why do you cut the 24 V and 12 V before flashing a board?

**Expected answer:**
- Flashing resets the ESP32; the USB chip's DTR/RTS lines drive EN/GPIO0 (auto-reset), so even opening a port can reboot it.
- During reset GPIO4 (CAN TX) is pulled down, probably holding the bus dominant; the first flash under power on 2026-11-24 moved J2 from −15.6° to +2.7° (`JOURNAL_2026-11-24_25.md:56`).
- Early firmware released motors at boot: J2 fell when `jog.py` opened the port.
- Avoids two 5 V sources (USB + buck) fighting on clones without a USB diode.
- Consequence: no brake, so the arm must be laid down or supported before every flash.

**Follow-ups:**
- How did you stop the PC tools from resetting the board? (`s.dtr = False; s.rts = False` before `open()`, `tools/jog.py:57-69`)
- How would you make flashing under power safe?

**Traps:** "Because the ESP32 could be damaged by flashing under power" (that is not the reason).

## Q-ELEC-10
- level: intermediate
- topic: CAN transceivers
- type: concept

**Question:** Your ESP32 side uses a 3.3 V SN65HVD230 and the drivers use 5 V TJA1051T. Is that compatible?

**Expected answer:**
- Yes: CAN levels are defined differentially. Recessive ≈ 2.5 V on both lines (V_diff ≈ 0, read as recessive below 0.5 V); dominant V_diff ≈ 1.5–3 V (read as dominant above 0.9 V).
- A 3.3 V transceiver still meets the ≥ 1.5 V dominant differential into 60 Ω.
- What must match is the logic side: SN65HVD230 at 3.3 V for the ESP32, no level shifter needed (`WIRING.md:217-219,276-277`).

**Follow-ups:**
- What is the common-mode range of the SN65HVD230 and why does it matter?
- What would you look at with a scope to confirm?

**Traps:** "You need a level shifter on the CAN bus."

## Q-ELEC-11
- level: intermediate
- topic: CAN ID collision
- type: debugging

**Question:** At bring-up the CAN bus was saturated with traffic as soon as all three drivers were connected. What was going on?

**Expected answer:**
- All MKS boards ship with ID 1; the Makerbase protocol replies with the same identifier as the request, so each board took the others' replies as commands and answered back endlessly (`FIRMWARE_PLAN.md:219`).
- Fix: set IDs 1, 2, 3 one board at a time via each board's menu before linking them.
- Code side: replies are matched by identifier + first data byte + checksum (`mks_can.cpp:58-83`).

**Follow-ups:**
- Why doesn't CAN arbitration prevent this?
- How would you detect it from the error counters?

**Traps:** Blaming termination or bitrate.

## Q-ELEC-12
- level: intermediate
- topic: pull-up sizing
- type: whiteboard

**Question:** Derive the acceptable range of I²C pull-up resistance for your J3 encoder on 1.5 m of cable.

**Expected answer:**
- Lower bound: $R_{min} = (V_{DD} - V_{OL})/I_{OL} = (3.3 - 0.4)/3\text{ mA} \approx 967\ \Omega$.
- Rise time 30→70 %: $t_r = RC\ln(7/3) \approx 0.847RC \le 1000$ ns (standard mode).
- Cable 1.5 m at 50–100 pF/m + pins ≈ 200 pF (assumption, not measured): $R_{max} \approx 1000/(0.847 \times 200\text{ pF}) \approx 5.9$ kΩ.
- 2.2 kΩ gives ≈ 373 ns; in parallel with a probable 10 kΩ on the AS5600 board, 1.8 kΩ, 305 ns, sink 1.83 mA < 3 mA. 10 kΩ alone would give ≈ 1.7 µs: fails.

**Follow-ups:**
- What changes at 400 kHz?
- Why do you also need pull-ups on the master side of the mux?

**Traps:** Using $t_r = RC$ or $2.2RC$ without saying which thresholds; forgetting module pull-ups in parallel.

## Q-ELEC-13
- level: intermediate
- topic: master-side pull-ups
- type: concept

**Question:** You have pull-ups on every encoder channel. Why did you add two more on the ESP32 side?

**Expected answer:**
- The TCA9548A is a switch that isolates downstream channels from the upstream bus when not selected, and is a pass-gate even when selected; the master segment must have its own defined pull-up (found in review, `WIRING.md:230-232`).
- Total eight 2.2 kΩ: 2 master + 2 per used channel.
- If the mux clone already carries 10 kΩ on its master side, either omit R1/R2 or use 4.7 kΩ (`A_FAIRE.md:31`); still to measure.

**Follow-ups:**
- What happens on the bus between transactions when no channel is selected?

**Traps:** "Channel pull-ups pull the whole bus up."

## Q-ELEC-14
- level: intermediate
- topic: I²C cabling
- type: design-choice

**Question:** How did you cable the encoders, and why that way?

**Expected answer:**
- Four wires per encoder (3V3, GND, SDA, SCL); SDA twisted with GND, SCL twisted with 3V3; lengths 0.35, 1.2, 1.5 m; soldered into the boards (`FIRMWARE_PLAN.md:40-42`).
- Twisting each signal with a supply conductor gives it a close return path and separates SDA from SCL, reducing SDA/SCL crosstalk (false START/STOP) — standard NXP recommendation.
- Strong pull-ups and 100 kHz for margin; AS5600 DIR pin bridged to GND (it floated).

**Follow-ups:**
- Why not twist SDA with SCL?
- When would you switch to a differential I²C extender (e.g. P82B96, PCA9615)?

**Traps:** Twisting SDA with SCL "like a differential pair".

## Q-ELEC-15
- level: intermediate
- topic: current budget
- type: whiteboard

**Question:** Your J2 driver is set to 5.2 A. Does the 24 V supply deliver 5.2 A to it?

**Expected answer:**
- No: 5.2 A is winding (phase) current; the chopper driver acts like a buck converter.
- At hold, power ≈ copper loss: with sine/cosine microstepping $P = R I_p^2(\sin^2 + \cos^2) = RI_p^2$; with ≈ 0.9 Ω measured per winding (`FIRMWARE_PLAN.md:47`), $0.9 \times 5.2^2 \approx 24$ W → ≈ 1 A from 24 V plus driver losses.
- Mechanical power at 60 rpm motor speed is small (2 N·m × 6.28 rad/s ≈ 12.6 W).
- So the 24 V draw is a few amps; never measured (be honest), and whether "Ma" is peak or RMS is undocumented.

**Follow-ups:**
- When does supply current approach phase current?
- How would you measure it?

**Traps:** Adding phase currents (1.6 + 5.2 + 3.2 = 10 A) and calling that the supply load.

## Q-ELEC-16
- level: intermediate
- topic: servo stall budget
- type: numbers

**Question:** Size the 12 V rail and its fuse for the wrist.

**Expected answer:**
- ST3215: 180 mA idle to 2.7 A stall each; three = 8.1 A, plus ≈ 0.3 A for the ESP32 branch (`WIRING.md:331-336`).
- LRS-150-12, 12.5 A: margin OK. 7.5 A fuse F2 (designed) would survive short stalls but blow on a sustained multi-servo stall and take the ESP32 down (buck is downstream of F2).
- Options: 10 A fuse with ≥ 1.5 mm² wire, or a separate small fuse for the logic branch.
- C1 1000 µF / 35 V at the board absorbs current pulses.

**Follow-ups:**
- Why is the logic tapped after F2 a problem?
- What happens if you add the gripper servo?

**Traps:** Forgetting that F2 is not actually fitted today.

## Q-ELEC-17
- level: intermediate
- topic: fuses and wire gauge
- type: debugging

**Question:** A short circuit happens in the 24 V wiring to J3. What limits the current today, and what should?

**Expected answer:**
- As built, only the RSP-320-24's overload protection (above its 13.4 A rating): fuses F1/F2 are designed and bought but not fitted (`WIRING.md:398`).
- A fuse protects the conductor: it should be at the source and rated below the ampacity of the thinnest downstream wire (10 A with 1.5 mm²).
- Wire gauge is inconsistent in docs (1.5 mm² vs 0.5–0.75 mm²) and not documented as built; 0.5 mm² with > 13 A available is under-protected.
- Note README says fuses are present: wrong.

**Follow-ups:**
- Why "protect the wiring, not the supply"?
- What is the voltage drop on 1 m of 0.75 mm² at 3 A? (≈ 0.14 V round trip)

**Traps:** Claiming the fuses are installed.

## Q-ELEC-18
- level: intermediate
- topic: grounding
- type: design-choice

**Question:** Explain your grounding scheme.

**Expected answer:**
- Star point (WAGO 221-415) with exactly five conductors: 24 V COM, 12 V COM, buck GND, ESP32 GND, Waveshare GND (`WIRING.md:92-102`).
- Logic peripherals (SN65, TCA, AS5600) ground at the ESP32 header, keeping signal loops small.
- Reason: motor and servo return currents each have their own wire back to the reference, so they don't shift the logic ground (8 A × 20 mΩ shared = 160 mV).
- Common ground between rails is required for CAN common mode and UART.
- DC side floats relative to PE; bonding the star to PE is an open decision; PCB holes have copper keep-outs because the plate is earthed.

**Follow-ups:**
- Where is the ground loop in your system? (two USB cables to the same PC)
- What does X3's GND terminal do to the servo return path?

**Traps:** "All grounds connected anywhere is fine."

## Q-ELEC-19
- level: intermediate
- topic: ground loop through USB
- type: debugging

**Question:** With both boards on USB and the carrier board's servo GND terminal connected, what can go wrong if the Waveshare's heavy ground wire to the star loosens?

**Expected answer:**
- X3's GND puts the adapter's ground in parallel with its power return to the star (`A_FAIRE.md:38`); with a loose heavy wire, servo return current (up to 8 A at stall) flows through the carrier board's GND, the ESP32's ground pins and/or the two USB cable shields through the PC.
- Symptoms: ground bounce, I²C errors, CAN errors, USB disconnects, potentially a burnt trace or USB port.
- Mitigation: tighten the star wire, USB isolator or powered hub (`FIRMWARE_PLAN.md:184`), single-ESP32 architecture removes one USB link.

**Follow-ups:**
- How would you detect this with a multimeter?

**Traps:** Saying USB grounds are isolated by default.

## Q-ELEC-20
- level: intermediate
- topic: E-stop rating
- type: design-choice

**Question:** Your E-stop contacts break the rails directly. Any concern?

**Expected answer:**
- DECA A20 contacts: 8 A resistive / 4 A inductive at 24 V DC (`WIRING.md:319-321`); breaking a multi-axis stall into motor drivers is inductive and can exceed that; DC arcs don't self-extinguish.
- Risk: contact wear or welding (a welded E-stop no longer stops).
- Recommended fix: button drops the coil of a DC-rated relay/contactor that breaks +24V_SW/+12V_SW, with a flyback diode on the coil; also the standard route to a rated stop category.

**Follow-ups:**
- Why is DC harder to break than AC?
- Where would you put the flyback diode and what does it do to the drop-out time?

**Traps:** "It's an E-stop, it is rated for that."

## Q-ELEC-21
- level: intermediate
- topic: strapping pin GPIO5
- type: concept

**Question:** GPIO5 is a strapping pin. Why is it acceptable as your CAN RX?

**Expected answer:**
- GPIO5 is sampled at reset (SDIO slave timing) and must be high (internal pull-up).
- It is driven by the SN65HVD230's R output, which is high while the bus is recessive, i.e. at power-up and reset (`WIRING.md:339-341`).
- Don't add an external pull-down.
- Residual risk: a bus held dominant at boot would read low; on ESP32 that only changes SDIO timing, boot still succeeds.

**Follow-ups:**
- Which strapping pin would be dangerous to use, and why? (GPIO12: flash voltage)

**Traps:** "Strapping pins can never be used."

## Q-ELEC-22
- level: intermediate
- topic: 30 vs 38 pins
- type: behavioral

**Question:** Tell me about a documentation error that could have cost you a PCB.

**Expected answer:**
- Docs said "ESP32 DevKit 38 pins" for a week; Jibs counted 2 × 15 = 30 pins on 2026-11-25; commit `9d54063` fixed six documents and the drawing in one go, leaving the historical journal untouched.
- No firmware impact: GPIO 4, 5, 16, 17, 21, 22 exist on both variants (why it went unnoticed).
- PCB impact avoided: a 38-pin DevKitC footprint has 2 × 19 pins and a different order; and 30-pin boards come in 22.86 or 25.4 mm widths, so the footprint's right row is drawn at 22.86/25.4/27.94 mm, all connected, then checked on a 1:1 print.
- Lesson: physical facts get measured, not inherited from earlier docs.

**Follow-ups:**
- What else on the board depended on a dimension you weren't sure of? (TCA9548A 17.78 vs 20.32 mm)

**Traps:** Blaming the tool or minimising the error.

## Q-ELEC-23
- level: intermediate
- topic: D1 Schottky
- type: design-choice

**Question:** Why is there a Schottky diode in series with the 5 V input of the carrier board, and what does it cost?

**Expected answer:**
- 1N5819 D1 protects against swapping the X1 wires (otherwise 3V3 domain goes negative) and stops USB from back-feeding ≈ 4.7 V into the buck's output when 12 V is off (`PCB_HANDOFF:121`).
- Cost: ≈ 0.3–0.4 V drop → ≈ 4.65 V at VIN; the DevKit's ~1 V-dropout LDO then has little margin → set the buck to 5.0–5.2 V at X1 before plugging the ESP32 (`A_FAIRE.md:37`).
- Schottky instead of silicon for lower drop; ideal-diode MOSFET would be better but not through-hole friendly.

**Follow-ups:**
- What happens to the 3.3 V rail if the buck is set to 4.8 V?
- How do you check whether your DevKit has its own USB diode? (USB only, VIN 4.6–4.75 V = yes)

**Traps:** Saying the diode has no drawback.

## Q-ELEC-24
- level: intermediate
- topic: track width
- type: whiteboard

**Question:** Justify your 0.5 mm and 0.8 mm track widths.

**Expected answer:**
- IPC-2221 external: $I = 0.048\,\Delta T^{0.44} A^{0.725}$ (A in mil²). 1 oz = 1.37 mil.
- 0.8 mm = 31.5 mil → 43 mil² → ≈ 2.0 A at ΔT = 10 °C; 0.5 mm → 27 mil² → ≈ 1.4 A.
- Actual: < 0.5 A on 5 V, < 0.2 A on 3V3, mA on signals: tenfold margin; widths chosen for robustness and low drop (10 cm of 0.8 mm ≈ 61 mΩ).
- Copper weight not specified in the order docs: assumed 1 oz PCBWay default.

**Follow-ups:**
- What would change for a board carrying the 24 V motor current?
- Why do internal layers need wider tracks for the same current?

**Traps:** Quoting a width rule without the temperature rise and copper thickness.

## Q-ELEC-25
- level: intermediate
- topic: scripted PCB
- type: design-choice

**Question:** Why did you generate the KiCad project with Python scripts instead of drawing it?

**Expected answer:**
- Single source of pinouts (`generer_schema.py:35-49`, imported by the footprint generator).
- Deterministic UUIDs via `uuid5` → regenerating an unchanged design gives identical files; git diffs show only real changes.
- Cheap, safe iterations: five versions in a day (rows, R9, X3 poles) each followed by full re-check.
- Fits an AI-assisted workflow where code is reviewed and re-run.
- Trade-offs: scripts overwrite outputs (no hand edits then regeneration), primitive router, only sensible for small boards.

**Follow-ups:**
- What would you do if you needed a manual tweak?
- How do you know the generated board matches the intended wiring?

**Traps:** Claiming it is better than KiCad's GUI in general.

## Q-ELEC-26
- level: intermediate
- topic: board checks
- type: concept

**Question:** DRC passed with zero errors. Why did you write another connectivity checker?

**Expected answer:**
- DRC and schematic parity trust KiCad's net names: if the schematic is wrong, board and schematic agree and both checks pass.
- `controle_liaisons.py` rebuilds connectivity from geometry (pads, tracks, vias as segments with radii; union-find on overlaps; sampling against filled pour polygons) and compares with a hand-typed list from `WIRING.md`, not from the schematic.
- Also checks min clearance (0.47 mm), plane contacts, duplicated pads linked, keep-outs empty; validated on faulty copies (cut track, short).
- Third layer: 1:1 paper print with the real parts.
- The export script also refuses if the parity check silently didn't run.

**Follow-ups:**
- What class of error can none of the three checks catch?
- Complexity of the pairwise overlap test, and how would you speed it up?

**Traps:** "DRC = correct board."

## Q-ELEC-27
- level: intermediate
- topic: E-stop and CAN errors
- type: debugging

**Question:** You press the E-stop. What happens on the CAN bus, and what does your firmware do?

**Expected answer:**
- Drivers lose power and vanish; the ESP32 still transmits, gets no ACK.
- Fault confinement: each TX error +8 on TEC; ≥ 96 warning, ≥ 128 error-passive; an ACK error while error-passive does not increment TEC, so a lone node typically stays error-passive, not bus-off.
- Firmware (`mks_can.cpp:39-47`): bus-off → `twai_initiate_recovery()`, stopped → `twai_start()`, > 2 queued frames → flush; warning threshold 95 errors (`config.h:65`); motion refused if a board is silent; never releases.
- Behaviour on power return never tested (`GUIDE_UTILISATION.md:343`).

**Follow-ups:**
- When power comes back, what state are the drivers in and what is lost? (multi-turn counter; joint angle recovered from AS5600)

**Traps:** Claiming you tested it.

## Q-ELEC-28
- level: deep
- topic: R9 / reset behaviour
- type: debugging

**Question:** When you flashed the main ESP32 with the 24 V on, J2 moved by about 18°. How do you investigate?

**Expected answer:**
- Facts: J2 went −15.6° → +2.7° on the first powered flash (`JOURNAL_2026-11-24_25.md:56`); later flashes with the arm supported didn't move it.
- Hypothesis: during reset GPIO4 (TWAI TX) has its internal pull-down → SN65HVD230 D low = dominant; this transceiver has no TXD dominant time-out → bus held dominant for the boot → error frames; driver reaction unknown.
- Test (`A_FAIRE.md:40`): hold EN, measure CANH − CANL; 1.5–3 V = held dominant. Scope the bus during a reset; check driver error/menu state.
- Fix on PCB: R9 10 kΩ pull-up → divider with ≈ 45 kΩ internal pull-down ≈ 2.7 V (`PCB_HANDOFF:107`). Alternatives: transceiver with dominant time-out (TJA1051), silent/standby pin driven by a pin with pull-up.
- Also rule out: firmware sending commands at boot (holding rule says none), USB auto-reset, `microstep` command.

**Follow-ups:**
- Why not just never flash under power? (the rule exists; the fix is defence in depth)
- What other ESP32 pins have reset pulls you should know?

**Traps:** Presenting the hypothesis as proven.

## Q-ELEC-29
- level: deep
- topic: bitrate vs length
- type: whiteboard

**Question:** Derive why CAN at 500 kbit/s is limited to roughly 100 m, and show your bus has margin.

**Expected answer:**
- All nodes must see the same bit before the sample point: round trip (2 × length × ≈ 5 ns/m) + 2 × transceiver loop delay (≈ 150–250 ns each) + controller delays < propagation segment.
- ESP-IDF 500 k timing: 80 MHz/8 = 100 ns tq, 20 tq/bit = 2 µs, sample point 16/20 = 80 % → ≈ 1.6 µs available, minus sync and phase segments; rule of thumb ≈ 100 m at 500 k, 40 m at 1 M.
- Bus here ≈ 2 m: round trip ≈ 20 ns; enormous margin; even 1 Mbit/s would work.
- Bus load: ≈ 0.26 ms per 8-byte frame; ≈ 12 frames per 20 ms cycle ≈ 15 %.

**Follow-ups:**
- What limits your loop rate then? (waiting for replies, `FLUX_ATTENTE_CAN_MS`, measured 11 ms cycle)

**Traps:** Saying the limit is resistive attenuation.

## Q-ELEC-30
- level: deep
- topic: back-driven steppers
- type: concept

**Question:** The shoulder falls after an E-stop. What happens electrically inside the stepper driver, and is it a risk?

**Expected answer:**
- The PM stepper becomes a generator: $e = K_e\omega$; through a 50:1 gearbox a 1 rad/s joint fall means 50 rad/s at the motor; with an illustrative Ke ≈ 0.4 V·s/rad, ≈ 20 V peak.
- Driver MOSFET body diodes rectify it onto the driver's V+ capacitor; the rail is disconnected so the cap charges; could exceed rating if faster.
- During powered overhauling moves, energy flows back into the 24 V rail; a switch-mode supply cannot sink it → voltage pump-up.
- No TVS or braking resistor in the design; low speeds (60 rpm cap) keep it small; not observed or measured.
- Mitigations: TVS at the drivers, shunt/braking circuit, mechanical counterbalance or brake.

**Follow-ups:**
- Would shorting the windings help? (dynamic braking; but closed-loop drivers sit in between)

**Traps:** "Steppers can't generate."

## Q-ELEC-31
- level: deep
- topic: stop categories
- type: design-choice

**Question:** Design a better stop for this arm.

**Expected answer:**
- Current: Category 0 (immediate power removal) on unbraked gravity axes → arm falls.
- Options: fail-safe spring-applied brakes on J2/J3 (or a self-locking stage); Category 1: firmware commands stop-and-hold, a timed safety relay removes power after the arm is stopped; DC-rated contactor instead of breaking rails in the button; E-stop status input to the MCU; counterbalance spring on J2 so a power loss is benign.
- Keep the controller alive (already done) and add tested recovery behaviour.
- Then actually test it, which hasn't been done.

**Follow-ups:**
- Which standards would you look at? (IEC 60204-1, ISO 13850, ISO 10218 for robots)

**Traps:** Proposing a software-only E-stop.

## Q-ELEC-32
- level: deep
- topic: router
- type: whiteboard

**Question:** Sketch how your PCB auto-router works.

**Expected answer:**
- Grid 1.27 mm, two layers; pads mark their cell and nearby cells "neighbour of net X"; cells near two nets blocked → clearance by construction (`generer_pcb.py:157-169`).
- Dijkstra over (layer, i, j, direction): step 1, turn +0.4, against layer direction +1.0 (top horizontal, bottom vertical), via 6, layer change on own through-hole pad 0.1 (`:197-230`).
- Multi-pin nets grow a tree from the existing routed set to the nearest remaining pad (Prim-like Steiner approximation) (`:177-195`).
- Fixed net order: duplicated header rows first, power, I²C, encoders, CAN, UART, GND last (pours cover it); no rip-up-and-reroute: failure stops the script.
- Collinear steps merged into segments.

**Follow-ups:**
- Why does the layer-direction rule help a sequential router, and what does it cost? (vias, fragmented ground pour: 15 islands)
- How would you add rip-up?

**Traps:** Calling it A* (no heuristic) or claiming optimality.

## Q-ELEC-33
- level: deep
- topic: I²C failure handling
- type: debugging

**Question:** An encoder read starts failing intermittently during fast moves. What do you check, in order?

**Expected answer:**
- Firmware evidence: failed-read counter, which channel, jump rejections (> 3°, `config.h:180`), five consecutive failures stop the flow (`:183`).
- Electrical: scope SDA/SCL at the encoder end — rise times (expect ~0.3–0.4 µs), glitches coinciding with motor PWM edges; cable routing next to motor cables; pull-ups fitted on that channel.
- Bus stuck low? Check for SDA held low after a timeout; implement 9-clock recovery (planned, not implemented; only a 50 ms `Wire.setTimeOut`).
- Mechanical: connector/solder joint flexing with the joint (wires soldered into boards), magnet status bits.
- Mitigations: slower clock, stronger pull-ups (≥ 1 kΩ), shielding, separate routing, differential extender.

**Follow-ups:**
- What is the I²C bus-recovery procedure exactly?

**Traps:** Jumping to "replace the encoder".

## Q-ELEC-34
- level: deep
- topic: GPIO reset states
- type: concept

**Question:** Why does a GPIO's state *during reset* matter in a motor system, and how do you design for it?

**Expected answer:**
- Firmware doesn't run during reset and boot (hundreds of ms); pins sit at their reset defaults (inputs with internal pulls, e.g. GPIO4 pull-down, GPIO5/0/15 pull-up) and strapping pins are sampled.
- Any actuator or bus input connected to such a pin sees that default: here, CAN TX low = dominant bus.
- Design: external pull-ups/pull-downs to put every safety-relevant line in its inactive state (R9), transceivers with dominant time-out or standby pins, enable lines that default to safe, and confirm with a scope during reset.
- Project: R9 on the board, flash with power off, PC tools don't toggle DTR/RTS.

**Follow-ups:**
- Why is "motor disabled" not the safe default for J2?

**Traps:** Assuming pins are high-impedance and harmless at reset.

## Q-ELEC-35
- level: deep
- topic: doc inconsistencies
- type: behavioral

**Question:** If I open your wiring drawing, will it match the arm?

**Expected answer:**
- No, and say so: `robot_schematic.svg` still shows the LRS-350-24 supply, CAN on GPIO5→CTX / GPIO4→CRX (original plan), encoders on mux channels 0–2, and fuses that are not fitted.
- The truth is `firmware/include/config.h` and `WIRING.md` (netlist + as-built notes); README's "fuses on both rails" is also wrong.
- Lesson: one source of truth per fact, generated artefacts regenerated after changes; that's exactly why the PCB is generated from scripts and checked against `WIRING.md`.

**Follow-ups:**
- How would you prevent drift between drawing and netlist? (generate the drawing from the same netlist, as the PCB does)

**Traps:** Defending the drawing as current.

## Q-ELEC-36
- level: deep
- topic: bring-up mistakes
- type: behavioral

**Question:** Tell me about the bring-up night. What went wrong electrically and what did you learn?

**Expected answer:**
- First ESP32 dropped off USB after 5 s, even bare: replaced (`JOURNAL_2026-11-17_18.md:19`).
- CAN module first on "D0/D1" (flash pins on a 38-pin board), then on RX0/TX0 (USB serial): caught before damage, moved to D4/D5.
- All drivers on ID 1 saturated the bus: IDs set one at a time.
- Encoders found on channels 5–7, not 0–2, by turning each joint by hand.
- Firmware released motors at boot + USB auto-reset → J2 fell → holding rule.
- Lessons: verify pin roles before power, add nodes one at a time, measure the bus (60 Ω check), map sensors physically, "released" is not safe.

**Follow-ups:**
- What would you do differently on the next robot's bring-up?

**Traps:** Presenting it as smooth; blaming others.

## Q-ELEC-37
- level: deep
- topic: level shifting and ESD
- type: concept

**Question:** Do you need level shifting or ESD protection anywhere?

**Expected answer:**
- Level shifting: no; every logic interface is 3.3 V (SN65HVD230, TCA9548A at 3.3 V, AS5600 3.3 V variant, servo adapter logic). The CAN bus itself is differential and voltage-agnostic between 3.3/5 V transceivers. AS5600 must never get 5 V (`FIRMWARE_PLAN.md:32`).
- ESD: no dedicated protection added; the 1.5 m encoder cables to the joints are exposed and touch-able; a future board could add TVS arrays on the encoder terminals and series resistors on SDA/SCL; CAN transceivers have built-in bus-pin ESD ratings.
- Honest: not considered in v0.5.

**Follow-ups:**
- Where would you place the TVS and why near the connector?

**Traps:** Claiming the ESP32 is 5 V tolerant.
