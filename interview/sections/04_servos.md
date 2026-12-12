# Wrist: ST3215 serial bus servos and the servo board firmware (J4–J6)

This section covers the three wrist joints: what a "smart" serial bus servo is, the wire and the packets, the driver that was written for it (`firmware_servos/src/sts.cpp`), the moves and the stream mode on the servo side, the zero / sign / limit conventions, the tuning of the servo's internal gain (Kp 64 / 96), and why the wrist currently lives on its own board. The stepper joints J1–J3 (CAN, Makerbase drivers, AS5600 encoders) are covered in the Steppers / Encoders sections; the PC side of stream mode (trajectory generation at 50 Hz, the web app) in the Web app / Motion section; the carrier board and the wiring in the Electronics section.

Tags used below: **[measured]** = observed on the real arm and written down in the repo; **[implemented, not verified]** = in the code but not checked on the arm; **[theory]** = general background, not specific to this project.

## 1. The wrist at a glance

```text
 PC (Linux, tools/ or webapp/)
   |  USB  /dev/serial/by-id/usb-Silicon_Labs_CP2102_...  115200 baud, text lines
   v
 Waveshare "Servo Driver with ESP32"  (its own ESP32, firmware_servos/)
   |  UART2: GPIO18 = RX, GPIO19 = TX, 1 000 000 baud, 8N1
   |  on-board half-duplex circuit (no direction GPIO in the firmware)
   v
 one DATA wire + 12 V + GND, daisy chain
   +--> ST3215 ID 4 = J4  forearm roll  (rotation du poignet)
   +--> ST3215 ID 6 = J5  wrist pitch   (inclinaison du poignet)
   +--> ST3215 ID 5 = J6  tool roll     (rotation du porte-outil)
```

| Axis | Servo ID | Role | Zero (raw) | Limits in force | Firmware sign | Model sign (`tools/cinematique.py:53`) |
|---|---|---|---|---|---|---|
| J4 | 4 | forearm roll | 2048 (recentred) | −180 / +180 | +1 | −1 (confirmed by Jibs 2026-11-25) |
| J5 | 6 | wrist pitch | 2048 (recentred) | −90.36 / +91.86 | +1 | −1 (observed by Jibs 2026-11-24) |
| J6 | 5 | tool roll | 2048 (recentred) | −180 / +180 | +1 | −1 ("on trial" since 2026-11-24) |

Sources: `firmware_servos/include/config.h:30-34`, `GUIDE_UTILISATION.md:240-242`, `tools/cinematique.py:53`.

::: numbers
**Key numbers.**

- 4096 steps per turn: 1 step = 360/4096 = **0.0879°**, 1° = **11.378 steps**.
- Servo bus: **1 Mbit/s**, 8N1, so **10 µs per byte**. PC link: **115200 baud**.
- Move speed `MVT_VITESSE` = **400 steps/s ≈ 35.2°/s**; hold speed 200 steps/s ≈ 17.6°/s; acceleration code 20 ≈ **2000 steps/s² ≈ 176°/s²** (unit derived, not confirmed).
- Usable raw range **20 … 4075** (guard of 20 steps on each side of the 4095→0 seam): **±178°** around a zero of 2048.
- Stream mode: 20 ms cycle (50 Hz), playback delay 100 ms, target 60 ms ahead, tracking gain 6 /s. Servo board cycle time **2 ms** [measured].
- Kp (servo register 21): factory **32**; now **J4 32, J5 64, J6 96** [measured result: wrist stops per pass 8–14 / 25–30 → 0–6 / 0–3].
- ST3215 (12 V variant): stall **30 kg·cm ≈ 2.9 N·m**, stall current **2.7 A**, 26 CHF each (`BOM.md:13`).
:::

## 2. What a smart serial bus servo is

### 2.1 Inside the box

::: theory
**Background.** A hobby servo is a DC motor, a gear train, a potentiometer on the output and a small analog or digital controller that compares the pot voltage to the width of a 1–2 ms pulse repeated at 50 Hz. It has one input and no output: the master never knows where the servo actually is.

A *serial bus servo* (Feetech STS / SCS, Dynamixel, Waveshare ST) keeps the motor + gearbox + driver, but:

- the potentiometer is replaced by a **contactless magnetic encoder** on the output shaft (12 bits on the ST3215, so 4096 counts per turn, absolute within one turn);
- the controller is a microcontroller running a **position PID loop** (and in other modes a speed loop) and a **trajectory generator** (speed cap and acceleration ramp);
- the command interface is a **digital, addressed, half-duplex serial bus**: each servo has an ID, all servos share one data wire, and the master reads and writes a **control table** (a register map) in each servo;
- the servo **reports back**: position, speed, load, supply voltage, temperature, a "moving" flag, an error/status byte.
:::

The ST3215 in this arm is the 12 V, 30 kg·cm variant (`software/research/st3215.md:142-144`, `electronics/WIRING.md:294`). At first contact the three servos reported model number **777**, mode 0 (position), angle limits 0 to 4095 (none set), torque off, 12.1–12.2 V, 32–35 °C (`LLM_HANDOFF_firmware/FIRMWARE_PLAN.md:453`) [measured].

### 2.2 The control table: EEPROM area vs RAM area

The register map has two halves (`software/research/st3215.md:16-52`):

- **EEPROM area** (*mémoire du servo*, called "EPROM" in Feetech docs), addresses 0 to ~39: configuration that survives a power cut. ID (5), baud index (6), return delay (7), response level (8), angle limits (9–12), temperature/voltage limits (13–15), max torque (16), **position Kp/Kd/Ki (21/22/23)**, dead zones (26/27), protection current (28), **position offset (31)**, operating mode (33).
- **RAM area** (SRAM), addresses 40 and up: run-time values, lost at power-off. **Torque enable (40)**, **acceleration (41)**, **goal position (42–43)**, goal time (44–45), **goal speed (46–47)**, torque limit (48–49), **lock (55)**, and the read-only feedback block **present position (56–57), speed (58–59), load (60–61), voltage (62), temperature (63), moving flag (66), current (69–70)**.

The **lock register (55)** protects the EEPROM area: write 0 to unlock, write the EEPROM value, write 1 to lock again. That is exactly what `stsEcrireKp()` does (`firmware_servos/src/sts.cpp:174-180`).

The registers this firmware actually touches:

| Reg | Name | Area | Used in the code | Where |
|---|---|---|---|---|
| 21 | position Kp | EEPROM | read / written by `kp` | `sts.cpp:166-180` |
| 31 | position offset | EEPROM | read after `centre` | `sts.cpp:155-162` |
| 33 | mode | EEPROM | read in `diag` (must be 0) | `sts.cpp:13,111` |
| 40 | torque enable | RAM | 0 free / 1 hold / **128 = "set middle"** | `sts.cpp:142-153` |
| 41–47 | acc, goal pos, goal time, goal speed | RAM | one 7-byte write per command | `sts.cpp:133-140` |
| 55 | EEPROM lock | RAM | unlock/relock around Kp | `sts.cpp:167-179` |
| 56–66 | feedback block | RAM | 11-byte read (state), 6-byte read (stream), 2-byte read (position) | `sts.cpp:93-131` |

Not used by this firmware: ID / baud writes, angle-limit registers 9–12, dead zones, torque limit, current, SYNC instructions. The October design (`software/_archive_conception_2026-10/MOTION_CONTROL.md:115-139`) planned to set the angle limits 9–12 as a hardware-side guard and to store the joint zero in the offset register; the implementation chose otherwise (sections 6 and 7 below). That difference between design and build is a good interview point.

### 2.3 IDs, and why J5 is ID 6 and J6 is ID 5

Every servo on the bus needs a unique ID (factory default is 1; `bringup/06_servos_lecture/include/config.h:25`). The three servos **already had IDs 4, 5 and 6** when they were first scanned (`FIRMWARE_PLAN.md:453`); who set them, and when, is not documented in the repo. Instead of rewriting IDs (an EEPROM write that, with several servos on one wire, needs the servos plugged one at a time or careful broadcast use), the firmware keeps a **mapping table** axis → ID (`config.h:22-35`).

The first version of that table assumed J5 = ID 5, J6 = ID 6. Jibs jogged the axes and saw that the wrist **pitch** answered to servo 6 and the **tool roll** to servo 5: the table was swapped on 2026-11-18 (`config.h:31-34`, `FIRMWARE_PLAN.md:457-463`). Everything written about "J5" and "J6" before that correction in the plan actually concerns the other servo (`FIRMWARE_PLAN.md:468`).

::: pitfall
**Mistake / lesson learned.** The ID order follows how the servos were numbered and cabled, not the kinematic chain. A mapping table is the cheap fix, but it must be verified physically (jog one axis, watch which joint moves) before any zero or limit is taught: zeros and limits taught under the wrong mapping belong to the wrong joint.
:::

