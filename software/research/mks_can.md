> Research note produced 2026-10-27 for the software specification. Confidence tags inside: [V]/[SRC] verified in a fetched source, [D] derived, [M]/[MIRROR] unverified, [UNCONFIRMED]/[VERIFY] open. Local file paths mentioned in the note refer to the research scratch area and are not part of the repository.

# MKS SERVO42D/57D CAN Protocol: Research Note

Source: "MKS SERVO42D/57D CAN User Manual V1.0.9" (firmware V1.0.9, Nov-2025), text extraction at
`(text extraction of the manual PDF; the PDF is at github.com/makerbase-motor/MKS-SERVO42D-57D, User Manual/V1.0.9)`.

Conventions used in this note:

- Page references (`p.NN`) are the manual's printed page numbers.
- All values are hexadecimal unless marked otherwise.
- `B1` is the command code, `B2..Bn` the data bytes, and the last byte is the CRC. The CAN ID is not counted in `B1..`.
- `DLC` is the number of bytes after the CAN ID, including the CRC. This is the convention that matches the field tables in the manual (e.g. 83H: code + 2 current bytes + CRC = DLC 4).
- "Verified" means I recomputed the checksum of the manual's example frame and it matches.

---

## 1. CAN frame format

### 1.1 Identifier and DLC