### 2.4 Torque enable, goal position / speed / acceleration

- **Torque enable (40)**: 0 = free (the shaft turns by hand), 1 = holding. ST3215s **start free at power-up**, unlike the Makerbase stepper drivers that lock by themselves. Writing a goal position also enables torque (`sts.h:26-27`, comment).
- **Goal position (42–43)**: 0…4095 in position mode.
- **Goal speed (46–47)**: in steps/s; it is the **cruise speed cap** of the servo's internal profile. "50 steps/s ≈ 0.732 rpm" (Waveshare wiki via `st3215.md:43`). The firmware never sends speed 0, because 0 can mean "no limit" (`sts.cpp:135-136`).
- **Acceleration (41)**: one byte, 0 = maximum; about 100 steps/s² per unit according to a third-party table, **not confirmed** (`st3215.md:40`, `config.h:68-71`).
- **Goal time (44–45)**: always written 0 (semantics unconfirmed).

The firmware writes all of these in **one 7-byte WRITE starting at register 41**: `acc, posL, posH, 0, 0, speedL, speedH` (`sts.cpp:137-139`). That is the same layout as the Feetech SDK's `WritePosEx` (`st3215.md:95`), so one packet sets the whole move.

### 2.5 Feedback and protection

The feedback block 56–66 gives position (12 bits, masked with `0x0FFF`), speed and load (both sign-magnitude, see 5.3), voltage in 0.1 V, temperature in °C and a moving flag (`sts.cpp:93-107`). The servo also protects itself (`st3215.md:55`): overload above ~80 % of stall for 2 s, over-current, over/under-voltage, over-temperature above 70 °C, each cutting or limiting torque until a new command. These come back as bits in the **error/status byte** of every reply. The firmware checks that byte only in `diag` (`main.cpp:74-77`); the stream-mode read (`stsLireMouvement`) discards it (`sts.cpp:123-131`). In stream mode a protection trip would only be seen indirectly, as a tracking error above 5° (section 10).

## 3. The physical layer

### 3.1 Half-duplex TTL on one wire

::: theory
**Background.** A full-duplex UART has two wires (TX and RX). A bus servo has **one data wire** shared by the master and all servos (plus +V and GND on the same 3-pin cable). Only one device may drive it at a time:

1. the master drives the line and sends a request;
2. the master **releases** the line (its driver goes high-impedance or is gated off);
3. the addressed servo waits its *return delay*, drives the line and sends a status packet;
4. the servo releases the line.

Two things make this work: a **direction switch** between the MCU's separate TX/RX pins and the single wire, and **addressing**, so that only one servo ever answers. Typical direction circuits: a pair of tri-state buffers (74HC125/126 style) switched by a direction GPIO, or an "automatic" circuit (open-drain/diode or transistor) that needs no GPIO. With some circuits the master hears its own transmission (echo) on its RX pin.
:::

On the Waveshare "Servo Driver with ESP32", the servo bus is on **GPIO18 (RX) / GPIO19 (TX)** at **1 000 000 baud** (`config.h:8-10`). These pins came from the Waveshare manual for a related product and were confirmed by the read-only bring-up program (`bringup/06_servos_lecture/include/config.h:16-23`, `FIRMWARE_PLAN.md:452`) [measured].

What the repo tells us about the direction switching:

- the firmware **never toggles a direction pin**: `stsDemarrer()` only calls `Serial2.begin(1000000, SERIAL_8N1, 18, 19)` (`sts.cpp:20`). So the switching is done **in hardware on the board**, automatically;
- the bring-up program was written to detect an echo of its own request, and the result was **"no echo of our requests on the wire"** (`FIRMWARE_PLAN.md:452`) [measured];
- the exact circuit of the board is **not documented in the repo** (the research note lists "half-duplex/auto-direction handling … not stated", `st3215.md:207`). Jibs should look at the Waveshare schematic before the interview.

The driver is still written to survive an echo: after a valid frame is found, a frame that is byte-for-byte identical to the request is skipped (`sts.cpp:56-57`). And it calls `bus.flush()` after writing (`sts.cpp:44`), which on the ESP32 Arduino core waits until the last byte has left the UART, before it starts listening.

### 3.2 Daisy chain and power

Each ST3215 has two identical 3-pin connectors, so the bus is a chain: board → J4 → J5 → J6 (`WIRING.md:146`). The same cable carries 12 V and the return current of the motors, which is why the wiring plan puts a 1000 µF / 35 V low-ESR capacitor at the servo board and routes the servo ground to the star point with 1.5 mm² wire (`WIRING.md:80-81`, `WIRING.md:362`). Three ST3215 stalled together draw 3 × 2.7 = 8.1 A, more than the 7.5 A fuse that was planned on the 12 V rail (`WIRING.md:331-336`); as built, those inline fuses are not fitted and the only protection is the current limit of the power supply (`WIRING.md:398`).

The diag accepts **10.0 to 12.8 V** on each servo (`config.h:52-53`), warns at 55 °C and errors at 65 °C (`config.h:54-55`), below the servo's own 70 °C cutoff.

### 3.3 Bit time and byte time

At 1 Mbit/s with 8N1 framing (1 start + 8 data + 1 stop), one byte is 10 bits = **10 µs**. Packet lengths in bytes therefore convert directly into tens of microseconds.

## 4. The packet protocol

### 4.1 Frame format

```text
request:  FF FF | ID | LEN | INSTR | P1 ... Pn | CHK      LEN = n + 2
reply:    FF FF | ID | LEN | ERROR | D1 ... Dm | CHK      LEN = m + 2
CHK = ~(ID + LEN + INSTR + P1 + ... + Pn)  & 0xFF        (one's complement of the 8-bit sum)
multi-byte values: low byte first (little-endian)
```

`sts.cpp:4-6` states this in a comment and builds it in `echanger()` (`sts.cpp:31-40`). `LEN` counts what follows it: the instruction (or error) byte, the parameters, and the checksum, so `n + 2`.

### 4.2 Deriving the checksum

The checksum is the bitwise NOT of the low 8 bits of the sum of every byte from ID to the last parameter. The receiver recomputes it and drops the frame if it differs. It detects any single-byte error and most random corruption, but it is weak against two errors that cancel out in the sum (it is not a CRC). The headers `FF FF` are not included.

Worked example 1, the manual's PING reply `FF FF 01 02 00 FC` (`st3215.md:88`): sum = 0x01 + 0x02 + 0x00 = 0x03, NOT = 0xFC. Correct.

Worked example 2, the frame this firmware sends to move J5 (servo ID 6) to raw 2048 at 400 steps/s with acceleration 20, i.e. `stsAllerA(6, 2048, 400, 20)`:

```text
params = 29 | 14 | 00 08 | 00 00 | 90 01
         reg41 acc  pos=0x0800  time=0  speed=0x0190=400
LEN = 8 params + 2 = 0x0A, INSTR = 03 (WRITE)
sum = 06+0A+03+29+14+00+08+00+00+90+01 = 0xE9 (233)
CHK = ~0xE9 = 0x16
frame: FF FF 06 0A 03 29 14 00 08 00 00 90 01 16   (14 bytes = 140 µs)
```

Worked example 3, the stream-mode read of J4 (6 bytes from register 56): `FF FF 04 04 02 38 06 B7` (8 bytes); sum 0x48, NOT 0xB7. The reply is `FF FF 04 08 ERR p p v v l l CHK` = 12 bytes.

(These were computed with a small script, not captured on the wire.)

### 4.3 Instructions

| Code | Name | Reply | Used here? |
|---|---|---|---|
| 0x01 | PING | status, no data | yes (`stsPing`, bring-up scan) |
| 0x02 | READ addr, len | status + data | yes |
| 0x03 | WRITE addr, data… | status, no data | yes |
| 0x04 / 0x05 | REG WRITE / ACTION | buffered, then triggered (ACTION broadcast: no reply) | no |
| 0x06, 0x08, 0x0A | restore / reboot / reset | — | no |
| 0x82 | SYNC READ | each servo answers in turn | no |
| 0x83 | SYNC WRITE (to broadcast ID 0xFE) | **no reply** | no |

(`st3215.md:72-85`, `sts.cpp:8-10`.) Broadcast ID is 0xFE; broadcast instructions get no reply (except PING).

### 4.4 Status packets and the response level

Every reply carries the error byte in place of the instruction. Whether the servo replies to a WRITE depends on the *response status level* register 8 (1 = reply to everything, the default). This firmware **relies on the acknowledgement of every write**: `ecrire()` returns true only if an empty status packet comes back (`sts.cpp:80-81`). If someone ever set register 8 to 0, every write would look failed and stream mode would stop after 5 "unacknowledged order" errors (`config.h:129`).

### 4.5 Timing per transaction and what it means for the control rate

Per axis and per stream cycle, the firmware does one READ of 6 bytes and one WRITE of 7 bytes (`flux.cpp:173`, `flux.cpp:221`):

| Transaction | Bytes on the wire | Time at 10 µs/byte |
|---|---|---|
| READ request (pos, speed, load) | 8 | 80 µs |
| READ reply | 12 | 120 µs |
| WRITE request (acc, pos, time, speed) | 14 | 140 µs |
| WRITE acknowledgement | 6 | 60 µs |
| **Per axis** | **40** | **400 µs** + 2 servo turn-arounds |
| **Three axes** | **120** | **1.2 ms** + 6 turn-arounds + CPU overhead |

The servo's return delay (register 7) default is **not confirmed** for STS (`st3215.md:118`). The measured cycle time of the servo board in stream mode is **2 ms** (`JOURNAL_2026-11-24_25.md:42`) [measured], consistent with 1.2 ms of wire time plus turn-arounds and Arduino overhead.

Consequences:

- The bus is **not** the bottleneck at 50 Hz: 2 ms out of 20 ms. A theoretical ceiling for read+write on three servos is several hundred Hz.
- The PC link is slower per byte: at 115200 baud a byte is 86.8 µs. One setpoint line `c 123456 -12.345 45.000 0.000` (~30 bytes) takes ~2.6 ms, and the diagnostic line `D;…` adds about 115 bytes per cycle, ~10 ms per 20 ms cycle in the board→PC direction (`JOURNAL_2026-11-24_25.md:78`). This is why `FLUX_DIAGNOSTIC` must go back to `false` once the investigation is finished.
- The **timeout** is the hidden cost. `STS_ATTENTE_MS` = 8 ms (`config.h:11`) and `lire()` tries twice (`sts.cpp:70-71`): a muted servo costs ~16 ms on a read, close to the whole 20 ms budget. Two muted servos make the cycle overrun; the cycle scheduler then re-synchronises (`flux.cpp:150`), and the run stops after 5 consecutive failures.

::: why
**Why this choice (one READ + one WRITE per servo, no SYNC).** SYNC WRITE would put the three goals in one 32-byte packet (320 µs) and start them at the same instant, and SYNC READ would cut the request overhead. But SYNC WRITE gets **no reply**: the firmware could no longer count failed writes per servo, and its safety logic (5 consecutive failures = stop) relies on those acknowledgements. At 50 Hz the 1.2 ms of individual transactions fit easily, and the three goals are only ~400 µs apart, negligible compared with the 20 ms cycle. SYNC READ support on these servos was also an open question in the design notes (`OPEN_QUESTIONS.md:34`). The trade-off would flip if the rate went up a lot, or when the servos join the main ESP32, where every millisecond of the shared cycle counts (section 12).
:::

## 5. `sts.cpp`: an own driver of 180 lines

### 5.1 Own driver or library?

Feetech and Waveshare ship Arduino libraries (SCServo / SMS_STS, `st3215.md:162-166`). The project wrote its own minimal driver: PING, READ, WRITE, and a few helpers. The repo **does not state the reason explicitly**. The reasons visible in the code and the way the project worked:

- the bring-up program had to be **provably read-only** (PING and READ only, "aucune écriture dans les servos", `bringup/06_servos_lecture/src/main.cpp:32-37`). With 70 lines of own code that is easy to audit; with a library you have to trust it;
- full control of the **timeout, retries and echo handling** (`sts.cpp:42-66`), which matters on a half-duplex bus whose direction circuit was undocumented;
- **no dependency** to pin in PlatformIO, and the same module was meant to move unchanged to the main ESP32 later ("même module servos dans les deux architectures ; seules les broches changent", `FIRMWARE_PLAN.md:161`);
- the register layouts used (the 7-byte write at 41) are taken from the SDK's `WritePosEx`, so the driver is compatible with the reference behaviour without importing it.

The cost: every quirk must be discovered by hand (e.g. the load sign bit, 5.3).

### 5.2 `echanger()` line by line

`sts.cpp:29-66`:

1. Build the request in a 24-byte buffer: `FF FF ID LEN INSTR params… CHK` (lines 31-40).
2. **Flush the RX buffer** (`while (bus.available()) bus.read();`, line 42): any stale bytes from a previous late reply would otherwise be parsed as the answer.
3. Write and `flush()` (lines 43-44).
4. For up to `STS_ATTENTE_MS` = 8 ms, collect bytes into a 64-byte buffer and **scan for a valid frame** (lines 49-64): header `FF FF`, the expected ID, a plausible `LEN`, enough bytes received, correct checksum.
5. If that frame is identical to our request, it is our echo: skip (line 57).
6. Otherwise return the error byte and copy the data; return the number of data bytes (lines 58-62). Return −1 on timeout.

`lire()` retries once (`sts.cpp:68-73`); `ecrire()` does not retry and expects zero data bytes back (`sts.cpp:75-82`). The scan restarts from index 0 on every new byte, which is fine for a 64-byte buffer.

### 5.3 Decoding signed values (three different conventions)

The servo uses **sign-magnitude**, not two's complement, and not always on the same bit:

| Value | Sign bit | Magnitude | Code |
|---|---|---|---|
| present speed (58–59) | bit 15 | bits 0–14 | `signe15()`, `sts.cpp:84-86` |
| present load (60–61) | **bit 10** | bits 0–9 (0…1000 = 0.1 % of max torque) | `sts.cpp:100-103` |
| position offset (31) | **bit 11** | bits 0–10 | `sts.cpp:159-160` |

The load convention was found the hard way: the bring-up program decoded load with bit 15, and the value **1088** appeared; 1088 = 1024 + 64, i.e. bit 10 set and magnitude 64, a load of 6.4 % in the negative direction (`sts.cpp:100-101`, `FIRMWARE_PLAN.md:482`) [measured]. The bring-up file still has the old decoding (`bringup/06_servos_lecture/src/main.cpp:132`).

Position is masked with `0x0FFF` (`sts.cpp:98`) to keep 12 bits.

### 5.4 The other helpers

- `stsAllerA(id, pos, speed, acc)` (`sts.cpp:133-140`): refuses pos > 4095, replaces speed 0 by 1, writes the 7 bytes at 41.
- `stsCouple(id, on)` (`sts.cpp:142-145`): writes 0 or 1 to register 40.
- `stsRecentrer(id)` (`sts.cpp:150-153`): writes **128** to register 40, the Feetech "set current position as middle" function (section 6.4).
- `stsLireKp` / `stsEcrireKp` (`sts.cpp:166-180`): read register 21; write = unlock (55 ← 0), write 21, relock (55 ← 1). The relock result is ignored; the caller re-reads the value after 200 ms (`main.cpp:152-159`).

## 6. Angles, zeros, signs and limits

### 6.1 The mapping steps ↔ degrees

`memoire.cpp:44-56`:

$$\theta_{axis} = s \cdot (p_{raw} - p_{zero}) \cdot \frac{360}{4096}$$

$$p_{raw} = p_{zero} + \mathrm{round}\left(s \cdot \theta \cdot \frac{4096}{360}\right), \quad \text{refused if } p_{raw} \notin [20, 4075]$$

where $s = \pm 1$ is the firmware sign of the axis (`config.h:30-34`) and $p_{zero}$ is the raw servo position stored as the zero of the axis. There is **no wrap-around**: the comment says it plainly, "le servo ne franchit pas le passage 4095 → 0 en mode position : pas de repliement ici" (`memoire.cpp:42-43`).

Worked example: J5 at +30° with zero 2048 and sign +1: $2048 + \mathrm{round}(30 \times 11.378) = 2048 + 341 = 2389$.

### 6.2 Why the seam matters: the "30° wrist" story

In position mode an ST3215 moves between 0 and 4095 and **will not cross from 4095 to 0**: a goal on the other side of the seam makes it go the long way round. So the reachable range of a joint is not "±180°" but "from the zero to each end of the raw range":

$$\theta_{min} = -(p_{zero} - 20)\cdot\frac{360}{4096}, \qquad \theta_{max} = (4075 - p_{zero})\cdot\frac{360}{4096}$$

| Zero (raw) | Reachable range | When |
|---|---|---|
| 3666 (J4, provisional, 18 Nov) | −180 (ceiling) to **+36°** | `FIRMWARE_PLAN.md:476` |
| 2660 (J4, 18 Nov) | −180 to +124° | `FIRMWARE_PLAN.md:502` |
| 631 (J4, 24 Nov) | **−53.7°** to +180 | computed |
| 360 (J5, 24 Nov, before recentring) | **−29.9°** to +93 (ceiling) | computed |
| 2048 (all three, after recentring) | **−178.2° to +178.2°** | `GUIDE_UTILISATION.md:257` |

The J5 line is the story in the README: "A wrist servo could only bend 30° one way" (`README.md:322`). Telemetry and the register map pointed to the counting range, not the mechanics.