| Item | Value | Source |
|---|---|---|
| Frame type | Standard 11-bit ID, classic CAN data frames, max 8 data bytes | p.25 |
| Slave ID range | 0x01 to 0x7FF (2047 slave IDs) | p.25, p.9 |
| Broadcast ID | 0x00 (all drivers on the bus execute, none reply) | p.25, p.26 |
| Default slave ID | 0x01 | p.22, p.40 |
| Group ID | 0x01 to 0x7FF, set with 8DH; all drivers with that group ID execute, none reply | p.43 |
| Downlink (host to driver) | `ID=slave`, DLC = bytes after ID | p.25 |
| Uplink (driver to host) | `ID=slave` (the driver's own ID), DLC = bytes after ID | p.25 |

- The bus-level electrical layer on the driver is a TJA1051T transceiver (p.9). The ESP32 side uses an SN65HVD230. The manual does not discuss compatibility; this is standard ISO 11898-2 and expected to work.
- Supported bit rates: 125k / 250k / 500k (default) / 1M (command 8AH, p.40; menu CanRate p.21).

### 1.2 Byte order

- All multi-byte data fields are **big-endian** (MSB first). Statement: "Instruction data and return data are stored in big-endian format" (p.14, section 1.11.1).
- Signed fields are two's complement, e.g. `FF FF C0` = -0x4000 for int24 (p.86).

### 1.3 Checksum (CRC)

Rule (p.14, section 1.11.1; p.25):

```
CRC = (CAN_ID + B1 + B2 + ... + B(n-1)) & 0xFF        (8-bit sum, no carry, no inversion)
```

- The **CAN ID byte is included** in the sum. The manual's example is `01 83 0C 80` -> CRC `10`, and `(0x01+0x83+0x0C+0x80) & 0xFF = 0x10`.
- The same rule applies to uplink frames (driver replies). Example: reply `01 9D 01 9F` (p.49, 9DH section): `1+0x9D+1 = 0x9F`.
- For broadcast frames the ID is 0x00, so the sum is just the data bytes. Example `00 FD 01 2C 02 00 0C 80 B8` (p.95) verified.
- I recomputed about 20 examples from the manual; all match except the ones listed under Uncertainties (F4 negative example, p.86; the 9AH DLC).

### 1.4 Replies and the 8CH response mode

Reply format is always: `ID=slave, DLC, B1=echoed code, B2.. = status/data, CRC`. The status values are per command (see the sections below).

**8CH "Configure slave response method"** (p.41, section 5.2.12). Data: `8C XX YY CRC` (DLC 4).

| XX (respond enable, CanRSP) | YY (active reporting) | Behaviour for motion commands (FD/FE/F4/F5/F6/F7 etc.) |
|---|---|---|
| 00 (disabled) | 00 or 01 | No reply at all. Use `F1H` to poll the running status (p.41, p.22). |
| 01 (enabled) | 00 (disabled) | Immediate ack only: `01` = started, `00` = failed. No completion message. |
| 01 (enabled) | 01 (enabled) = **default** | Immediate ack (as above), then a **second uplink frame** when the motion finishes: `02` = complete, `03` = stopped by end limit. |

- Defaults: XX=01 and YY=01 (p.41). The menu item CanRSP (p.22) only controls XX.
- Manual's example (p.41): `01 FD 02 80 02 00 00 FA 00 7C`, a position-mode-1 command used to illustrate the response modes. This example has an extra `00` byte, see Uncertainties.
- Reads (30H..3EH) are not stated to be suppressed by 8CH. Unknown.
- Whether the 8CH setting persists across power cycles is not stated.

### 1.5 Response status code conventions

- Set/config commands reply with `status = 1` for success and `0` for failure (most, e.g. 83H has 0/1/2, see section 5).
- Motion commands reply with a running status (0 fail, 1 start, 2 complete, 3 end-limit stop, 5 sync-received). See section 3.

---

## 2. Work modes (82H)

Command: `82 mode` (DLC 3), reply `82 status` (status 0 = fail, 1 = success). p.35, section 5.2.2.

| Code | Mode | Interface | Encoder used | Max speed (RPM) | Current behaviour | Source |
|---|---|---|---|---|---|---|
| 00 | CR_OPEN | Pulse (STEP/DIR/EN) | No (open loop) | 400 | Fixed at Ma | p.20, p.35 |
| 01 | CR_CLOSE | Pulse | Yes | 1500 | Fixed at Ma; Hold Ma applies | p.20, p.35 |
| 02 | CR_vFOC | Pulse | Yes (FOC) | 3000 | Self-adaptive; max = Ma | p.20, p.35 |
| 03 | SR_OPEN | Serial / CAN (bus) | No | 400 | Fixed at Ma | p.20, p.35 |
| 04 | SR_CLOSE | Serial / CAN (bus) | Yes | 1500 | Fixed at Ma; Hold Ma applies | p.20, p.35 |
| 05 | SR_vFOC | Serial / CAN (bus) | Yes (FOC) | 3000 | Self-adaptive; max = Ma | p.20, p.35 |

- Default mode: CR_vFOC (02) (p.20, p.35).
- **For CAN control, use an SR_* mode.** The bus-control commands (sections 9-11 of the manual) are "only valid in SR_OPEN / SR_CLOSE / SR_vFOC" (p.68, p.70). The manual's examples use `82 05` (SR_vFOC, "Bus FOC mode") everywhere (p.72, p.76, p.82, p.89, p.93).
- Recommended for this project: **SR_vFOC (05)**: encoder-closed-loop FOC, the only one with a 3000 RPM limit and a self-adaptive current.
- Note: the menu option for 05 is "CAN Bus Closed-Loop FOC Mode" (p.99).
- Typo in the manual: "SR_CLSOE" (p.21, p.68). Means SR_CLOSE.
- Hold current percentage (9BH) is "invalid" in vFOC (p.20).
- Whether a mode change takes effect immediately or needs a reset is not stated. Uncertain.

---

## 3. Motion commands

### 3.1 Common fields

**Speed field** (used by F6, FD, FE, F4, F5). Two bytes, packed (p.72, p.78):

| Byte | Bit 7 | Bits 6..4 | Bits 3..0 | Bits 7..0 |
|---|---|---|---|---|
| Byte 2 | dir | reserved | speed[11:8] | |
| Byte 3 | | | | speed[7:0] |

- `dir`: 0 = CCW, 1 = CW (manual's label for F6: "dir: the value range is 0/1 (CCW/CW)", p.72). See Uncertainties for the sign convention.
- Speed range: **0 to 3000 RPM** (p.68, p.72). A 12-bit field could hold up to 4095 but values above the mode limit are clamped: "If the set speed is greater than the maximum speed of the control mode, the motor runs at the maximum speed of the control mode" (p.68).
- Speed 0 = stop (p.68).
- Mode max speed: SR_OPEN 400, SR_CLOSE 1500, SR_vFOC 3000 RPM (p.68).
- **Speed is referenced to 16 microsteps.** Manual (p.68): "The speed value is calibrated based on 16/32/64 subdivisions, and the speeds of other subdivisions need to be calculated based on 16 subdivisions." Example: speed=1200 gives 2400 RPM at 8 microsteps, 1200 at 16/32/64, 150 at 128. So for 8 and 128 (and by extension 1, 2, 4, 256) the rule is `RPM_eff = speed * 16 / MStep`. 32 and 64 are stated as equal to 16 (which does not match the same rule), see Uncertainties.

**Acceleration field `acc`** (one byte, 0 to 255). Semantics (p.69, section 9.1):

- `acc = 0`: no ramp. Speed jumps directly to the commanded value.
- `acc != 0`: the speed changes by exactly **1 RPM** every `t = (256 - acc) * 50 us`, moving toward the target (accelerating: `Vt2 = Vt1 + 1` up to target; decelerating: `Vt2 = Vt1 - 1` down to target).
- Equivalent slope: `ramp = 1 RPM / ((256 - acc) * 50 us) = 20000 / (256 - acc)  RPM/s`.

| acc | Step period | Slope (RPM/s) | Notes |
|---|---|---|---|
| 0 | none | infinite (instant) | No ramp |
| 1 | 12.75 ms | 78.4 | Slowest ramp |
| 2 | 12.70 ms | 78.7 | Manual's common test value |
| 128 | 6.4 ms | 156 | |
| 236 | 1.0 ms | 1000 | Manual's worked example: 0 to 3000 RPM in 3 s |
| 255 | 50 us | 20000 | Near-step |

- The manual's worked example (p.69): acc=236, speed=3000: speed reaches 1, 2, 3 ... RPM at 1, 2, 3 ms, and 3000 RPM at 3000 ms.
- The same acc applies to deceleration and to stop commands (p.69, p.74).
- The manual does not describe jerk limiting. It mentions "curve acceleration and deceleration" in the version notes (p.1, V1.0.1) and feature 3 (p.8), but section 9.1 describes linear 1-RPM steps. Treat as linear trapezoidal; see Uncertainties.

**Reply codes for motion** (section 3.2-3.4 below).

### 3.2 F3H: motor enable (bus mode)

Source: p.71, section 9.2.2.

| Byte | Field | Values |
|---|---|---|
| B1 | 0xF3 | |
| B2 | enable | 00 = disable (loose shaft); 01 = enable (shaft lock) |

- DLC 3. Reply `F3 status`: 1 = success, 0 = fail.
- "In bus control mode, the motor's enable state is no longer controlled by the level of the En pin, but is controlled by the command." (p.71). So F3 is the enable source in SR_* modes.
- Field layout only: `01 F3 01 CRC` with CRC = (0x01 + 0xF3 + 0x01) & 0xFF = 0xF5 (the manual has no worked F3 example).

### 3.3 F7H: emergency stop

Source: p.71, section 9.2.3.

- Frame: `F7` (DLC 2, CRC only). Example in manual: `01 F7 F8` (p.81, p.85).
- Reply `F7 status`: 1 = stop successful, 0 = fail.
- Note: "not recommended when the motor speed exceeds 1000 RPM" (p.71).
- Effect: immediate stop (not a decel ramp). Use the decel stop (acc != 0 with speed 0) for normal stopping.

### 3.4 F6H: speed mode (continuous or timed)

Source: section 10, p.72-74.

**Run, continuous** (DLC 5):

| Byte | Field | Range |
|---|---|---|
| B1 | 0xF6 | |
| B2 | dir (bit 7) + speed[11:8] (bits 3..0) | dir 0/1 |
| B3 | speed[7:0] | 0 to 3000 total |
| B4 | acc | 0 to 255 |
| B5 | CRC | |

- Example (p.72): `01 F6 01 40 02 3A` = forward (CW per the 0/1 label convention, see Uncertainties), speed 0x140 = 320 RPM, acc 2.
- Example (p.72): `01 F6 81 40 02 BA` = reverse at 320 RPM, acc 2.

**Run, timed** (DLC 8): same as above plus `B5..B7 = runTime` (24-bit, unit 10 ms, range 0 to 0xFFFFFF), then CRC.

**Stop** (same frame as run with speed 0):

- `F6 00 00 acc CRC`. With acc != 0: decelerate to stop. With acc = 0: immediate stop.
- Manual example (p.74): `01 F6 00 00 02 F9` = decel stop at acc=2.
- Note: "not recommended to use the immediate stop command when the motor speed exceeds 1000 RPM" (p.74).

**Reply** `F6 status` (p.73):

| Status | Meaning |
|---|---|
| 0 | Running failed |
| 1 | Start running |
| 2 | Running completed (timed mode only, after `runTime` elapses) |
| 5 | Data received for synchronous mode (section 12.3) |

Stop reply (p.74): 0 = stop failure, 1 = stop starting, 2 = stopped completing.

### 3.5 FDH: relative move by pulse count

Source: section 11.1, p.78-81.

**Run** (DLC 8):

| Byte | Field | Range / Units |
|---|---|---|
| B1 | 0xFD | |
| B2 | dir (bit 7) + speed[11:8] (bits 3..0) | |
| B3 | speed[7:0] | 0 to 3000 RPM (at 16 microsteps, see 3.1) |
| B4 | acc | 0 to 255 |
| B5..B7 | relpulses, **unsigned** 24-bit, big-endian | 0 to 0xFFFFFF |
| B8 | CRC | |

- Direction comes only from the dir bit. Pulse count is unsigned.
- Units: 1 pulse = 1 microstep (at the current MStep setting). One revolution = 200 * MStep pulses (1.8 deg motor). At 16 microsteps: 3200 pulses per rev = 0x0C80 (p.14).
- Manual examples (verified):
  - `01 FD 01 40 02 00 FA 00 3B`: "forward" per the manual (dir bit 0), 20 rev at 16 microsteps, speed 0x140 (320 RPM), acc 2. 0xFA00 = 64000 = 20 * 3200.
  - `01 FD 81 40 02 00 FA 00 BB`: opposite direction, same magnitude.
  - `01 FD 01 2C 02 04 E2 00 13`: 100 rev CW at 16 microsteps, 300 RPM, acc 2 (p.81).

**Stop** (same frame): `FD 00 00 acc 00 00 00 CRC`. acc != 0 decelerates to stop; acc = 0 is immediate.
- Example (p.80): `01 FD 00 00 04 00 00 00 02` (decel, acc 4).
- Note: immediate stop not recommended above 1000 RPM (p.80).
- Note also: a speed=0 frame with pulses=0 is the stop; it is not a hold.

**Reply** `FD status` (p.79):

| Status | Meaning |
|---|---|
| 0 | Run failed |
| 1 | Run starting |
| 2 | Run complete |
| 3 | End limit stopped |
| 5 | Data received (sync mode) |

Stop reply (p.80): 0 = stop fail, 1 = stop starting, 2 = stop complete, 3 = stop by endstop.

### 3.6 FEH: absolute move by pulse count

Source: section 11.2, p.82-85.

**Run** (DLC 8):

| Byte | Field | Range / Units |
|---|---|---|
| B1 | 0xFE | |
| B2 | dir/speed[11:8] | Note: FE has **no dir bit**; the byte is `speed[11:8]` only (manual: "speed 0 to 3000"). See Uncertainties. |
| B3 | speed[7:0] | 0 to 3000 RPM |
| B4 | acc | 0 to 255 |
| B5..B7 | absPulses, **signed** int24, big-endian | -8388607 to +8388607 |
| B8 | CRC | |

- Manual's example: `01 FE 02 58 02 00 0C 80 E7` = 600 RPM, acc 2, target absolute 0x0C80 = 3200 pulses (one rev at 16 microsteps). Verified.
- Manual's example: `01 FE 02 58 02 FF F3 80 CD` = 600 RPM, acc 2, target -0x0C80 = -3200 pulses. Verified.
- Position zero: must be set first with 91H (origin homing) or 92H (set current position as zero). Otherwise default is power-on position ("midnight") (p.82-85).
- Range: int24 pulses. At 16 microsteps (3200 pulses/rev) this is about **+/-2621 rev**. At 256 microsteps (51200/rev) it is about **+/-164 rev**.

**Stop**: `FE 00 00 acc 00 00 00 CRC` (decel with acc != 0; immediate with acc = 0). Example (p.84): `01 FE 00 00 04 00 00 00 03`.

**Reply** `FE status`: same codes as FD (0 fail, 1 start, 2 complete, 3 end limit stopped, 5 sync). p.83. Stop reply: same as FD stop (p.84).

### 3.7 F4H: relative move by coordinate (encoder counts)

Source: section 11.3, p.86-89.

**Run** (DLC 8): `F4 | dir/speed[11:8] | speed[7:0] | acc | relAxis (int24 signed) | CRC`.

- `relAxis` in **encoder counts, 16384 per revolution (0x4000 = 360 deg)**, signed int24, range -8388607 to +8388607 (about +/-512 rev).
- Manual examples:
  - Start at coordinate 0x8000. `01 F4 02 58 02 00 40 00 91`: 600 RPM, acc 2, relAxis +0x4000 -> final coordinate 0xC000. Verified.
  - `01 F4 02 58 02 FF FF C0 00 09` (manual's negative example, p.86) does **not** match its checksum: the computed CRC of the bytes as printed is `0x0F`, not `0x09`. Also it contains an extra `00`. The intended frame is probably `01 F4 02 58 02 FF C0 00 ..` (-0x4000); the F5 analogue `01 F5 02 58 02 FF C0 00 11` (verified) carries the same value. Treat F4 negative as "value = int24, two's complement, sign is the MSB of relAxis". Do not copy the example bytes.
- Coordinate reference: "coordinate values are the cumulative multi-turn encoder values (16384/turn), read using 31H" (p.86). Needs a zero reference (91/92) as for FE (p.90 note 3 applies to F5; p.86 implicit).

**Stop**: `F4 00 00 acc 00 00 00 CRC`. Example (p.88): `01 F4 00 00 04 00 00 00 F9` (decel acc 4). Immediate if acc = 0 (p.88).

**Reply** `F4 status`: 0 fail, 1 start, 2 complete, 3 end limit stopped, 5 sync (p.87). Stop: 0 fail, 1 starting, 2 complete, 3 stop by endstop (p.88).

### 3.8 F5H: absolute move by coordinate (encoder counts), real-time updatable

Source: section 11.4, p.90-94.

**Run** (DLC 8): `F5 | dir/speed[11:8] | speed[7:0] | acc | absAxis (int24 signed) | CRC`.

- `absAxis` in encoder counts, 16384 per rev, int24 signed, range -8388607 to +8388607.
- Manual examples (verified):
  - `01 F5 02 58 02 00 40 00 92`: 600 RPM, acc 2, go to absolute 0x4000 (one rev).
  - `01 F5 02 58 02 FF C0 00 11`: 600 RPM, acc 2, go to absolute -0x4000.
  - `01 F5 01 2C 02 02 80 00 A7` (p.93): 300 RPM, acc 2, go to 0x28000.
- **Real-time update is supported by F5 only (as far as the manual says):** "Supports real-time updates of speed and coordinates, meaning that a new command can be issued to change the speed and coordinates while the previous command is running." (p.90 note 2; p.94 section 11.4.4; version note V1.0.5 item 5, p.2). Example (p.94): run to 0x7F8000 at 300 RPM, then after ~20 s send `01 F5 02 58 02 02 80 00 D4` to change target to 0x28000 at 600 RPM.
- Zero reference is required (p.90 note 3): 91H or 92H first. Otherwise the default power-on position is the reference (p.92).

**Stop**: `F5 00 00 acc 00 00 00 CRC`. A frame with speed = 0 **and** relAxis = 0 is a stop (not a move to 0 at speed 0). Example (p.92): `01 F5 00 00 04 00 00 00 FA`.

**Reply** `F5 status`: 0 fail, 1 start, 2 complete, 3 end limit stopped, 5 sync (p.91). Stop: 0 fail, 1 starting, 2 complete, 3 stop by endstop (p.92).

### 3.9 Command queuing and overriding (summary)

| Command | New command while running | Source |
|---|---|---|
| F5H | Accepted; changes speed and target in real time | p.90, p.94, V1.0.5 |
| FD, FE, F4 | Not stated | none |
| F6 | Not stated | none |
| Stop (acc != 0 on any of FD/FE/F4/F5/F6) | A stop frame is itself a command; it decelerates the motion | p.74, p.80, p.84, p.88, p.92 |
| Multi-motor sync (4AH/4BH) | Motion frames are buffered until 4BH executes | p.96-97 |

- The manual does not describe what happens when FD/FE/F4 are sent while a previous motion is running. Test this on the bench before relying on it.

### 3.10 Position-reached threshold (95H)

- In bus position mode "the 'position operation completed' message will only be returned when the actual position of the motor is less than the threshold" (p.44). Default enable=01, threshold=200 counts (about 4.4 deg at 16384/rev). Section 5.2.16.
- Note 2 in sections 11.x: if the threshold is reached, "it may not return position completed" (p.79, p.83, p.87, p.91). Do not rely on the completion frame if this is set.
- Manual says "maximum value 65535, which is 360 degrees" (p.44). This is inconsistent with 16384 counts/rev. See Uncertainties.

---

## 4. Feedback and read commands

All reads are "Downlink: `ID, DLC=2, B1=code, CRC`" unless stated. Replies have the same ID as the slave.

| Code | Name | Downlink DLC | Uplink (reply) layout | Units / signedness | Source |
|---|---|---|---|---|---|
| 30H | Encoder carry + value | 2 | `30, carry (int32 BE, B2..B5), value (uint16 BE, B6..B7), CRC`; DLC 8 | value 0..0x3FFF (14-bit); carry increments on wrap | p.26 |
| 31H | Cumulative multi-turn encoder | 2 | `31, value (int48 BE, B2..B7), CRC`; DLC 8 | 16384 counts/rev; signed | p.27 |
| 32H | Real-time speed | 2 | `32, rpm (int16 BE, B2..B3), CRC`; DLC 4 | RPM; signed; CCW > 0, CW < 0 (p.27) | p.27 |
| 33H | Received/commanded pulses | 2 | `33, pulse count (int32 BE, B2..B5), CRC`; DLC 6 | pulses (microsteps); signed | p.28 |
| 35H | Raw accumulated multi-turn encoder | 2 | `35, value (int48 BE, B2..B7), CRC`; DLC 8 | counts; same as 31H, labelled "raw" | p.28 |
| 39H | Position angle error | 2 | `39, error (int32 BE, B2..B5), CRC`; DLC 4 listed, but the frame is 6 bytes | 0..51200 = 360 deg; 142.2 units/deg | p.29 |
| 3AH | Enable status | 2 | `3A, enable (uint8: 1 = enabled, 0 = not), CRC`; DLC 3 | | p.29 |
| 3BH | Zero/home status | 2 | `3B, status1 (single-turn zero), status2 (non-single-turn zero), CRC`; DLC 4 | 0 going, 1 success, 2 fail | p.30 |
| 34H | IO port status | 2 | `34, port status (uint8), CRC`; DLC 3 | bit0 IN_1 (or En if remapped), bit1 IN_2 (Dir), bit2 OUT_1, bit3 OUT_2 | p.52 |
| 3DH | Release stall | 2 | `3D, status (0 fail, 1 success), CRC`; DLC 3 | | p.50 |
| 3EH | Stall state | 2 | `3E, status (0 not stalled, 1 stalled), CRC`; DLC 3 | | p.50 |
| F1H | Motor operating status | 2 | `F1, status, CRC`; DLC 3 | 0 query failed, 1 stop, 2 speed up, 3 speed down, 4 full speed, 5 homing, 6 calibration | p.70 |
| 40H | Version / calibration | 2 | `40, byte2 (hi nibble = cal flag, lo nibble = hardVer), byte3..4 firmVer, CRC`; DLC 5 | cal=1 calibrated; hardVer 2 = S42D_CAN, 4 = S57D_CAN | p.33 |

### 4.1 Encoder and position interpretation

- `30H`: the reply reports `carry` (a signed 32-bit count of full turns) and `value` (the 14-bit single-turn angle). A wrap from 0x3FFF to 0 increments `carry`. Total counts = `carry * 0x4000 + value` (inferred from the wrap rule on p.26; the manual does not state the formula explicitly).
- `31H`: "after one turn clockwise, value += 0x4000; after one turn CCW, value -= 0x4000" (p.27). This is the same quantity as 30H, combined into one int48.
- Example (p.27, p.28): from 0x3FF0 one turn CCW gives 0x7FF0 (text); one turn CW gives 0xFFFFFFFFFFF0 (text). These two examples contradict the 31H rule quoted just above (see Uncertainties on sign convention).
- Example reply (p.102, section 13.3): `01 31 FF FF FF 09 3C 96 0A` -> int48 value `FFFFFF093C96` = **-16171882 counts** (about -987 rev). Verified: the CRC matches. The manual does not say what position the motor was in for this example.

### 4.2 Speed read (32H)

- Signed int16, RPM. CCW positive, CW negative (p.27). Note: the manual's section 3.2 and 10.1 use "dir = 0/1 (CCW/CW)" for the command, which is consistent with 32H: bit7 = 1 means CW, which gives a negative reading.

### 4.3 Pulse count (33H)

- int32, pulses. Example: after a move, "view the number of pulses" with `01 33 34` (p.85). The manual does not say whether this counts commanded pulses or encoder-derived pulses. Uncertain.

### 4.4 Angle error (39H)

- `error` is "the difference between the position angle controlled by the command and the real-time angle position of the motor. The unit is 0~51200, which means 0~360 deg" (p.29). Thus 142.22 units/deg. 51200 = 256 * 200, which suggests the error is in 256-microstep units (inference, not stated).

### 4.5 Enable status (3AH), home status (3BH), stall (3DH, 3EH), IO (34H)

- 3AH: `enable = 1` motor enabled, `0` not (p.29).
- 3BH: status1 is single-turn zero, status2 is non-single-turn zero; `0` going, `1` success, `2` fail (p.30). Version note V1.0.7: 3BH "adds the ability to read the zero-state value" (p.1), but the body does not describe the zero-state format.
- 3EH: `00` not stalled, `01` stalled (p.50). 3DH releases the stall: `1` success, `0` fail (p.50).
- 34H: see the table above. When limit remap (9EH) is active, bit0 = En and bit1 = Dir (p.52).
- 36H writes OUT pins (p.53): data byte with bits 7..4 = mask/value, bits 1..0 = 0.

### 4.6 Periodic auto-report (01H)

- Setup: `01, DLC 5, B1=01, B2=code (of a read-only parameter), B3..B4=timer (ms, big-endian), CRC`. Example (p.31): `01 01 31 03 E8 1E` = report the cumulative encoder (31H) every 1000 ms.
- Reply to setup: `01, DLC 4, B1=01, B2=code, B3=status (0 fail, 1 success), CRC`.
- Periodic frames: `01, DLC n, B1=code, B2..=param, CRC`. Timer 0 disables.
- Minimum allowed timer and whether this interacts with 8CH are not stated. Could be used to reduce read traffic instead of polling 31H.

### 4.7 Configuration read-back (00H)

- `00 code`: reads back a write-only config parameter. Example: `01 00 82 ...` for working mode (p.32). Unsupported: reply `code FF FF CRC` (p.32).

---

## 5. Configuration

### 5.1 Menu ranges (Ma / Hold Ma / MStep etc.)

| Parameter | 42D (NEMA 17) | 57D (NEMA 23) | Source |
|---|---|---|---|
| Ma (working current) menu | 0, 200, 400, ..., 3000 mA (step 200); default **1600 mA** | 0, 400, 800, ..., **5200 mA** (step 400); default **3200 mA** | p.20 |
| Ma via serial 83H | 0 to 3000 mA (uint16) | 0 to 5200 mA (uint16) | p.36 |
| Hold Ma (holding current %) | 10% to 90% (step 10%), default 50% | same | p.20, 9BH p.37 |
| Hm_Ma (mechanical homing current) | 0, 200, ..., 3000 mA; default 400 mA | 0, 400, ..., 5200 mA; default 800 mA | p.23 |
| MStep | 1, 2, 4, 8, 16, 32, 64, 128, 256 (menu); any 1..256 via serial; default 16 | same | p.20, p.37 |
| CanRate | 125k, 250k, 500k (default), 1M | same | p.21 |
| CanID | 01 to 16 (menu); up to 2047 via serial | same | p.22 |
| Heartbeat | 0 = off (default) | same | p.44 |

- The manual notes "Not recommended that users directly set the maximum current as the operating current" (p.36).
- Operating current uncertainty: the menu text for 57D says "0,400,800...5200"; the 83H serial command accepts any value.

### 5.2 Configuration commands (write-only; reply `code status`)

Table layout: `B1 = code`; reply `B1 = code`, `B2 = status`. "Status 1 = success" unless noted.

| Code | Function | Data bytes (B2..) | Values / defaults | Reply status | Source |
|---|---|---|---|---|---|
| 80H | Calibrate encoder | `00` | Motor must be **unloaded** (p.35). Closed-loop only. | 0 calibrating, 1 OK, 2 fail | p.35 |
| 82H | Working mode | mode | See section 2. Default 02 (CR_vFOC) | 1 OK, 0 fail | p.35 |
| 83H | Working current | `I_hi, I_lo` (mA, uint16 BE) [saved] | 42D/28D/35D max 3000; 57D max 5200 | 0 fail, 1 saved, 2 set-not-saved | p.36 |
| 83H (no save) | Working current, not saved | `I_hi, I_lo, 00` (DLC 5) | Changes current during operation, not persisted (V1.0.7, p.1) | 2 = set, not saved | p.36 |
| 9BH | Hold current % | `ratio` 00..08 | 00 = 10% ... 08 = 90%; default 50% (ratio 04). Only OPEN/CLOSE modes | 1 OK, 0 fail | p.37 |
| 84H | Subdivision | `n` (uint8) | 1..256 (see Uncertainties on encoding 256); default 16. Powers of 2 recommended | 1 OK, 0 fail | p.37 |
| 85H | EN pin active level | `00` L, `01` H, `02` Hold (always on) | Default L (00). In SR modes, F3H controls enable (p.71) | 1 OK, 0 fail | p.38 |
| 86H | Pulse direction (pulse interface only) | `00` CW, `01` CCW | Not used for CAN motion; direction comes from the motion command (p.38) | 1 OK, 0 fail | p.38 |
| 87H | Auto screen-off | `00` disable, `01` enable | | 1 OK, 0 fail | p.39 |
| 88H | Overcurrent (stall) protection | `00` disable (default), `01` enable | | 1 OK, 0 fail | p.48 |
| 89H | MPlyer (internal 256 interpolation) | `00` disable, `01` enable (default) | | 1 OK, 0 fail | p.39 |
| 8AH | CAN bit rate | `00` 125k, `01` 250k, `02` 500k (default), `03` 1M | | 1 OK, 0 fail | p.40 |
| 8BH | Slave CAN ID | `id_hi, id_lo` (uint16 BE) | 0x00 is broadcast; default 0x01; 0x001..0x7FF | 1 OK, 0 fail | p.40 |
| 8CH | Response mode | `XX, YY` (see section 1.4) | Defaults XX=01, YY=01 | 1 OK, 0 fail | p.41 |
| 8DH | Group CAN ID | `id_hi, id_lo` | 0x01..0x7FF | 1 OK, 0 fail | p.43 |
| 8FH | Key lock | `00`/`01` (both labelled "Key lock" in manual) | Typo in manual; probably 00 = unlock | 1 OK, 0 fail | p.42 |
| 0FH | No-verification mode | `01` | **Test only, not saved.** The driver then executes frames without checking CRC. Enabled at every power-on until changed | 1 OK, 0 fail | p.45 |
| 98H | Heartbeat timeout | `t` (uint32 BE, ms) | 0 = off (default). If no command received within t, motor emergency-stops | 1 OK, 0 fail | p.44 |
| 95H | Position reached threshold | `en` (00 off, 01 on), `thr` (uint16 BE) | Default en=01, thr=200 | 1 OK, 0 fail | p.44 |
| 9DH | Position deviation (over-tolerance) protection | `en` (00 off default, 01 on), `Tim` (uint16 BE, unit ~15 ms), `Err` (uint16 BE) | Example `9D 01 00 14 36 B0`: 20*15 ms window, 14000 counts (= 180 deg per manual) | 1 OK, 0 fail | p.49 |
| 90H | Homing parameters | `homeTrig` (0 low / 1 high), `homeDir` (0 CW / 1 CCW), `homeSpeed` (uint16 BE, RPM 0..3000), `EndLimit` (0/1), `hm_mode` (0 origin switch, 1 mechanical limit, 2 single-lap) | Example `90 00 00 00 64 00 00 F5` = 100 RPM origin-switch homing | 1 OK, 0 fail | p.57 |
| 91H | Execute zeroing / homing | `goZeroMode` (00 origin homing [default if omitted], 01 coordinate zeroing) | See section 7 | 0 fail, 1 starting, 2 complete | p.60 |
| 92H | Set zero point (current position = 0) | none | Use as zero reference for FE/F4/F5 (p.82-92) | 1 OK, 0 fail | p.59 |
| 94H | Mechanical homing offset and current | `Hm_offset` (int32 BE, encoder counts; default 0x2000 = 180 deg), `Hm_ma` (uint16 BE, mA) | Example `94 00 00 20 00 02 58 0F` = offset 0x2000, 600 mA | 1 OK, 0 fail | p.58 |
| 9AH | Single-turn zero at power-on | `mode` (0 disable [default], 1 DirMode, 2 NearMode), `enable` (0 clear zero, 1 set zero point, 2 keep zero point), `speed` (0 slow..4 fast), `dir` (0 CW, 1 CCW) | Example `9A 02 01 02 00 A0` = NearMode, set zero, speed 2. Manual says this makes the motor move to the stored zero at **every power-on** when mode != 0 | 1 OK, 0 fail | p.59 |
| 9EH | Limit port remap (bus only) | `00` off (default), `01` on | When on: En pin = left limit, Dir pin = right limit (COM must be high) | 1 OK, 0 fail | p.56 |
| 9FH | IN_1 port direction (28/35/42D only) | `00` input (default), `01` output | | 1 OK, 0 fail | p.52 |
| 99H | Pulse frequency division on OUT_2 (57D) | `divLevel` (0 low, 1 high), `divPeriod` (uint32 BE) | divPeriod < 100 disables; 0 disables | 1 OK, 0 fail | p.54 |
| FFH | Automatic start at power-on (speed mode) | `C8` enable, `CA` disable | Must first run an F6 speed command | 0 fail, 1 start setting, 2 setup complete | p.75 |
| 4AH | Multi-motor sync flag | `00` off (default), `01` on | | 1 OK, 0 fail | p.96 |
| 4BH | Sync execute (send to broadcast 00) | none | Motors start buffered motion. Repeat every ~1 ms if needed (p.97) | none | p.97 |
| 96H | Vfoc PID (Kp, Ki; Kd, Kv) | `00` Kp,Ki (uint16 BE 0..1024) / `01` Kd,Kv | Defaults Kp 0xDC, Ki 0x64, Kd 0x10E, Kv 0x140 | 1 OK, 0 fail | p.46-47 |
| 97H | CLOSE-mode PID | same as 96H | Defaults Kp 0xC8, Ki 0x50, Kd 0xFA, Kv 0x12C | 1 OK, 0 fail | p.47 |
| 3FH | Restore factory defaults | none | Driver reboots; no recalibration needed (p.51) | 1 OK, 0 fail | p.51 |
| 41H | Reset and restart motor (no param change) | none | | 1 OK, 0 fail | p.51 |
| 42H | Read/write user ID | write: `ID` (uint32 BE); read: none | | 1 OK, 0 fail / ID | p.34 |

Other notes on this table:

- Items 96H/97H: manual warns "users are advised against adjusting the PID parameters themselves" (p.46).
- Whether a configuration write is persisted to flash is only stated for 83H (save vs not-save) and 0FH (not saved). For the others, the manual is silent. Uncertain.

### 5.3 Protection and EN relationships

- 0FH and 8CH mention "not saved" or "persistence not stated" respectively.
- EN pin behaviour (85H) is overridden in SR mode by F3H (p.71). The manual does not say whether 85H matters in SR mode at all.

---

## 6. Encoder (MT6816)

- Sensor: MT6816, 14-bit magnetic encoder (p.9). Resolution: 16384 counts per revolution; 0x4000 = 360 deg (p.14). Single-turn range is stated as `0~0x4000` (p.26, p.28) and `0~0x3FFF` (p.26 "value", same page). This is an off-by-one in the manual.
- **Multi-turn retention:** 31H "is used to read the motor rotation range recorded by the encoder **after power-on**" (p.27). This indicates the cumulative count is relative to power-up (reset at power-on). The manual does not say explicitly. Inferred, see Uncertainties.
- Single-turn zero can be stored across power-ups with 9AH (`enable=1` sets the zero point, `enable=2` keeps it). The manual says "mode != 0 means the motor returns to zero at every power-on" (p.22, p.59). This is the only documented mechanism for a stable reference across power cycles.
- Absolute reference for FE/F4/F5: defined by 91H (origin homing) or 92H (set zero), not by the encoder alone. If neither is run after power-up, the power-on position is the reference (p.82, p.92).

### 6.1 Calibration (80H)

- Purpose: "Calibrate encoder" (p.35), same as menu "Cal". Must be run:
  - before first use / after first installation on the motor (p.44, p.100 "driver board is first installed on the motor, or after motor wiring sequence is changed, the motor needs to be recalibrated" p.103 item 5).
  - when the display shows "Not Cal" (p.104).
- Preconditions: motor **unloaded** (p.35, p.103 item 4). Closed-loop only (p.20 "CAL: calibrated in closed-loop mode; ineffective in open-loop"). Recommend calibrating before mounting on the arm.
- Status: 0 in progress, 1 success, 2 fail (p.35). Calibration status readable via 40H (p.33).
- Restore factory (3FH) does **not** require recalibration (p.51).

---

## 7. Homing and zeroing (summary)

| Method | How | Relevant commands | Source |
|---|---|---|---|
| Origin switch homing | Motor moves at homeSpeed in homeDir until the switch edge (homeTrig), marks zero | 90H, 91H (mode 0) | p.55, p.61 |
| Mechanical limit homing | Motor pushes to a hard stop at hm_ma current, backs off by Hm_offset, marks zero | 90H (hm_mode=1), 94H, 91H | p.55, p.62 |
| Single-lap zeroing | Motor moves to a stored single-turn zero (9AH) in the chosen direction | 9AH mode=1 or 2, then power-on or 91H | p.55, p.63 |
| Coordinate zeroing | Motor moves to the already-known zero point at 90H speed. Motor must be enabled | 91H goZeroMode=01 | p.64 |
| Set zero here | Current position becomes 0 without motion | 92H | p.59 |

- 91H reply: `0` failed, `1` starting, `2` complete (p.60).
- 3BH gives progress (0 going, 1 success, 2 fail) (p.30).
- F1H status code 5 = homing (p.70, SR mode only).
- Limit function must be re-initialised with 91H after changing 90H EndLimit or after first use (p.12 section 1.8, p.57 note 1).

---

## 8. Limits, end-of-travel, stall protection

### 8.1 Speed and position ranges

| Quantity | Min | Max | Units | Source |
|---|---|---|---|---|
| Speed (F6/FD/FE/F4/F5) | 0 | 3000 RPM (also clamped to the mode max: SR_OPEN 400, SR_CLOSE 1500, SR_vFOC 3000) | RPM | p.68, p.72 |
| Homing speed (90H) | 0 | 3000 RPM | RPM | p.57 |
| acc | 0 | 255 (0 = no ramp) | see 3.1 | p.69 |
| FD relpulses | 0 | 0xFFFFFF = 16,777,215 pulses unsigned (direction from dir bit) | microsteps | p.78 |
| FE absPulses | -8,388,607 | +8,388,607 | microsteps | p.82 |
| F4 relAxis | -8,388,607 | +8,388,607 | encoder counts (16384/rev) | p.86 |
| F5 absAxis | -8,388,607 | +8,388,607 | encoder counts (16384/rev) | p.90 |
| Current (83H) | 0 | 3000 mA (42D/28D/35D), 5200 mA (57D) | mA | p.36 |
| Heartbeat (98H) | 0 (off) | uint32 ms | ms | p.44 |
| Speed-mode run time (F6 timed) | 0 | 0xFFFFFF x 10 ms (about 46.6 h) | | p.73 |

### 8.2 End of travel (limit switches)

- Enable: `EndLimit` in 90H (or menu "EndLimit", p.23). Must be reset with 91H after first use or change of parameters (p.12, p.23).
- Ports: default IN_1 = left (or origin) and IN_2 = right (57D only). Remapped (9EH, bus mode only): En = left, Dir = right (p.12, p.56).
- Behaviour:
  - "After the left limit switch level is triggered, the motor will no longer move to the left" (p.12). Symmetric for right (p.12).
  - Frames that run into the limit complete with status 3 "end limit stopped" (FD/FE/F4/F5 reply, p.79, p.83, p.87, p.91).
  - "Limit function is invalid in pulse control mode" (p.66).
- Recovery: the manual does not give a dedicated "clear limit" command. The motor is only blocked in the triggered direction, so a move in the opposite direction should work. Inferred, not stated.

### 8.3 Stall protection

- Two independent modes (p.48):
  1. **Overcurrent / locked-rotor:** 88H enable. Triggers when overcurrent is detected.
  2. **Position out-of-tolerance:** 9DH. Triggers when the position error exceeds `Err` counts within `Tim` x 15 ms.
- On trigger: the motor is unlocked and the shaft released to avoid damage (p.48). "If the stall protection option is enabled, the drive board will automatically shut down the driver upon a stall" (p.50). OLED shows "Wrong Protect!" (overcurrent, p.48) or "Wrong2" (position error, p.48).
- Clearing (p.48, p.50, p.49):
  1. Press Enter on the device.
  2. CAN command 3DH (status 1 = released, 0 = failed).
  3. Loosen the motor shaft (manual says the stall state is released by "simply loosen the motor shaft").
- Important: the protection shuts the driver down, so the next motion frame will not hold position until the motor is re-enabled with F3 (p.71). Inferred, not stated.
- En pin can disable stall protection (version note V1.0.6 item 4, p.1). Relevant only in pulse mode.
- Example in p.49: `9D 01 00 14 36 B0` = enable, 300 ms window, 14000 counts (180 deg). Manual: "Errors = 28000 means the motor misaligned by 360 degrees" (p.49). Units of Err are not consistent with 16384/rev. See Uncertainties.

### 8.4 Heartbeat watchdog

- 98H sets a timeout in ms. If no command is received within it, the motor emergency-stops (p.44).
- Default off. Version note V1.0.9 "increase the heart rate protection time" (p.2) with no value given.

---

## 9. Streaming setpoints (50-100 Hz, three motors): what the manual supports

### 9.1 Timing facts in the manual

| Item | Value | Source |
|---|---|---|
| Torque loop rate | 20 kHz | p.9 |
| Speed loop rate | 10 kHz | p.9 |
| Position loop rate | 10 kHz | p.9 |
| CAN bit rate | 125k/250k/500k/1M, default 500k | p.9, p.40 |
| Max command rate | Not specified | none |
| Response latency | Not specified | none |
| Multi-motor sync resend interval | About 1 ms (sync exec frame, if needed) | p.97 |
| Automatic periodic read minimum interval | Not specified | p.31 |

### 9.2 Addressing options for multi-motor

| Method | Frame ID | Responses | Use | Source |
|---|---|---|---|---|
| Individual slave ID | 0x01..0x7FF | Yes, per 8CH | Per-motor feedback and status | p.25, p.40 |
| Broadcast | 0x00 | **None** | Same command to all drivers (e.g. 12.1: all relative 3200 pulses) | p.25, p.95 |
| Group | Group ID (8DH) | **None** | Same command to a subset (e.g. 0x50 for motors 1-3) | p.43, p.95 |
| Synchronous flag | Per-motor IDs, then 4BH on broadcast | Status code 5 for buffered frames | Different commands, same instant (p.96-98) | p.96-98 |

- The manual states: when a command is sent to broadcast or group ID, "the slave device will not respond" (p.25, p.26, p.43).
- Feedback must therefore be obtained per motor from its own ID (or by F1H/31H reads).

### 9.3 Recommended command for smooth streamed motion

- **F5H (absolute coordinate, real-time update)** is the only motion command the manual explicitly says supports changing target and speed while a previous move is still running (p.90, p.94).
- Frame: `F5 | speed | acc | absAxis (int24, 16384 counts/rev) | CRC`, DLC 8.
- Choose `acc` from the table in 3.1: acc = 236 gives 1000 RPM/s (1 RPM per ms). Use `acc = 0` only if an instantaneous speed change is acceptable. The ramp is linear in 1 RPM steps (section 3.1). Note: with streamed updates the drive ramps toward the most recent target, so the ramp rate limits how closely the motor tracks a fast-changing setpoint.
- Setup per motor (on boot):
  1. `82 05` (SR_vFOC), once, to the motor's own ID.
  2. `F3 01` (enable). Required, since En is not used in SR modes (p.71).
  3. Zero reference: `92` (set current as zero) or `91 00` (origin homing) for a known reference. Without it, absolute coordinates are referenced to the power-on position (p.92).
  4. `8C 00 00` (XX=0, YY=0): stop replies to each frame. Then poll `F1H` or `31H` at a lower rate for feedback. Alternatively `8C 01 00` (ack only). Setting YY=01 adds a completion frame per move, which at 50-100 Hz streaming just adds traffic.
  5. Optional heartbeat `98 <ms>`: default off. The manual gives no recommended value, so any value must be chosen by the designer; a value comfortably above the 10-20 ms frame period is the obvious starting point.
- Bus load (my estimate, not from the manual): 3 motors x 100 Hz x one 8-byte standard frame (about 130 bits incl. overhead) = about 39 kbit/s, roughly 8% of 500 kbit/s before replies.
- Do not use broadcast (ID 0) or group frames for feedback-dependent streaming. They produce no replies.

### 9.4 Things not to do

- Do not use F7 (emergency stop) above 1000 RPM (p.71). Use decel stop (acc != 0 with speed 0).
- Do not send speed 0 accidentally in a streamed frame: it is a stop (p.68, p.92).
- Do not enable `0FH` (no-verification) on the production unit (p.45).
- Do not enable `9AH` power-on return-to-zero unless the motion is safe at power-up (p.59).
- Do not enable `FFH` automatic power-on speed mode unless the motor should run at power-up (p.75).

---

## 10. Known gotchas stated in the manual

1. **Zero reference:** FE/F5 absolute moves need a zero first (91 or 92). Otherwise the power-on position is the reference (p.82, p.85, p.90, p.92).
2. **Enable:** in SR modes, the motor enable is controlled by F3 (p.71), not by the En pin. Coordinate zeroing "must be enabled" (p.64). The manual does not say explicitly whether a move without F3 is rejected.
3. **Limit reset:** after first enabling EndLimit or changing its parameters, run 91H once (p.12, p.23, p.57).
4. **Limits only in bus mode:** the limit function is invalid in pulse control mode (p.66).
5. **Pulses per rev depend on MStep:** 200 * MStep per rev. Changing MStep changes the meaning of FD/FE pulses (p.14).
6. **Speed depends on MStep:** the speed field is referenced to 16 microsteps (p.68).
7. **Stop semantics:** acc = 0 is an immediate stop; not recommended above 1000 RPM (p.71, p.74, p.80, p.84, p.88, p.92).
8. **Broadcast/group:** no replies (p.25, p.26, p.43). Use individual IDs for feedback.
9. **Position completion may not be sent** if the 95H threshold is reached (p.79, p.83, p.87, p.91). The completion frame is not guaranteed when the threshold is enabled.
10. **Stall protection** shuts the driver down; clear with 3DH, Enter, or loosening the shaft (p.48, p.50).
11. **Calibration:** motor must be unloaded (p.35, p.103).
12. **8CH response** changes what the driver sends back. Default is verbose (p.41).
13. **Reads may depend on 8CH** (not stated).
14. **Synchronous mode:** the sync execute frame may need to be repeated at ~1 ms intervals (p.97).
15. **Motion frames during homing:** the manual does not contain an explicit "do not send during homing" rule. Status 5 = homing is visible in F1H (p.70). Treat as "do not send position commands until 3BH reports success" (inferred).
16. **Power-on behaviour:** 9AH mode != 0 moves the motor to the stored zero at every power-on (p.59, p.22). FFH enables automatic speed-mode start at power-on (p.75). Both are off by default.
17. **Factory restore (3FH):** resets parameters; no recalibration needed (p.51). Hold "Next" before power-on for the physical key version (p.23, p.51).
18. **Type of DIP switch for CAN termination:** the text says "CAN 120 Ohm terminating resistor" is controlled by DIP SW1 pin 2 (p.19). The stand-alone wiring diagram says a terminating resistor is not required. The multi-machine wiring diagram (p.18) is only an image; its termination arrangement is not in the text. Check the figure before wiring three motors.
19. **Heartbeat:** default off (p.44). If enabled, a missing command triggers an emergency stop.

---

## 11. Uncertainties

Items the extracted text was unclear on, or where the manual contradicts itself. Each item is checked against the arithmetic where possible.

1. **Direction sign convention.**
   - Command `dir` bit: manual says 0/1 = CCW/CW (p.72), but the 0/1 definition is not given for FD or FE. Examples call `01` "forward" (p.72, p.78), and "reverse" for `81`.
   - 32H: CCW speed positive, CW negative (p.27).
   - 31H: CW gives `+0x4000`, CCW gives `-0x4000` (p.27, p.28). The "0x3FF0 CCW -> 0x7FF0" example (p.27) contradicts this. Also 5.1.1 says "CCW carry+1" (p.26).
   - Result: sign conventions for position, speed and command direction do not match each other. Determine empirically with a short move before using any sign-based logic.
2. **FE frame byte 2:** the table for 11.2.1 (p.82) shows only `speed`, while FD/F4/F5/F6 have `dir` in bit 7. The FE example `02 58` (600 RPM) has bit 7 = 0. Assume FE uses the same 12-bit speed field and bit 7 is not a direction; not confirmed.
3. **F4 negative example (p.86)** does not match its checksum (computed `0x0F` vs printed `0x09`) and contains an extra `00`. The F5 negative example (p.90) matches.
4. **8CH example (p.41)** `01 FD 02 80 02 00 00 FA 00 7C` has one more data byte than the FD layout. The CRC `7C` is also what `01 FD 02 80 02 00 FA 00` gives (the extra `00` adds 0 to the sum). Interpreted as FD 640 RPM, acc 2, 0xFA00 = 64000 = 20 rev at 16 microsteps.
5. **9AH DLC:** the layout (p.59) has 6 bytes including CRC but the DLC is listed as 5.
6. **39H uplink DLC:** listed as 4 (p.29) but the frame is 6 bytes (code + int32 + CRC).
7. **Speed vs MStep for 32 and 64:** p.68 states the speed is calibrated on 16/32/64 microsteps. The 8 and 128 examples fit `RPM = speed * 16 / MStep`, which would make 32 give half and 64 give quarter of the 16-step value. The text treats 16/32/64 as equal. Unresolved. Check on the bench at MStep 32/64 if these are used.
8. **Acceleration physical meaning:** the formula `(256 - acc) * 50 us per 1 RPM` is given explicitly (p.69) but the manual also claims "curved" acceleration (p.1, p.8). No jerk or S-curve description is given. Treat as linear, verify.
9. **Position completion threshold (95H):** "maximum value 65535 = 360 deg" (p.44) does not match 16384 counts/rev. The units of the threshold are unresolved.
10. **Position-deviation Err units (9DH):** p.49 says Err 28000 = 360 deg, which implies 77.8 units/deg, and 14000 = 180 deg is consistent with that. Neither matches the 16384 counts/rev scale or the 51200/360 scale of 39H. Unresolved.
11. **Angle error scale (39H):** 51200 = 360 deg is stated (p.29). The reason for 51200 (256 * 200) is an inference.
12. **Single-turn range:** 30H value range is given as both `0~0x3FFF` and "range 0~0x4000" (p.26, p.28).
13. **Multi-turn retention after power-off:** 31H says "recorded after power-on" (p.27). Whether the cumulative count is restored from flash at power-up is not stated.
14. **Subdivision 256 encoding (84H):** the field is `uint8` but the range is 1..256. How 256 is encoded (0 or 0xFF) is not stated.
15. **Key lock (8FH):** both enable values are labelled "Key lock" (p.42). Likely a typo. Unresolved.
16. **Motion commands without enable:** whether FD/FE/F4/F5/F6 reject or ignore motion when F3 = 0 is not stated.
17. **Command queuing** for FD/FE/F4/F6: not stated (section 3.9).
18. **Persistence of configuration writes** (other than 83H and 0FH): not stated. Likely saved, but the manual does not say.
19. **8CH persistence and effect on reads:** not stated whether the setting survives power cycles or whether it affects reads such as 31H.
20. **Mode change timing (82H):** not stated whether it takes effect immediately or needs a reboot.
21. **CAN bit rate change (8AH) and slave ID change (8BH/8DH) timing:** not stated whether they take effect immediately or after reset.
22. **33H pulse count meaning:** commanded vs encoder pulses is not stated.
23. **FD/FE/F4 real-time update:** only F5 is documented for real-time updates (p.90, p.94). Whether the other position commands accept an overriding frame is not stated.
24. **Automatic periodic read (01H) minimum period** and interaction with 8CH: not stated.
25. **"F5 then F4 interaction" and "do not send during homing":** the manual has no such statements; they are not in the text. Do not rely on them without bench testing.
26. **Coordinate source for F4/F5 at power-up:** whether 92H persists across power cycles is not explicit. 9AH (p.59) keeps the single-turn zero; the multi-turn coordinate origin is not described.
27. **Heartbeat recommended value:** none given (p.44).
28. **Calibration and 9AH zero retention:** the manual says 9AH `enable=2` keeps the zero point, implying flash storage, but does not say so explicitly.
29. **Sync execute and latency:** the manual does not give end-to-end latency for any command, nor a maximum sustainable command rate.
30. **Speed-mode runtime unit (F6 timed):** 10 ms (p.73). Confirmed in text, no conflict.
31. **Limit recovery:** no dedicated command documented. Behaviour when already at a limit and commanded further into it is only implied.
32. **Stall recovery:** the manual says the driver shuts down on stall. Whether a subsequent F3 re-enable is needed (inferred yes) is not explicitly stated.
33. **Hm_offset sign:** 94H offset is int32 in the layout table but described only with positive examples (0x2000, 0x4000). Negative offsets not discussed.
34. **Dir in FD/FE with pulses 0:** a zero-pulse move with nonzero speed is not defined (the stop uses speed 0 as well).
35. **Manual version consistency:** the manual is V1.0.9 for firmware V1.0.9, and host-software compatibility table (p.105) lists 1.0.9 host with firmware 1.0.9. The firmware must be checked with 40H before relying on any V1.0.9 behaviour.