### 6.3 Where the zero lives: ESP32 flash, not the servo

The zero and the two learned limits of each axis are stored on the **ESP32** with the `Preferences` library (NVS, *mémoire permanente de l'ESP32*), namespace `"servos6dof"`, keys `zeroJ4`, `minJ4`, `maxJ4`, … (`memoire.cpp:11-12`, `memoire.cpp:14-25`). The zero is a `uint16` raw position; limits are `float` degrees relative to the zero. They survive a power cut and a flash (`memoire.h:1-2`; a normal PlatformIO upload does not erase the NVS partition).

::: why
**Why this choice.** Storing the zero in the ESP32 keeps calibration in one place the firmware controls, readable with `zeros`, settable with `zero Jx <value>`, and copied in the guide as a backup (`GUIDE_UTILISATION.md:244-253`). It avoids writing the servo's EEPROM for every re-zero. The alternative from the design notes was to store the zero **in the servo** (offset register 31) so that "2048 = joint zero" (`MOTION_CONTROL.md:126`). The project ended up with a hybrid (6.4): the servo's offset is used once to move the seam away (centre the range), and the fine zero lives in the ESP32.
:::

### 6.4 Recentring (`centre <axe>`) — done on 2026-11-24

Writing 128 to register 40 makes the servo compute an offset (register 31) so that its **current position reads 2048**. The whole 0…4095 scale shifts, and with it the seam, which now sits half a turn away from the current pose.

The `centre` command (`main.cpp:164-193`):

1. refuses during a jog session, reads state and old offset;
2. sends 128 to register 40, waits 500 ms;
3. re-reads position and offset; success if the position is within ±20 steps of 2048;
4. re-holds the servo in place (`tenir`) and, on success, stores the new position as a **provisional zero** ("l'ancien ne vaut plus rien puisque toutes les positions ont glissé", `main.cpp:183-184`).

History [measured]:

- 18 Nov: written, **never sent**: blocked twice by Claude Code's permission system because it is a permanent write into the servo (`FIRMWARE_PLAN.md:484-486`, `FIRMWARE_PLAN.md:546`).
- 24 Nov: first use on **J5**, after `libre J5` with the wrist held by hand, as a precaution: position 361 → 2048, zero re-set automatically, limits kept (`GUIDE_UTILISATION.md:334`). Then J6 (first turned a quarter turn by hand by Jibs: read 270.8°, i.e. −89.2°) and J4.
- Internal offsets after recentring: **J4 −1333, J5 −1602, J6 +1695** (`GUIDE_UTILISATION.md:257`).
- 24 Nov: the recentrings **survive a 12 V power cut** (`A_FAIRE.md:79`).

Consequence: the zero 2048 **depends on the offset stored inside each servo**. `zero J5 2048` alone does not restore a joint zero if a servo were replaced or its offset reset; you must re-run `centre` with the wrist straight (`.claude/skills/zeros-et-limites/SKILL.md:63`).

::: pitfall
**Mistake / lesson learned.** Sources disagreed on persistence. The research note, citing a translated datasheet, says the middle-position function is "not saved at power-off" (`st3215.md:56`); `sts.h:31-34` says the offset is written into register 31; the guide still says "on ne sait pas encore si le recentrage survit" (`GUIDE_UTILISATION.md:334`). The test on the arm settled it: it survives (`A_FAIRE.md:79`). Lesson: an EEPROM write on a device you don't own is tested on one unit first, with torque off and the joint held, then generalised.
:::

### 6.5 Signs: two places for one fact

There are two sign layers:

- the **firmware sign** `s` in `config.h` (all +1 today) decides which physical direction a positive angle command produces;
- the **model sign** `SIGNES` in `tools/cinematique.py:53` (`(1, 1, 1, -1, -1, -1)`) maps the arm's joint angles to the kinematic model used by the web app's 3D view and the inverse kinematics.

On 24 Nov J4's sign went back and forth three times. Commit `cd026ea` set the firmware sign of J4 to −1 "(à valider)"; commit `283461b` put it back to +1 the same evening; the model sign became −1 (`JOURNAL_2026-11-24_25.md:55`). "Changing the model sign alone changes the computed tool angles; changing the firmware sign alone changes the real direction." Final state, confirmed by Jibs on 25 Nov: **firmware +1, model −1** (`A_FAIRE.md:67`). J5 = −1 in the model was observed by Jibs: "a negative J5 bends the tool forward" (`GUIDE_UTILISATION.md:241`). J6 = −1 is still **on trial** (`A_FAIRE.md:47`).

::: pitfall
**Mistake / lesson learned.** One physical fact (which way the joint turns) was encoded in two files on two machines; changing either one "fixed" the symptom in a different way. Better practice: one convention, documented with a picture (e.g. "positive = counter-clockwise seen from the tool"), checked by a single motion test (`sequences/j4_plus45.seq`, `j4_moins45.seq`), then frozen. Note also that the comment at `tools/cinematique.py:51-52` still says the firmware sign of J4 is −1, which is stale.
:::

### 6.6 Limits: three layers

1. **Raw range guard**: no goal outside 20…4075 (`config.h:60-61`, `memoire.cpp:53`).
2. **Ceilings** (*plafonds*) per axis in `config.h`: J4 180°, **J5 93°**, J6 180°. J5's ceiling is the first contact of the knuckle with the fork in the CAD (−99 / +98) minus 5° on the tighter side; it used to be 170 (`config.h:27-34`). The jog only knows the ceilings (it is used to teach the limits).
3. **Learned limits** (*limites apprises*), stored in NVS, 5° back from the position shown in jog (`MARGE_LIMITE_DEG`, `config.h:74`; `mouvement.cpp:209-221`). `bouge` and `flux` refuse any target outside them; during a move, a joint seen more than 2° beyond a limit stops everything (`LIMITE_TOLERANCE_DEG`, `config.h:75`). `limites J5 -90.36 91.86` must satisfy min < 0 < max and lie within the ceiling (`main.cpp:225-227`).

J4 and J6 limits are ±180 set by decision, not learned; with the 20-step guard their real reach is ±178° (`tools/cinematique.py:55-60`).

## 7. What is stored where, and EEPROM wear

| Data | Where | Written by | How often |
|---|---|---|---|
| goal position / speed / acc, torque on/off | servo RAM | every move, every 20 ms in stream | unlimited (RAM) |
| Kp (reg 21) | servo EEPROM | `kp Jx n` | a handful of times in the life of the arm |
| position offset (reg 31) | servo EEPROM | `centre Jx` | once per servo so far |
| ID (reg 5) | servo EEPROM | never by this firmware | — |
| zero, min, max per axis | ESP32 NVS (flash) | `zero`, `limites`, `limite min/max`, `centre` | rare, on calibration |
| everything in `config.h` | firmware image | a flash | per change |

::: theory
**Background.** EEPROM and flash cells wear out after a finite number of erase/write cycles (typically 10⁴ to 10⁶ depending on technology; the ST3215's figure is not documented). A loop that writes an EEPROM register at 50 Hz would kill a cell in hours. That is why the hot-path registers (goal, speed, acceleration, torque) live in RAM, and why the EEPROM area is behind a lock register. ESP32 NVS is a log-structured key-value store that spreads writes over flash pages (wear levelling), so occasional calibration writes are harmless.
:::

In this firmware, **no EEPROM register is written in a loop**; the only EEPROM writes are the explicit `kp` and `centre` commands, and both re-read the value afterwards. The current Kp values live **only in the servos**, not in the repo (`GUIDE_UTILISATION.md:229`): replacing a servo silently brings back Kp 32. Whether the Kp writes survive a 12 V cycle has not been written down explicitly (the recentring did).

## 8. `main.cpp`: boot, holding rule, diagnostics, commands

### 8.1 Boot

`setup()` (`main.cpp:288-306`): serial at 115200, print identity `QUI;bras6dof-servos 0.2 (ST3215 J4-J6, flux)` (`main.cpp:43`), start the servo UART, load zeros and limits from NVS, then **hold every servo** (`TENIR_AU_DEMARRAGE`, `config.h:42`), then run the self-test (`autodiagnostic`). Nothing moves without an order.

### 8.2 The holding rule on the servo side

The project-wide *règle de tenue* (`FIRMWARE_PLAN.md:335-366`): a powered actuator is always held; the firmware never releases one on its own; on any problem it stops **and holds**; releasing needs an explicit `libre <axe>`, one axis at a time. It was born from a fall of J2 on 17 Nov: the first main firmware released motors at boot, and opening the USB port resets the ESP32 (`JOURNAL_2026-11-17_18.md:41-42`).

ST3215s start **free**, so the servo firmware must actively lock them. `tenir()` (`mouvement.cpp:10-32`) does it in a careful order:

1. read the current position;
2. write **goal = current position**, at the slow hold speed (200 steps/s) and acceleration 20;
3. then enable torque;
4. wait 300 ms, re-read, and accept only if torque is on and the shaft moved by at most 12 steps (≈ 1°, `config.h:49`).

::: why
**Why this order.** Goal registers are in RAM and may hold a stale goal (from before an ESP32 reset, while the servo stayed powered). Enabling torque first could make the servo jump to that old goal. Writing the current position first means "there is nowhere to go" (`mouvement.cpp:17-18`); the slow speed means that even if something is wrong it moves gently. Tried on all three servos on 18 Nov, also after a board reboot: none moved a single step (`FIRMWARE_PLAN.md:472`) [measured].
:::

Every stop in this firmware is a **freeze**, never a release: `figer()` re-reads the position and sends it as the goal at the hold speed (`mouvement.cpp:40-43`); the stream-mode exit does the same (`flux.cpp:249-255`).

### 8.3 Self-test (`diag`)

`main.cpp:52-97`. For each axis: one `stsLireEtat` (11-byte block + torque + mode reads). **Error** if no reply ("12 V, cable du bus, ID"), mode ≠ 0, error byte ≠ 0, voltage outside 10–12.8 V, or temperature ≥ 65 °C. **Warning** if free, zero not defined, or ≥ 55 °C. `diagOk` gates every motion command (`jog`, `bouge`, `flux`).

### 8.4 The shared command set, as seen from this board

Both firmwares speak the same line protocol at 115200 baud (`GUIDE_UTILISATION.md`, section 7), so that `tools/jog.py`, `tools/bras.py` and the web app treat both boards alike, choosing the board from the axis name.

| Command | On the servo board | Code |
|---|---|---|
| `qui` | `QUI;bras6dof-servos 0.2 …` (the PC checks who it is talking to) | `main.cpp:118-119` |
| `diag` / `etat` | self-test / one line per axis (`ETAT;J5;servo 2048, TENU;charge …`) | `main.cpp:52-114` |
| `tiens [axe]` / `libre <axe>` | hold (via `tenir`) / release one servo (torque 0) | `main.cpp:124-133`, `278-282` |
| `zeros`, `zero [axe [valeur]]` | read / set zero (refused near the raw range edges) | `main.cpp:194-216` |
| `limites [axe min max]` | read / set limits | `main.cpp:217-232` |
| `jog`, `pas`, `va`, `limite min|max`, `fin` | one-axis jog session | `mouvement.cpp:153-229` |
| `bouge a b c [t=S]`, `duree a b c` | coordinated move / dry run with minimum duration | `main.cpp:245-271` |
| `flux`, `c t a b c`, `stop` | stream mode | `flux.cpp` |
| `centre <axe>` | **servo board only**: recentre | `main.cpp:164-193` |
| `kp` / `kp <axe> <0..254>` | **servo board only**: read / write position Kp | `main.cpp:134-163` |

The main board has its own extras (`courant`, `microstep`). Replies are machine-parsable: `DIAG;…`, `ETAT;…`, and every motion ends with exactly one `REP;ok;…` or `REP;refus;…` line carrying the angles and the reason.

During `bouge` or a jog step, **any character received stops the servos** (`mouvement.cpp:58-61`). That makes Ctrl+C on the PC an effective stop, but it also means nothing else may write to the port during a move (two unexplained "stopped on request" events on 24 Nov came from that, `JOURNAL_2026-11-24_25.md:57`).

## 9. `mouvement.cpp`: point-to-point moves

### 9.1 The servo's own profile, and computing a duration

The servo generates a ramp–cruise–ramp profile from the goal speed (cruise) and the acceleration register. The firmware models it to predict durations (`mouvement.cpp:254-259`). With distance $p$ (steps), cruise speed $v$, acceleration $a$:

$$T(p) = \begin{cases} 2\sqrt{p/a} & p < v^2/a \ \text{(triangle)} \\ p/v + v/a & \text{otherwise (trapezoid)} \end{cases}$$

(The trapezoid time is $p/v$ for the distance at cruise plus $v/a$ lost in the two ramps.) With $a = 100 \times 20 = 2000$ steps/s² (`config.h:71`, derived unit) and $v = 400$: a 30° move is 341 steps, $v^2/a = 80 < 341$, so $T = 341/400 + 400/2000 = 0.853 + 0.2 = 1.05$ s. That is exactly the "servos alone would have taken 1.05 s" logged on 18 Nov for `bouge 15 15 20 30 30 30` (`FIRMWARE_PLAN.md:534`) [measured duration claim from the firmware's own model].

To make all axes **arrive together** in a common time $T$, `vitessePourDuree` solves $T = p/v + v/a$ for $v$ (`mouvement.cpp:262-267`):

$$v^2 - aT\,v + a\,p = 0 \;\Rightarrow\; v = \frac{a}{2}\left(T - \sqrt{T^2 - 4p/a}\right)$$

taking the smaller root (the larger one would need a cruise longer than the trip). If $T^2 < 4p/a$, $T$ is shorter than the fastest triangle and the code falls back to $v = \sqrt{pa}$. The result is rounded up and clamped to 20…400 steps/s. Example: J5 must do 30° in the 4.4 s imposed by the main board: $v = 1000 \times (4.4 - \sqrt{19.36 - 0.682}) = 78.2 \rightarrow 79$ steps/s.

The PC uses the `duree` dry run on both boards, takes the longest, and sends the same `t=` to both (`FIRMWARE_PLAN.md:527`). Measured end-of-move skew between the two boards: **0.05 and 0.25 s** on a 4.4 s move (`FIRMWARE_PLAN.md:534`) [measured].

### 9.2 Following a move, friction, and stall detection

`executer()` (`mouvement.cpp:99-143`):

1. send all goals; timeout = 4 s + 2 × the longest expected time;
2. `attendreArret()` polls every 50 ms; an axis is "stopped" when its position stays within ±3 steps for 400 ms (`config.h:79-81`). Stop on: a character from the PC, a servo silent 5 times, an axis beyond its limits + 2°;
3. **arrival correction**: on 18 Nov, J4 stopped 7–10 steps (0.6–0.9°) short of its goal, with 6–9 % load, because of friction (`config.h:82-90`, `FIRMWARE_PLAN.md:481`) [measured]. The old check ("arrived within 8 steps") called it a blocked joint. Now: if the remaining error is > 3 steps, the goal is shifted by that error (`consigne = pos + 2·ecart`, i.e. target + error) for at most 3 passes;
4. **stall** (*butée*) only if the servo stops more than 34 steps (≈ 3°) from its goal (`mouvement.cpp:125-130`). In jog, that direction is then forbidden until a step in the other direction succeeds (`sensBloque`, `mouvement.cpp:180-191`).

After the fix: ±1, ±5, ±15, ±45° steps on J4 all accepted, measured to 0.1° (`FIRMWARE_PLAN.md:481`) [measured]. On the 6-axis series of 18 Nov, the largest final error was 0.17–0.26° (`FIRMWARE_PLAN.md:510-519`) [measured].

::: theory
**Background: why a position servo stops short.** The internal loop produces a torque roughly proportional to the position error (P term). Near the goal the error is small, so the torque falls below the static friction of the gear train and the joint: the motor stalls a few steps short. A dead zone (registers 26/27, default ~1 step) adds to it. Classic remedies are an integral term (here Ki register 23, default 0), a higher P gain, or an outer loop that nudges the goal, which is what the arrival correction does.
:::

## 10. `flux.cpp`: stream mode on the servo side

Stream mode (*mode flux*) is how the web app drives the arm smoothly: the PC computes a trajectory and sends one setpoint per board every 20 ms; the board buffers them, replays them with a fixed delay and tracks them. The same tracking law exists in three places that must stay identical: `firmware/src/flux.cpp`, `firmware_servos/src/flux.cpp` and `webapp/serveur/faux_bras.py` (the simulated arm) (`flux.cpp:7-10`).

### 10.1 Protocol

```text
PC -> board   flux
board -> PC   REP;ok;J4 a, J5 b, J6 c;flux actif, retard 100 ms      (or REP;refus;…)
PC -> board   c <t_ms> <j4> <j5> <j6>          every 20 ms, PC clock
board -> PC   T;<t>;<j4>;<j5>;<j6>;<buffer_ms>;<cycle_ms>   every 2 cycles
board -> PC   D;<t>;<us>;{pos;goal;speed_sent;speed_read;load;fail} x3   every cycle (diagnostic)
PC -> board   stop
board -> PC   REP;ok;…;flux termine (N cycles, M en retard)   or REP;refus;…;ARRET : reason
```

(`flux.h:3-9`, `flux.cpp:232-246`.) The PC timestamps each setpoint with the **planned** cycle time, not the wall clock, so a late PC cycle does not make two setpoints look too fast (`webapp/serveur/pilote.py:722-730`).

### 10.2 Entry checks and per-setpoint checks

Before entering (`flux.cpp:58-73`): diag OK, no jog session, zero and limits defined, servo held, current angle inside limits ± 2°. For each received setpoint (`flux.cpp:117-133`): inside the learned limits; representable in the raw range; the **first** one within 2° of the current position (no jump at start); the implied speed below $1.25 \times v_{max} + 0.5$ = **44.4°/s**. Any other line than `c …` or `stop` during stream mode stops it ("commande reçue pendant le flux").

### 10.3 Clock alignment and the playback buffer

The board keeps the last 24 setpoints in a ring buffer (`FLUX_TAMPON`, 480 ms at 50 Hz; `flux.cpp:17-29`). It estimates the offset between its clock and the PC's:

```cpp
double ecart = (double)maintenant - (double)c.t;          // local arrival - PC stamp
decalage = calee ? min(decalage + 0.002, ecart) : ecart;   // flux.cpp:136-137
```

Taking the **minimum** keeps the fastest-arriving setpoint as the reference (transport delay is always positive, so the minimum is the best estimate of "offset + minimum latency"); the +0.002 ms per setpoint lets the estimate creep up by 0.1 ms/s to follow clock drift. Each cycle then plays back the reference at

$$t = t_{local} - \text{decalage} - 100\ \text{ms}$$

with linear interpolation between buffered setpoints (`flux.cpp:32-44`, `flux.cpp:158`). The 100 ms delay (`FLUX_RETARD_MS`, `config.h:97`) absorbs USB/serial jitter: at 80 ms, 6–7 setpoints out of 6100 arrived late; at 100 ms, none (commit `ffd8a04`) [measured]. 80, 100 and 120 ms gave the same line quality (`JOURNAL_2026-11-24_25.md:42`).

Because both boards align to the **same PC timestamps** with the same delay, the two boards are synchronised to the PC's timeline, not to each other; the residual skew is the difference between their two offset estimates (a few ms; not measured separately).

### 10.4 The tracking law (per axis, every 20 ms)

`flux.cpp:169-226`, in degrees:

```cpp
float ecart = ref[i] - deg;                                   // tracking error
if (fabsf(ecart) > FLUX_ERREUR_MAX_DEG) -> stop               // 5 deg
bool immobile = suite[i] == ref[i] && avance[i] == ref[i];
if (immobile && fabsf(ecart) > 0.15) correction += 2.0*ecart*dt, clamp +-3 deg
float v = (suite[i] - ref[i]) / dt + 6.0 * (ref[i] + correction[i] - deg);
float cible = avance[i] + correction[i];                      // setpoint 60 ms ahead
if ((cible - deg) * v <= 0) v = 0;                            // target behind: slowest
pasParS = clamp(|v|*11.378, last - 40, last + 40), clamp 0..400
brut = zero + round(signe * cible * 11.378), clamp 20..4075
if (immobile && |brut - pos| <= 1) send nothing
stsAllerA(id, brut, max(20, pasParS), 0 /* max acceleration */)
```

How to read it:

- **Feedforward + P on velocity**: the speed sent is the setpoint's own speed plus 6 /s × the position error. At 10°/s with 0.2° of lag, $v = 10 + 6 \times 0.2 = 11.2$°/s.
- **"Carrot" goal**: the goal position sent is where the setpoint will be **60 ms later** (`FLUX_AVANCE_MS`, `config.h:98`). The servo therefore always sees a goal slightly ahead and runs at the speed cap instead of braking onto every 20 ms intermediate point. In effect, the speed register becomes the velocity command and the goal position acts as a moving bound. At 10°/s the lead is 0.6°.
- **Acceleration 0** (maximum) in stream mode (`config.h:108`): "smoothness comes from the PC's setpoints; a slow ramp would make the servo brake before each intermediate target".
- **Speed slew limit**: ±40 steps/s per 20 ms cycle = 2000 steps/s², the same as the acceleration used for normal moves.
- **Dead band at rest**: if the joint is not supposed to move and is within 1 step, nothing is sent, to avoid chattering.
- **Slow integral at rest only**: the friction "stop short" of section 9.2 is fixed continuously by a correction that grows at 2 /s × error, capped at ±3° (`config.h:111-113`). It is not reset when motion resumes (an observation worth discussing: it carries any accumulated correction into the next move, bounded by 3°).

Stops (all followed by a freeze, servos held): tracking error > 5°, joint outside limits + 2°, PC silent 400 ms, 5 failed exchanges in a row, a refused setpoint, or an unexpected line.

### 10.5 What was measured

- Cycle time on the servo board: **2 ms**; PC period 20.0 ms, p99 20.6 ms (`JOURNAL_2026-11-24_25.md:42`) [measured].
- After the Kp change: **no stop of 80 ms or more and no failed read in 5826 cycles** at 50 Hz with diagnostics on (`JOURNAL_2026-11-24_25.md:39`) [measured].
- Tracking error under 1° on every axis during `carre_3_cotes` (`README.md:208`) [measured].

## 11. Tuning: why Kp went from 32 to 64 / 96

### 11.1 Symptom

Jibs, 24 Nov: "the arm trembles; the line is straight overall but has small variations, you can see it hesitate" (`JOURNAL_2026-11-24_25.md:7`). Telemetry showed the wrist servos J5 and J6 **advancing by jerks of 0.2–0.4° every 0.1–0.4 s** at the low speeds asked for (1–5°/s), and on the wrist at 3°/s, stops of up to 2 s followed by a sudden catch-up (`GUIDE_UTILISATION.md:333`, commit `cd026ea`) [measured]. (The *main* hesitation of the tool turned out to be a separate 6.5–7 Hz oscillation of J1, covered in the Steppers section.)

### 11.2 Theory: stick-slip in a P-controlled servo

::: theory
**Background.** Model the joint as a motor whose torque is $\tau = K_p\,e$ (ignore D and I), against a static friction $\tau_s$ and a lower kinetic friction $\tau_k < \tau_s$. The setpoint moves at speed $\omega$. While the joint sticks, the error grows as $e(t) = \omega t$. It breaks loose when $K_p e = \tau_s$, i.e. after

$$e_{break} = \frac{\tau_s}{K_p}, \qquad t_{stick} = \frac{e_{break}}{\omega} = \frac{\tau_s}{K_p\,\omega}$$

Once moving, friction drops to $\tau_k$, so the joint accelerates, overshoots the slowly moving setpoint, sticks again: a **stick-slip limit cycle**. The jerk size scales like $e_{break}$, the period like $t_{stick}$: **worst at low speed**, and both shrink as $1/K_p$. Raising $K_p$ too far makes the joint hunt around the goal at rest (quantisation of 1 step, gear backlash, loop delay), which is the usual upper limit.
:::

Order-of-magnitude check with this project's numbers: the friction stop on J4 was 7–10 steps at factory Kp (9.2). Take $e_{break} \approx 8$ steps ≈ 0.7°; at 3°/s, $t_{stick} \approx 0.23$ s. That matches the observed "0.2–0.4° every 0.1–0.4 s". Doubling Kp halves both. (J4's friction is used as a proxy; J5 and J6 frictions were not measured separately.)

### 11.3 What was tried, in order

1. **Anti stick-slip in the tracking law** (commit `cd026ea`, 24 Nov): push the goal 0.44° ahead in the direction of motion (`FLUX_FROTTEMENT_DEG`), turn a small backward request into a hold (`FLUX_RECUL_TOLERE_PAS` 4), lower the speed floor to 6 steps/s. RMS tracking error divided by ~3 (0.25 → 0.11°), but the number of stops did not go down.
2. Push doubled to 0.88° (commit `efa7884`).
3. **Kp 16** with the new `kp` command (commit `9fae7b8`): bigger jumps, not better; back to 32.
4. The **stop metric was wrong**: it counted every frozen reading, but the servo position has a resolution of 0.088° and telemetry arrives at 25 Hz, so at 1°/s a reading is *supposed* to stay frozen for ~88 ms. New definition: a **real stop** is a reading frozen ≥ 80 ms **while the setpoint moves faster than 3°/s** (at 3°/s one step takes 29 ms, so 80 ms frozen means ≥ 2–3 steps missed) (`tools/diagnostic_flux/analyse_demo.py:34-41`, `.claude/skills/essai-flux/SKILL.md:62`).
5. Recomputed with the right metric (commit `f51366c`), real stops per pass of `demo_lignes` at half speed:

| Setting | J5 | J6 |
|---|---|---|
| original law | 8 | 25–30 |
| push 0.44° | 35–37 | 36–38 |
| push 0.88° | 49–69 | 33–39 |
| back to original | 12 | 26 |

The "fix" improved the average error while **quadrupling** the stops. It was neutralised (constants set to 0 / 0 / 20, code kept: `config.h:122-128`).

6. **Kp sweep** with the original law (commit `819a68e`), real stops per pass and ripple:

| Kp | J5 stops | J5 ripple | J6 stops | J6 ripple |
|---|---|---|---|---|
| 32 (factory) | 14 | 0.076° | 26 | 0.086° |
| 48 | 5 | 0.076° | 10 | 0.075° |
| 64 | 6 | 0.072° | 3 | 0.068° |
| 96 | 4 | 0.070° | 0 | 0.062° |

At 96, **J5 quivered by one step at rest**, so J5 was kept at **64** and J6 at **96** (`JOURNAL_2026-11-24_25.md:40`). Result: 0–6 and 0–3 real stops per pass instead of 8–14 and 25–30 [measured]. J4 stays at factory 32.

The Kp register is raw (0–254); a third-party table says it is scaled by 1/4 internally (`st3215.md:29`), unconfirmed. Kd (22) and Ki (23) were not touched.

::: pitfall
**Mistake / lesson learned.** Three lessons Jibs can tell as a story. (1) A metric that ignores sensor resolution produces confident nonsense: an evening of conclusions on J2/J3 was wrong for that reason (`JOURNAL_2026-11-24_25.md:53`). (2) Optimising the mean error hid the thing the eye saw (stops); "what Jibs sees counts as much as the numbers" became a rule (`.claude/skills/essai-flux/SKILL.md:81`). (3) The right fix was in the actuator's own loop, not in a cleverer outer law fighting it. Plus a method rule: one change per flash, two passes per setting, differences under 15 % are noise (`JOURNAL_2026-11-24_25.md:102`).
:::

::: pitch
**How to say it in the interview (30 s).** "The wrist servos moved in little jerks at slow speed: classic stick-slip, the joint sticks until the P-term torque beats static friction, then overshoots. I first tried compensating in my outer tracking loop by pushing the target ahead. The mean error got three times better, but when I fixed my stop metric to ignore the 0.088° sensor quantisation, the stops had actually quadrupled, so I reverted it. Then I swept the servo's internal Kp register: 32 to 64 on the pitch servo and 96 on the tool roll took stops per pass from 8–30 down to 0–6. 96 on the pitch made it buzz one step at rest, so I stopped at 64."
:::

## 12. Two boards today, one ESP32 tomorrow

### 12.1 Why two boards

When the electronics were brought up (17–18 Nov), the Waveshare **Bus Servo Adapter (A)**, a small board without a microcontroller that turns an MCU's UART into the servo bus, had been ordered but **had not arrived** (`FIRMWARE_PLAN.md:9-10`, `FIRMWARE_PLAN.md:150-165`). The **"Servo Driver with ESP32"** board was available: it has its own ESP32, a CP2102 USB bridge and the bus circuit. Rather than wait, the project ran a provisional architecture: each board on its own USB port, the PC coordinating them. The factory firmware of the Waveshare board was saved first (`bringup/06_servos_lecture/sauvegarde_usine_waveshare.bin`, full 4 MB image, restorable with `esptool write-flash 0`, `FIRMWARE_PLAN.md:450`).

### 12.2 Drawbacks

- **Two ports, two identities.** The PC must know which `/dev/ttyUSB*` is which; the project uses `/dev/serial/by-id/` names (CH340 = main, CP2102 = servos) and checks the `qui` answer before any order (`FIRMWARE_PLAN.md:445-448`, `FIRMWARE_PLAN.md:160`).
- **Synchronisation through the PC.** Point-to-point: dry run + common duration; measured arrival skew 0.05–0.25 s (9.1). Stream: both boards replay the same timestamps with the same delay, each with its own clock-offset estimate. Fine for drawing lines at a few °/s, not for tight coordination.
- **Stop propagation through the PC.** If one board stops, the other only learns it when the PC sends `stop`. In the first version of `bras.py`, if one board refused, the other had already started (`FIRMWARE_PLAN.md:506`); the dry run (`duree`) fixed the refusal case, not the mid-move stop case.
- **Duplicated code.** Two `flux.cpp`, two `config.h`, plus the simulator, that must stay in step by hand.
- **USB resets.** Opening a port resets that ESP32 (auto-reset through DTR/RTS). On the servo board this only re-runs the hold sequence; on the main board it can drop J2/J3.

### 12.3 The planned merge, and how to design it

Planned hardware (`WIRING.md:134-152`, `electronics/PCB_HANDOFF_2026-11-20.md:44,61`):

- Bus Servo Adapter (A), jumper on **A** (UART from an MCU; B is USB);
- main ESP32 **GPIO17 (TX2) → adapter TX, GPIO16 (RX2) → adapter RX**, **not crossed**: Waveshare names the pads after the MCU pin they go to ("RX-RX, TX-TX"). A first drawing crossed them and was corrected (`WIRING.md:233-235`); if nothing answers at bring-up, swapping the two wires is the first thing to try (`WIRING.md:388-389`);
- adapter VIN from switched 12 V (E-stop pole 2), 1000 µF at the adapter, GND to the star;
- on the carrier board (*carte porteuse*), terminal **X3**: TX, RX, GND, NC (`A_FAIRE.md:26`);
- firmware: today's `config.h` uses GPIO18/19, the carrier board wires 17/16: **must be changed** (`A_FAIRE.md:39`). GPIO16/17 are free on a WROOM DevKit but used by PSRAM on WROVER modules (`WIRING.md:337-338`).

A design proposal for the merged firmware (not written yet; this is what Jibs could propose):

```text
main ESP32, one 20 ms cycle, one USB port, one clock
  core 1: control task
    read 3 AS5600 (I2C via TCA9548A)       + 3 Makerbase states (CAN)   ~11 ms today
    read 3 ST3215 (UART2, 6-byte READ each)                              ~0.6 ms
    one tracking law for 6 axes, one stop decision for 6 axes
    send CAN orders + 3 ST3215 WRITEs (or 1 SYNC WRITE)                  ~0.4 ms
  core 0: serial parser (c t j1..j6, commands), telemetry
```

- Reuse `sts.cpp` unchanged except the pins (that was the intent, `FIRMWARE_PLAN.md:161`).
- One setpoint line with six angles: one clock offset, one buffer, one `REP` line.
- **Bound the blocking time**: the current 8 ms timeout × 2 tries is acceptable on a board that only does servos; in a shared 20 ms cycle with 11 ms of CAN/I2C, a muted servo would overrun it. A reply arrives in well under 1 ms at 1 Mbit/s, so a 2 ms timeout and no retry inside the cycle, or an interrupt/DMA-driven UART state machine, would fit.
- Consider **SYNC WRITE** (simultaneous start, 320 µs for three) once the ack-per-write safety is replaced, e.g. by checking each servo's position response every cycle.
- **E-stop on the 12 V side**: the E-stop cuts the servos' 12 V while the ESP32 stays powered. When 12 V comes back, the servos are **free** again (they start without torque) and today nothing re-holds them except a reboot or `tiens`; `bouge`/`flux` would refuse ("servo libre"), but the wrist would hang limp. The merged firmware should detect a servo that answers again with torque off and apply the holding rule. (Behaviour at E-stop has never been tested on purpose: `GUIDE_UTILISATION.md:343`.)

::: pitch
**How to say it in the interview (30 s).** "The wrist servos run today on a separate Waveshare board with its own ESP32, because the UART adapter for the main board hadn't arrived and I didn't want to block the bring-up. Both boards speak the same text protocol, and the PC coordinates them: a dry run gives each board's minimum duration, then both get the same duration; in streaming both replay PC-timestamped setpoints with a 100 ms buffer. The cost is two ports, two clocks and stops that go through the PC. The carrier board already has the terminal for the adapter on GPIO16/17, and the servo driver was written to move across unchanged; the main thing to redesign is the blocking timeout so a silent servo can't eat the shared 20 ms cycle."
:::

## 13. Why servos at the wrist and steppers at the big joints

### 13.1 Three actuator families

| | Hobby PWM servo | Smart bus servo (ST3215) | Stepper + closed-loop driver (NEMA17/23 + MKS SERVO42D/57D) |
|---|---|---|---|
| Command | 1–2 ms pulse at 50 Hz, one wire per servo | addressed packets on one shared wire | CAN frames (or step/dir) |
| Feedback to master | none | position, speed, load, V, °C, errors | motor encoder position, status |
| Position sensor | potentiometer, ~180–270° | 12-bit magnetic, 360° absolute in one turn | encoder on the **motor** shaft (joint needs its own: AS5600) |
| Control loop | analog/digital P inside | PID inside, configurable Kp/Kd/Ki, speed/acc profile | FOC current + position loop in the driver |
| Torque | low | 30 kg·cm ≈ 2.9 N·m stall at 12 V | motor torque × gearbox (10:1, 50:1) × belt: tens of N·m at the joint |
| Mass at the end of the arm | very low | ~55 g each (reseller data, `OPEN_QUESTIONS.md:26`) | motor + gearbox + driver: several hundred g to over 1 kg (not documented in repo) |
| Wiring | 3 wires per servo to the controller | one daisy chain for all | power + CAN per driver |
| Cost here | — | 26 CHF each (`BOM.md:13`) | motors and gearboxes salvaged from an old arm (`BOM.md:12-22`), drivers 17–27 each |
| Backlash measured by | — | its own output encoder (but not the printed coupling after it) | joint AS5600 |

### 13.2 The argument

::: theory
**Background: the cost of mass at the end of an arm.** A mass $m$ at horizontal distance $r$ from a joint costs a static torque $\tau = m g r$ at that joint. Every gram at the wrist is carried by J3 and J2 at the full lever arm. With $L_1 = 200$ mm and $L_2 = 236.5$ mm (`tools/cinematique.py:29-30`), the wrist centre is up to 436.5 mm from J2 when the arm is stretched out: each kilogram there costs $1 \times 9.81 \times 0.4365 = 4.3$ N·m at the shoulder, before any payload. The torque also scales the inertia the base sees ($m r^2$).
:::

- **Wrist**: small loads (tool flange 100.7 mm from the J5 axis, `tools/cinematique.py:31`), so a 2.9 N·m stall servo is enough for a light tool: 0.5 kg at 0.1 m is 0.49 N·m. The design notes put the continuous wrist payload at about 0.5–0.8 kg, limited by J5 (`OPEN_QUESTIONS.md:26`). A bus servo packs motor, gearbox, driver and an absolute output encoder in ~55 g with one daisy-chained cable through the wrist, which keeps J2/J3 loads and the cable count down.
- **Big joints**: J2 must hold the whole arm against gravity at up to ~0.5 m. That needs a gearbox (50:1 on J2, 10:1 on J1/J3) and a belt stage (total 88.33 on J2, 36 on J3, 36.25 on J1), far beyond any hobby-class servo. The steppers and gearboxes were already available (salvaged), and the MKS closed-loop drivers add an encoder and FOC so the motor does not lose steps silently.
- **Upgrade path** recorded in the design notes: STS3250 (same body, same bus) as a drop-in for J5, or a 2:1 stage, if more payload is needed (`OPEN_QUESTIONS.md:26`).

::: why
**Why this choice.** Mass and cable count at the end of the arm decide everything at J2. Bus servos give 360° absolute feedback, telemetry and a single 3-wire chain for ~26 CHF each and ~55 g, which no stepper solution matches at the wrist; steppers with gearboxes give the torque the shoulder needs and were on hand. The price is limited wrist torque, internal-loop behaviour you can only tune through a few registers (as the Kp story shows), and a one-turn absolute range with a seam that must be managed (recentring).
:::

## Cheat sheet

1. J4 = ID 4 (forearm roll), **J5 = ID 6** (wrist pitch), **J6 = ID 5** (tool roll); IDs came pre-assigned, a table in `config.h:30-34` maps them; 5/6 were swapped once and fixed by jogging.
2. 12-bit magnetic encoder: **4096 steps/turn, 0.0879°/step, 11.378 steps/°**.
3. Bus: one data wire, half-duplex TTL, **1 Mbit/s 8N1 = 10 µs/byte**, GPIO18 RX / GPIO19 TX on the Waveshare board; direction switching in hardware, no echo observed.
4. Frame `FF FF ID LEN INSTR params CHK`, `LEN = n+2`, `CHK = ~(sum from ID) & 0xFF`, little-endian; reply has the error byte in place of INSTR.
5. Used instructions: PING 0x01, READ 0x02, WRITE 0x03. Not used: SYNC WRITE 0x83 (no reply, so no per-servo ack), SYNC READ 0x82.
6. One move = one 7-byte WRITE at register 41: acc, pos L/H, time 0, speed L/H (14 bytes on the wire, 140 µs).
7. EEPROM area (ID, Kp 21, offset 31, mode 33) behind lock 55; RAM area (torque 40, acc 41, goal 42, speed 46, feedback 56–66).
8. Sign-magnitude everywhere: speed bit 15, **load bit 10** (1088 = −64), offset bit 11.
9. Angle = sign × (raw − zero) × 360/4096; **no wrap**; raw range guarded to 20…4075; recentred zero 2048 gives ±178°.
10. `centre` = write 128 to register 40; done 24 Nov on J5, J6, J4; offsets −1333 / −1602 / +1695; survives a 12 V cut.
11. Zeros and limits in ESP32 NVS (`Preferences`, namespace `servos6dof`), not in the servo.
12. Holding rule: servos start free; firmware writes goal = current position, then torque on, checks ≤ 12 steps of movement; every stop is a freeze, never a release.
13. Moves: 400 steps/s ≈ 35°/s, acc 20 ≈ 2000 steps/s² (derived), trapezoid timing $T = p/v + v/a$; 30° in 1.05 s.
14. Friction: servos stop 7–10 steps short → goal shifted by the residual error, max 3 passes; stall only if > 34 steps (3°).
15. Stream mode: 50 Hz, 100 ms playback delay, goal 60 ms ahead, $v = \dot r + 6(r - \theta)$, acceleration 0, speed slew 40 steps/s per cycle, stop at 5° error / 400 ms silence / 5 failures.
16. Servo board cycle time 2 ms; 120 bytes on the bus per cycle (~1.2 ms).
17. Kp 32 → **J5 64, J6 96** (J4 32): real stops per pass 8–14 / 25–30 → 0–6 / 0–3; Kp 96 on J5 buzzed one step at rest; Kp 16 worse.
18. "Real stop" = frozen ≥ 80 ms while the setpoint moves > 3°/s; the first metric counted quantisation.
19. Two boards because the Bus Servo Adapter (A) had not arrived; target: main ESP32 GPIO17 TX → adapter TX, GPIO16 RX → adapter RX (not crossed), jumper A.
20. ST3215: 30 kg·cm ≈ 2.9 N·m stall, 2.7 A stall, ~55 g, 26 CHF; 1 kg at the wrist costs ~4.3 N·m at J2 arm stretched.

## Open points and honest limits

- **Waveshare direction circuit**: not documented in the repo. Known: no direction GPIO, no echo observed. Look at the schematic before the interview.
- **Acceleration unit** (≈ 100 steps/s² per unit) and the servo's internal profile are **derived from a third-party table, not measured**. Durations computed by the firmware are only as good as that assumption (the 18 Nov arrival skew of 0.05–0.25 s is acceptable evidence, not a measurement of the unit).
- **Return delay, internal loop rate, Kp scaling**: not documented / unconfirmed.
- **Kp values live only in the servos** (not in the repo); persistence across a 12 V cycle is not written down explicitly. A replaced servo would silently come back at Kp 32 and, worse, without the recentring offset, so its zero would be wrong.
- **J5 limits** (−90.36 / +91.86) were learned on 18 Nov relative to the zero of that day (1216). J5's zero was re-taken as 360 on 23 Nov (75° away) and then recentred, with the limits "unchanged, not re-checked" (`GUIDE_UTILISATION.md:255`). The repo does not say whether the servo or its horn was re-mounted in between. The ceiling of 93° (CAD contact − 5°) makes the limits plausible, but they should be re-taught.
- **J5 ceiling 170 → 93** in `config.h`: whether the flashed board really shows 93 must be re-read (`A_FAIRE.md:48`).
- **J6 sign** still on trial; J4 confirmed only on 25 Nov.
- **No joint-side sensor** on J4–J6: the servo encoder sees the output shaft, not the printed couplings after it; their backlash is invisible (`GUIDE_UTILISATION.md:336`).
- **Error byte ignored in stream mode**; a protection trip shows up only as a 5° tracking error.
- **E-stop / 12 V return**: servos come back free and are not re-held automatically; never tested on purpose.
- **Anti stick-slip code** is still in the firmware, neutralised by constants; to be removed or kept deliberately (`A_FAIRE.md:53`). `FLUX_DIAGNOSTIC` still `true` (115 bytes per cycle on the PC link).
- **Stale documentation** to fix: `config.h:95` says stream mode was never tried on the arm (it has been since 24 Nov); `GUIDE_UTILISATION.md:3` says "État au 2026-11-18"; `GUIDE_UTILISATION.md:332-334` and `:344` still say directions and recentring persistence are unknown; `tools/cinematique.py:51-52` says the firmware sign of J4 is −1 (it is +1); the research note gives 13 bytes for a `WritePosEx` frame (`st3215.md:113`), it is 14.

How to present it: "The wrist works and is measured in streaming: tracking under 1°, no stops longer than 80 ms in 5800 cycles. What I would do next is fold it into the main ESP32 with the adapter, bound the bus timeouts for a shared cycle, re-teach the J5 limits, and move the per-servo settings (Kp, offset) into a checked config so that a replaced servo cannot come back silently wrong."
