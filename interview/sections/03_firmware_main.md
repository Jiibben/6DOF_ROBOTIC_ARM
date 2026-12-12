# Main ESP32 firmware (J1–J3): CAN steppers, encoders, safety

This section covers the program that runs on the main ESP32 (*ESP32 principal*), in `firmware/`. It drives the three big joints over a CAN bus: J1 base, J2 shoulder, J3 elbow. It reads the three joint-side magnetic encoders over I2C and applies the safety rules that no PC script can bypass. The wrist servos (J4–J6) run on a second board with the same command set: see the **Servo firmware** section. Wiring, transceiver module and carrier board (*carte porteuse*) are covered in the **Electronics** section. The PC side of stream mode (web app, setpoint generation, collision checks) is covered in the **Web app** section, and gear ratios and pulleys in the **Mechanics** section.

Status labels used throughout:

- **(M) measured**: done on the real arm, with the source file given.
- **(I) implemented, not verified**: in the code but never checked on the arm.
- **(T) theory**: general background.

## 1. The big picture

```text
                USB (CH340, 115200 baud, text lines)
   PC (tools/, webapp/) <-------------------------------> ESP32 DevKit 30 pins
                                                          |  UART0 = USB only
                                                          |
         +------------------------------------------------+------------------+
         | GPIO4 (TX) / GPIO5 (RX)                         | GPIO21 SDA / GPIO22 SCL
         v                                                 v
   SN65HVD230 CAN transceiver                       TCA9548A I2C mux (0x70)
         |  CANH/CANL twisted pair, 500 kbit/s             |  ch5      ch6      ch7
         |  120 ohm at each end                            v          v        v
   +-----+-----------+--------------------+           AS5600 J1  AS5600 J2  AS5600 J3
   v                 v                    v           (0x36)     (0x36)     (0x36)
 MKS SERVO42D     MKS SERVO57D        MKS SERVO57D       on the joint axis (1:1)
 CAN ID 1         CAN ID 2            CAN ID 3
 NEMA17 +10:1     NEMA23 +50:1        NEMA23 +10:1
 + GT2 40->145    + HTD3M 30->53      + HTD3M 20->72
 = J1 (36.25:1)   = J2 (88.33:1)      = J3 (36:1)
```

Each axis therefore has two position sensors:

1. The motor-side encoder inside the Makerbase driver (MT6816, 16384 counts per motor turn). The driver uses it for its own closed loop. The firmware reads it with command `31H`.
2. The joint-side AS5600 (4096 counts per joint turn), read by the firmware through the multiplexer.

The motor encoder is very fine but sits upstream of the gearbox and belt, so it cannot see backlash or slip. The joint encoder sees the true output but is coarse and less accurate. Most of the firmware's logic is about combining the two. This dual-encoder (*double capteur*) arrangement is the central design idea of the section.

::: pitch
**How to say it in the interview (30 s).** "The main ESP32 is a supervisor, not a motor controller. Each stepper has a Makerbase closed-loop driver that runs FOC at 10–20 kHz on its own motor encoder. My firmware sends it position and speed orders over CAN at 500 kbit/s. It also reads an AS5600 magnetic encoder on each joint through an I2C multiplexer, because the motor encoder can't see the 1.7° of backlash on J1 or a belt slip. It runs three motion modes: single-axis jog to teach limits, coordinated `bouge` moves with a correction from the joint encoder at the end, and a 50 Hz stream mode for the web app. Above all it enforces the safety rules: limits compiled in, motors always held, nothing moves before a self-test passes."
:::

## 2. ESP32 platform and program structure

### 2.1 Hardware and framework

- **Chip**: ESP32 (WROOM-32 class) on a 30-pin DevKit. It has two Xtensa LX6 cores at up to 240 MHz. USB goes through a CH340 USB-UART bridge (`FIRMWARE_PLAN.md:205`). Pins: CAN TX GPIO4, CAN RX GPIO5, SDA GPIO21, SCL GPIO22 (`firmware/include/config.h:10-13`).
- **Peripherals used**:
  - **TWAI**, Espressif's CAN 2.0 controller ("Two-Wire Automotive Interface"), used through the ESP-IDF driver `driver/twai.h`.
  - **I2C0**, through Arduino `Wire`.
  - **UART0**, through the CH340, for the PC link.
  - **NVS** flash (non-volatile storage), through Arduino `Preferences`, to store zeros and limits.
  - Wi-Fi and Bluetooth are not used.
- **Toolchain**: PlatformIO, `framework = arduino`, `platform = espressif32` (`firmware/platformio.ini:6-11`). The installed package is Arduino-ESP32 2.0.17 on ESP-IDF 4.4, which is why the old `twai_driver_install()` API is available. The platform version is **not pinned** in `platformio.ini`, so a future `uvx platformio` could pull a different core. That is worth fixing for reproducibility.
- **Flashing**: `uvx platformio run -t upload --upload-port /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0` (`GUIDE_UTILISATION.md:356`). The `by-id` name is used because `ttyUSB0` and `ttyUSB1` swap between the two boards.

### 2.2 Program structure: a single "super-loop", no application tasks

The firmware creates **no FreeRTOS task of its own**. Arduino's `loopTask` (priority 1, core 1 by default) calls `loop()` again and again:

```cpp
void loop() {                                   // firmware/src/main.cpp:410-430
  static String ligne;
  while (Serial.available()) {                  // 1. build a text line
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (ligne.length() > 0) {
        traiter(ligne);                         // 2. run the command (may block)
        coherenceReference();                   // 3. new motor/encoder reference
      }
      ligne = "";
    } else if (ligne.length() < 80) ligne += c;
  }
  static uint32_t prochain = 0;
  if ((int32_t)(millis() - prochain) >= 0) {    // 4. every 500 ms
    prochain = millis() + SURVEILLANCE_MS;
    surveiller();                               //    boards present? coherence at rest
  }
  delay(5);
}
```

- **Long operations block on purpose.** A coordinated move (`bouge`), a jog step and stream mode (`flux`) are `while` loops inside `traiter()`. While one of them runs, `loop()` does not come back. Each of these loops polls `Serial.available()` itself, and **any character received stops the motion** (`mouvement.cpp:94-97`, `jog.cpp:80-83`). Stream mode parses its own lines instead (`flux.cpp:121-162`).
- **What still runs in the background**:
  - the TWAI driver's interrupt, which fills a 32-frame receive queue (`mks_can.cpp:22`);
  - the UART driver's interrupt (256-byte RX buffer);
  - FreeRTOS idle tasks.
- **Timing comes from `millis()` deadlines**: `prochain` in `loop()` and in `flux.cpp:165-172`. These are absolute deadlines (the next tick is `prochain += period`), so the period does not drift. If the loop falls more than 4 periods behind, it skips ahead instead of bursting to catch up (`flux.cpp:172`).

::: why
**Why a super-loop and not FreeRTOS tasks.** The October research note (`software/research/firmware_host.md:31-60`) recommended pure ESP-IDF with pinned tasks (100 Hz control task, CAN task, I2C task, safety task) and a binary COBS+CRC protocol at 921600 baud. The implementation took a simpler route for bring-up speed and traceability:

- One thread of control means no shared-state races and no mutexes.
- Every bus transaction happens in a known order, and the code reads top to bottom like the procedure it implements.
- Stream mode needs 50 Hz. A cycle measured at 11 ms (`JOURNAL_2026-11-24_25.md`, "Hors de cause") fits in 20 ms without a scheduler.

The cost:

- Nothing else can happen during a blocking move. For example, the at-rest coherence check does not run during a move.
- An I2C or CAN timeout delays the whole cycle (up to 30 ms CAN, 50 ms I2C).

This is a deliberate deviation from the research note, and a good thing to defend in an interview: "simplest structure that meets the measured timing; I know what I'd change if I needed 200 Hz."
:::

### 2.3 Timing budget (stream-mode cycle)

The 11 ms is measured. The breakdown below is **my estimate** from bus arithmetic, not measured per item.

| Item | Per cycle | Estimate | Comment |
|---|---|---|---|
| CAN: `31H` read ×3 | request DLC 2 (63–75 bits) + reply DLC 8 (111–135 bits) | 0.35–0.4 ms wire ×3 + driver latency | latency of the MKS board not documented in the repo |
| CAN: `F5H` order ×3 | DLC 8 + ack DLC 3 | ~0.35 ms wire ×3, wait for ack ≤ 6 ms each (`FLUX_ATTENTE_CAN_MS`) | |
| I2C: 3 encoders at 100 kHz | mux write + STATUS + RAW ANGLE + AGC ≈ 15 bytes ≈ 135 bit-times | ≈ 1.5–2 ms each, ≈ 5 ms total | the largest single cost |
| Total measured | | **11 ms** of the 20 ms period | `JOURNAL_2026-11-24_25.md` |
| Serial output | `D;` line ≈ 115 B every cycle + `T;` line every 2 cycles | 115 B at 115200 baud = **10 ms of wire time** | not included in the 11 ms, see pitfall |

::: pitfall
**Hidden cost: printing.** `dureeCycle` is computed (`flux.cpp:264`) *before* the `D;` and `T;` lines are printed (`flux.cpp:266-281`). In Arduino-ESP32 2.0.17, `HardwareSerial` has **no TX ring buffer by default** (`_txBufferSize(0)`), only the 128-byte hardware FIFO. So once the FIFO is full, `Serial.println` blocks until bytes leave at 115200 baud (about 87 µs per byte).

Per 40 ms the board sends 2 × 115 B + ~45 B ≈ 275 B. That is about 24 ms of wire time, or 60 % of the link. The reported cycle time therefore **understates** the real loop time. The schedule still holds because 11 ms + print time stays under 20 ms on average. Two easy fixes exist: `Serial.setTxBufferSize()` or a faster baud rate.

This is my reading of the code and the core library, not a measurement.
:::

### 2.4 Module map

| File | Role | Key functions |
|---|---|---|
| `include/config.h` | the **only** place for tunable values | axis table `AXES[]` (`:36-53`) |
| `src/mks_can.cpp` | Makerbase CAN protocol | `echanger`, `mksLirePosition`, `mksAllerAbsolu` |
| `src/encodeurs.cpp` | AS5600 via TCA9548A | `encodeurLire` |
| `src/zero.cpp` | zeros and learned limits in NVS, joint angle | `angleArticulation` |
| `src/autodiag.cpp` | self-test | `autodiagnostic` |
| `src/jog.cpp` | single-axis stepping to teach limits | `jogPas`, `jogLimite` |
| `src/mouvement.cpp` | coordinated moves `bouge` / `duree` | `mouvementAller`, `executer` |
| `src/flux.cpp` | stream mode | `fluxExecuter` |
| `src/main.cpp` | command parser, monitoring, holding rule | `traiter`, `surveiller`, `coherenceVerifier` |

## 3. CAN bus from first principles

### 3.1 Physical layer

::: theory
**Background: differential signalling and wired-AND.** CAN (ISO 11898-2, "high-speed CAN") uses a twisted pair, CANH and CANL.

- **Recessive bit (logic 1)**: no node drives the bus. Both lines sit around 2.5 V and the differential voltage is ≈ 0 V.
- **Dominant bit (logic 0)**: a transmitter drives CANH up (≈ 3.5 V) and CANL down (≈ 1.5 V), giving ≈ 2 V differential.

If any node sends dominant, the bus is dominant. This is a **wired-AND** and it is the basis of arbitration and of the ACK slot. Receivers look only at the difference CANH − CANL. Noise coupled equally onto both wires (common mode) cancels, which is why CAN tolerates motor-driver noise well.

**Termination.** A twisted pair has a characteristic impedance of about 120 Ω. A 120 Ω resistor at **each physical end** absorbs the wave so it doesn't reflect. The two resistors also set how fast the bus falls back to recessive: the transceivers only drive dominant, and the resistors pull the lines back together. Off power, you should measure ≈ 60 Ω between H and L (two 120 Ω in parallel). Topology must be a **line** (daisy chain), not a star, because stubs cause reflections.
:::

In this project (sources: `FIRMWARE_PLAN.md:54-59` and `00_LIRE_EN_PREMIER.md`):

- Line topology: transceiver module → J1 → J2 → J3, with two wires per screw on the middle boards.
- 120 Ω at each end; on J3 the resistor is clamped in the terminal with the wires.
- 24 AWG twisted pair.
- **(M)** 54.3 Ω measured between H and L. That is inside the 50–65 Ω usually accepted, but lower than the expected 60 Ω. The repo does not explain why (resistor tolerance? a third terminator on a driver's DIP switch?). Worth checking before the interview.
- Transceiver: SN65HVD230 (3.3 V) on the ESP32 side. The MKS boards use a TJA1051T (`software/research/mks_can.md:32`). Both follow ISO 11898-2, so they work together.

### 3.2 Frame, arbitration, error handling

```text
Classic CAN data frame, 11-bit ID (standard), bits:
 SOF | ID(11) | RTR | IDE | r0 | DLC(4) | DATA(0..64) | CRC(15) | CRC del | ACK slot | ACK del | EOF(7) | IFS(3)
  1      11      1     1     1     4        8*DLC         15         1          1          1        7        3
 total without stuffing = 47 + 8*DLC bits      (DLC 8 -> 111 bits, DLC 2 -> 63 bits)
```

::: theory
**Background: what each field does.**

- **ID (identifier)**: sets the *priority*, not a destination. Every node receives every frame and filters on the ID.
- **Arbitration**: all nodes may start at the same time. Each one sends its ID bit by bit and reads the bus back. A node that sends recessive but reads dominant has lost: it stops and retries later. The lowest ID wins, and the winning frame is not destroyed (non-destructive bitwise arbitration).
- **DLC (data length code)**: the number of data bytes, 0 to 8.
- **CRC-15**: covers the frame. Every receiver checks it.
- **ACK slot**: the transmitter sends recessive there. *Any* receiver that got the frame correctly overwrites it with dominant. A transmitter that sees no ACK counts an error and retransmits. This is why a lone node on a bus (all drivers unpowered) keeps raising its error counter.
- **Bit stuffing**: after 5 identical bits, the transmitter inserts one opposite bit so receivers can resynchronise their clocks. In the worst case this adds about 20 %: an 8-byte frame grows from 111 to 135 bits.
- **Error confinement**: each node keeps a transmit (TEC) and a receive (REC) error counter.
  - Error-active below 128.
  - Error-passive from 128.
  - Bus-off when TEC exceeds 255: the node disconnects itself until it recovers (128 × 11 recessive bits).
  - The "error warning" level is 96.
:::

**How the firmware uses this (`firmware/src/mks_can.cpp`):**

- `canDemarrer()` (`:20-26`) installs TWAI in normal mode with the accept-all filter. Software matches the ID instead. The RX queue is 32 frames.
- `canEntretenir()` (`:39-47`) runs every 500 ms from `surveiller()`:
  - **bus-off**: starts recovery (`twai_initiate_recovery()`);
  - **stopped**: restarts the controller;
  - **more than 2 frames waiting to transmit**: clears the TX queue.

  The last case is what happens when the e-stop or 24 V cut removes every driver: nobody ACKs, so frames pile up. Without the purge, stale orders could go out when power returns.
- `autodiag.cpp:133-139` reports the TEC/REC counters. Above `DIAG_ERREURS_CAN_MAX = 95` it gives a warning. The value is chosen to sit **just below the error-warning limit of 96**.

### 3.3 Bit timing at 500 kbit/s

`CAN_TIMING = TWAI_TIMING_CONFIG_500KBITS()` (`config.h:16`). In this core the macro expands to `{.brp = 8, .tseg_1 = 15, .tseg_2 = 4, .sjw = 3}`. Derivation:

$$f_{TQ} = \frac{80\ \text{MHz (APB)}}{BRP=8} = 10\ \text{MHz} \Rightarrow t_{TQ}=100\ \text{ns}$$

$$N_{TQ} = 1_{\text{sync}} + 15_{\text{tseg1}} + 4_{\text{tseg2}} = 20 \Rightarrow t_{bit} = 2\ \mu s \Rightarrow 500\ \text{kbit/s}$$

$$\text{sample point} = \frac{1+15}{20} = 80\,\%,\quad SJW = 3\ TQ$$

A sample point around 75–87.5 % is the usual target. It leaves time for propagation delay and still gives room to resynchronise. **Why 500 kbit/s**: it is the default `CanRate` of the MKS boards (`mks_can.md:33`), the bus is only a few metres long (500 kbit/s works to roughly 100 m), and the load is low (next paragraph).

**Bus load in stream mode** (my calculation). Per axis and per 20 ms cycle there are four frames:

| Frame | Bits |
|---|---|
| `31H` request, DLC 2 | 63–75 |
| `31H` reply, DLC 8 | 111–135 |
| `F5H` order, DLC 8 | 111–135 |
| ack, DLC 3 | 71–85 |
| **Total per axis** | **356–430** |

×3 axes = 1070–1290 bits per 20 ms ≈ **53–65 kbit/s ≈ 11–13 % of 500 kbit/s**. Bandwidth is not the bottleneck. Latency of the request–reply round trip is.

::: pitfall
**Lesson learned: three boards with the same ID saturate the bus (17 Nov).** All MKS boards leave the factory with CAN ID 1. In the MKS protocol, the reply carries **the same ID as the request** (`mks_can.cpp:4-6`). With three boards on ID 1, each reply looks like a command to the other two, they answer it, and the loop never ends. The bus was saturated.

Fix: set IDs 1, 2, 3 one board at a time in each board's menu, *before* chaining them (`FIRMWARE_PLAN.md:219`, `JOURNAL_2026-11-17_18.md` §1.5).

Interview angle: this is a protocol design weakness (no separate request and response IDs, unlike CANopen's COB-IDs), not a wiring fault.
:::

## 4. The MKS SERVO CAN protocol as implemented

### 4.1 Frame layout and checksum

```text
CAN ID  = board ID (1, 2 or 3), standard 11-bit, data frame
DATA    = [ code | payload bytes ... (big-endian) | checksum ]
checksum = (ID + code + payload bytes) & 0xFF      <- 8-bit sum, the ID IS included
reply   = same ID, DATA = [ same code | status/data ... | checksum ]
```

The checksum is an application-level check on top of CAN's own CRC-15. It mostly protects against reading a frame for the wrong board or the wrong command. Code (`mks_can.cpp:49-54`, `:58-83`):

```cpp
static bool echanger(uint8_t id, uint8_t code, const uint8_t *donnees, size_t n,
                     uint8_t codeReponse, twai_message_t &rep, uint32_t attenteMs = CAN_ATTENTE_MS) {
  twai_message_t vieux;
  for (int i = 0; i < 32 && twai_receive(&vieux, 0) == ESP_OK; i++) {}   // flush stale frames
  twai_message_t m = {};
  m.identifier = id;  m.data_length_code = n + 2;  m.data[0] = code;
  uint32_t s = id + code;
  for (size_t i = 0; i < n; i++) { m.data[1 + i] = donnees[i]; s += donnees[i]; }
  m.data[1 + n] = (uint8_t)(s & 0xFF);
  if (twai_transmit(&m, pdMS_TO_TICKS(10)) != ESP_OK) return false;
  uint32_t debut = millis();
  while (millis() - debut < attenteMs) {                 // first valid matching reply wins
    if (twai_receive(&rep, pdMS_TO_TICKS(attenteMs < 5 ? attenteMs : 5)) != ESP_OK) continue;
    if (!rep.rtr && !rep.extd && rep.identifier == id && rep.data[0] == codeReponse && sommeValide(rep))
      return true;
  }
  return false;
}
```

Design points:

- **Strictly request/response, one at a time.** There is never more than one outstanding request, so a reply cannot be confused with another, even though request and reply share an ID.
- **Flush before sending.** Up to 32 stale frames are discarded first, for example a late completion message from a previous `F4H`.
- **Timeouts**: `CAN_ATTENTE_MS = 30 ms` for reads and settings (`config.h:17`). `FLUX_ATTENTE_CAN_MS = 6 ms` for the `F5H` ack in stream mode (`config.h:182`), so that one late board cannot wreck a 20 ms cycle.

**Worked example**: absolute move of J2 (ID 2) to +16384 counts (one motor turn) at 60 rpm, acc 236.

```text
data = F5 | 00 3C | EC | 00 40 00 | CS
CS   = (0x02 + 0xF5 + 0x00 + 0x3C + 0xEC + 0x00 + 0x40 + 0x00) & 0xFF = 0x25F & 0xFF = 0x5F
```

Enable on ID 1: `F3 01`, checksum (0x01 + 0xF3 + 0x01) & 0xFF = `0xF5`.

### 4.2 Every command used, and why

| Code | Use in the firmware | Frame (after ID) | Reply interpreted | Where |
|---|---|---|---|---|
| `31H` | read cumulative motor position | `31 CS` | `31` + **int48** big-endian, 16384 counts/motor turn; sign-extended from bit 47 | `mks_can.cpp:104-113` |
| `3AH` | is the motor enabled (held)? | `3A CS` | 1 = enabled | `:115-120`; used by monitoring, self-test, move checks |
| `3EH` | stall protection triggered? | `3E CS` | 1 = stalled | `:122-127`; self-test error |
| `40H` | version, calibration, board type | `40 CS` | byte1: high nibble = calibrated, low nibble = type (2 = 42D, 4 = 57D); bytes 2–4 version | `:92-102`; reply is **7 bytes**, not 5 as the research note said (`FIRMWARE_PLAN.md:220`) |
| `00H`+`82H` | read back working mode | `00 82 CS` | `82 mode`; must be 5 = SR_vFOC | `:130-137` |
| `00H`+`83H` | read back current ceiling | `00 83 CS` | `83 mA_hi mA_lo` | `:148-155` |
| `83H` + `00` | set current ceiling **without saving** | `83 hi lo 00 CS` | 2 = set not saved (1 accepted too) | `:141-146`, only via `courant J1` |
| `F3H` | enable / release the motor | `F3 01` / `F3 00` | 1 = OK | `:157-161`; `libre`, `tiens`, `jog` start |
| `84H` | microstep subdivision | `84 n CS` | 1 = OK | `:180-187`; `microstep` command |
| `F4H` | relative move in encoder counts | `F4 spd_hi spd_lo acc rel(int24) CS` | 1 = started (then 2 = done, if the board sends it) | `:189-199`; jog and `bouge` |
| `F5H` | absolute move, **updatable on the fly** | `F5 spd_hi spd_lo acc abs(int24) CS` | 1 started, 2 done, 5 sync; 0 fail, 3 end-limit | `:226-238`; stream mode |
| `F7H` | immediate stop, motor stays enabled | `F7 CS` | 1 = OK | `:220-224`; every abort |

Not used, and why:

- `92H` (set zero): the zero lives on the joint encoder, not the motor.
- `8CH` (response mode): the default ack + completion is kept.
- `98H` (heartbeat watchdog): it would "emergency-stop" on silence. The firmware's own silence timeout does that in stream mode.
- `96H` (vFOC PID gains): the manual advises against touching them. They are now a lead for the J1 oscillation.
- Speed mode `F6H`.
- `mksAttendreFin` (`:201-218`) waits for the completion frame. It is **dead code** now: J2's board stopped sending its completion message on 18 Nov (`FIRMWARE_PLAN.md:370`), so completion is now detected by polling `31H`.

### 4.3 Speed, acceleration and position encoding

**Speed field** (12 bits, in rpm; bit 7 of the first byte would be a direction bit): `(v >> 8) & 0x0F, v & 0xFF` (`mks_can.cpp:193`). The direction bit is always 0. Direction comes from the **sign of the int24 position**, which works for `F4H` and `F5H` (tested in bring-up 02 and 05).

**Microstep scaling of speed.** The manual says the speed field is "calibrated at 16 microsteps". `vitesseEnvoyee()` (`:170-176`) therefore multiplies by `subdivision/16`:

```cpp
uint32_t v = ((uint32_t)trMin * ms + 8) / 16;  // ms = subdivision of that board, default 16
```

At 16 microsteps this is the identity. The scaling was added after a 64-microstep trial made J3 lag 5°, and it was **never validated** (`JOURNAL_2026-11-24_25.md`, "Ce qui a été raté"). The manual contradicts itself for 32/64 (`mks_can.md:115, 279`). The array `subdivisionDe[]` is **not read back at boot** (`:167`). If the ESP32 resets while a board is at 64 microsteps, the firmware will assume 16 again. Today every board is at 16, so this is harmless.

**Acceleration byte `acc`** (from the manual, `mks_can.md:117-129`). If `acc ≠ 0`, the board changes speed by 1 rpm every $(256-acc)\times 50\ \mu s$:

$$\text{ramp} = \frac{1\ \text{rpm}}{(256-acc)\cdot 50\ \mu s} = \frac{20000}{256-acc}\ \text{rpm/s}$$

| acc | Ramp | Used for |
|---|---|---|
| 2 | 78.7 rpm/s (0 → 60 rpm in 0.76 s) | `MVT_ACCELERATION`, `JOG_ACCELERATION`: the gentlest ramp |
| 236 | 1000 rpm/s | `FLUX_ACCELERATION` (stream mode) |
| 0 | no ramp | never used yet; candidate for the J1 investigation |

**Positions**: 16384 counts per motor turn (MT6816 14-bit). `F4H`/`F5H` use **signed int24**: ±8 388 607 counts = ±512 motor turns ≈ ±5085° of J1. `31H` returns **int48** and needs manual sign extension (`if (v & 0x800000000000ULL) v |= 0xFFFF000000000000ULL;`, `:110`). The `31H` counter is relative to **board power-up**. It restarts at 0 whenever the 24 V returns, which is why `surveiller()` invalidates the coherence reference when a board reappears (`main.cpp:123`).

### 4.4 Sign conventions: `signeLecture` and `signeEncodeur`

**(M)** Bring-up showed three independent signs (`FIRMWARE_PLAN.md:229-232`, `:282-286`):

- On ID 3 (J3), a positive order turns the shaft the same way as on ID 2, but `31H` **counts the other way**. Orders, relative or absolute, are consistent with each other. Only the *reading* is inverted. Hence `signeLecture = -1` for J3 (`config.h:52`).
- The AS5600 of J1 and J3 counts opposite to a positive motor order, hence `signeEncodeur = -1` for them, +1 for J2.

Convention used everywhere:

- motor position in "order scale" = `signeLecture × 31H`;
- joint angle = `signeEncodeur × (raw − zero) × 360/4096`;
- positive angle = direction of a positive motor order (J1 counter-clockwise seen from the top, J2 and J3 "the arm goes down", `GUIDE_UTILISATION.md:237-239`).

::: why
**Why signs in a table instead of fixing wiring.** The cause of J3's inverted reading was never found (possibly the `Dir` menu setting, `FIRMWARE_PLAN.md:232`). Measuring it and storing it as data is safer than guessing. One table row per axis (`struct Axe`, `config.h:25-34`) holds ID, board type, encoder channel, gear ratio, both signs and the ceiling. Adding or remapping an axis therefore touches only data.
:::

## 5. Closed-loop stepper drivers (MKS SERVO42D / 57D)

::: theory
**Background: from open-loop stepper to closed-loop "servo stepper".**

- **The motor**: a hybrid stepper with 200 full steps per turn (1.8°) has 50 rotor pole pairs. One electrical cycle is 7.2° mechanical.
- **Microstepping**: an open-loop driver feeds the two phases currents $I_A = I\cos\theta_e$ and $I_B = I\sin\theta_e$. It advances $\theta_e$ in small increments, for example 16 microsteps per full step = 3200 per turn. The rotor follows the field. But if the load torque exceeds what the field can give (the pull-out torque, which falls with speed), the rotor slips a whole electrical cycle (7.2°) and **the driver never knows**: a missed step.
- **Closed loop with field-oriented control (FOC)**: a magnetic encoder on the back of the shaft measures the rotor angle. The driver applies the current vector 90° electrical ahead of the measured rotor position, the angle that gives the most torque. It sets the current *magnitude* with a current loop, driven by speed and position loops. Torque now matches the load. Error is corrected instead of accumulated. At light load the current, and so the heating, drops.

**MKS SERVO42D/57D** (manual, `mks_can.md:81-92` and `:196-198`):

- MT6816 14-bit encoder (16384 counts per turn).
- Torque loop at 20 kHz, speed and position loops at 10 kHz.
- Mode `SR_vFOC` (= 5): "serial/CAN bus, closed-loop FOC", up to 3000 rpm. The current is **self-adaptive up to the ceiling `Ma`**.
- `Hold Ma` (holding-current percentage) has **no effect** in vFOC (`FIRMWARE_PLAN.md:376`).
- Each board must be calibrated once (`Cal`, motor unloaded). The self-test checks the calibrated flag of `40H`.
:::

**What this means for the firmware.** The ESP32 never closes a fast loop. It sends a target (relative `F4H`, or absolute `F4H`/`F5H`) with a speed and a ramp, and the board does trajectory generation and servoing. In `SR_vFOC`, the boards **lock (enable) the motor as soon as 24 V is applied** (`FIRMWARE_PLAN.md:234`). That fact is the basis of the holding rule (section 11).

**Microstepping in this project.** With `F4H`/`F5H` the position unit is encoder counts, so the microstep setting does not change positions, only the meaning of the speed field (§4.3). The boards run at the factory 16. The `microstep` command (`main.cpp:246-264`) was added for the J1 jitter investigation.

**(M)** Sending `84H` made J1–J3 drift by 2–3° (`GUIDE_UTILISATION.md:284`). The arm must be supported first. Plausible explanation, not verified: the board re-initialises its driver stage.

**Currents (M)** (`FIRMWARE_PLAN.md:211-215`, `:370`, `GUIDE_UTILISATION.md:229`):

| Board | Ceiling `Ma` |
|---|---|
| J1 42D | 1600 mA, factory |
| J2 57D | raised by Jibs to **5200 mA**, the board maximum |
| J3 57D | 3200 mA, factory |

::: why
**Why the firmware does not set the current (rule in `LLM_HANDOFF_firmware/CLAUDE.md`).** Current is a *hardware protection* setting:

- It depends on the motor rating (unknown for the J1 NEMA17, to be read on its label), on heating and on the board's maximum.
- If it lives in the board's own menu, set by hand by the person standing at the arm, a firmware bug or a test script cannot over-drive a motor.
- It also survives any reflash.

**Contradiction to know about.** On 24 Nov a `courant J1 <mA>` command was added (`main.cpp:293-311`). It sends `83H` with the "don't save" flag, J1 only, bounded to 800–3000 mA. Raising J1 from 1600 to 3000 mA **did not change** the oscillation (`JOURNAL_2026-11-24_25.md`). The value reverts at the next 24 V cycle. Present it honestly: "a temporary, bounded, non-persistent experiment hook; the rule is that the persistent current is set in the menu."
:::

::: pitfall
**Stall protection could violate the holding rule.** The MKS manual says that when stall protection (`88H`) or position-deviation protection (`9DH`) trips, the board **releases the shaft** (`mks_can.md:171-181`). On J2 that means the arm falls. The firmware does not enable these protections. It only *reads* the stall flag `3EH` and reports it as a self-test error. Whether they are disabled in each board's menu is **not documented in the repo**: Jibs should check before the interview.
:::

**Why the arm falls when power is cut.** J2 and J3 drop on 24 V loss (`GUIDE_UTILISATION.md:28`). Planetary gearboxes of 10:1 and 50:1 followed by toothed belts are **backdrivable**: the gravity torque at the joint, divided by the ratio and the efficiency, still exceeds the unpowered motor's detent torque. A worm gear or a spring-applied brake would hold. Neither is fitted. No software can hold a joint whose motor has no power.

## 6. AS5600 joint encoders and TCA9548A multiplexer

### 6.1 How an AS5600 measures angle

::: theory
**Background: Hall effect and a magnetic angle sensor.**

- **Hall effect**: a current $I$ through a thin conductor in a perpendicular field $B$ gives a transverse voltage $V_H = \frac{IB}{nqt}$.
- **AS5600**: integrates an array of Hall plates under a diametrically magnetised disc magnet glued to the end of the shaft. Rotating the magnet makes the field component on each plate vary as a sine/cosine of the shaft angle. Two orthogonal signals $\sin\phi$ and $\cos\phi$ come out, and an on-chip CORDIC computes $\phi = \operatorname{atan2}(\sin, \cos)$ as a **12-bit** value: 4096 counts per turn, 0.0879° per count.
- **AGC (automatic gain control)**: adjusts the front-end gain so the signal amplitude stays constant.
  - **High AGC = weak field (magnet too far).**
  - **Low AGC = strong field (too close).**
  - At 3.3 V the AGC runs from 0 to 128. The datasheet asks you to set the air gap so that AGC sits mid-range. The project's target is 40–90 (`GUIDE_UTILISATION.md:320`).
- **STATUS register bits**: MD (magnet detected), ML (field too weak), MH (field too strong).
- **Error sources**: eccentricity (magnet off-axis) and tilt cause an error that is mostly a **sine with one period per turn**. This is far larger than one LSB (`as5600_calibration.md:50-60`). Ratiometric atan2 makes the sensor tolerant to field *strength*, but not to field *geometry*.
:::

**Registers read** (`encodeurs.cpp:5-6`, `:30-48`): `0x0B` STATUS, `0x0C–0x0D` RAW ANGLE (12 bits), `0x1A` AGC. Each read first writes the channel mask to the mux at 0x70, then does three register reads (write register address, repeated start, read).

```cpp
Wire.beginTransmission(ADR_MUX);  Wire.write((uint8_t)(1 << canal));         // select channel 5, 6 or 7
bool ok = Wire.endTransmission() == 0 && lireReg(0x0B, 1, etat) && lireReg(0x0C, 2, brut) &&
          lireReg(0x1A, 1, gain);
lecture.brut = brut & 0x0FFF;
lecture.aimant = !(etat & 0x20) ? Aimant::NonDetecte : (etat & 0x10) ? Aimant::TropLoin
               : (etat & 0x08) ? Aimant::TropPres : Aimant::Ok;
```

::: why
**Why RAW ANGLE and a software zero.** RAW ANGLE is not affected by the chip's ZPOS/MPOS registers, which can only be burned a limited number of times (OTP). The zero is a 12-bit number stored in the ESP32's NVS instead (`zero.cpp`), so it is reversible as many times as needed. That mattered: zeros were redone at least four times in two weeks because the magnets moved. The chip's CONF register (hysteresis, filters) is **never written**, so factory defaults apply. The research note suggested HYST off and software filtering (`as5600_calibration.md:154-155`). That is a possible improvement, never tried.
:::

### 6.2 Where the encoder sits: joint side, ratio 1:1

The AS5600 reads **the joint itself** ("4096 points par tour d'articulation", `config.h:61`). There is no ratio between encoder and joint. The ratio is between motor and joint:

| Axis | Chain | Design ratio `reduction` | Motor counts per joint degree | Joint deg per AS5600 count | Joint deg per motor count |
|---|---|---|---|---|---|
| J1 | 10:1 planetary × GT2 145/40 | **36.25** | 1649.8 | 0.088 | 0.00061 |
| J2 | 50:1 planetary × HTD3M 53/30 | **88.33** | 4020.0 | 0.088 | 0.00025 |
| J3 | 10:1 planetary × HTD3M 72/20 | **36** | 1638.4 | 0.088 | 0.00061 |

(`config.h:42-52`)

::: pitfall
**Lesson learned: measured ratio vs design ratio.**

1. On 17–18 Nov the ratios were first **measured with the encoder** over small moves: 37.2 / 87.2 / 37.8.
2. With J3 = 37.8, a 95° move of J3 left a 7° disagreement between motor and encoder, and the demo stopped at the 15th move (`FIRMWARE_PLAN.md:535-537`).
3. The fix was the **design ratio**, 10 × 72/20 = 36, confirmed from the assembly guide and Jibs's memory. The disagreement fell to 2.4° (`FIRMWARE_PLAN.md:551`).
4. The 24 Nov sweep later confirmed **36.22 for 36.25 (J1) and 36.06 for 36 (J3)**, better than 0.2 %.

Lesson: trust exact-by-construction numbers (tooth counts) over a measurement made with a sensor whose accuracy you haven't characterised, here a magnet too far away. Measuring over 28° with a ±1-count sensor gives ±1–3 %.
:::

### 6.3 Why a multiplexer, and how it is used

- **Problem**: the AS5600 has a **fixed I2C address 0x36**. Three of them on one bus would answer together.
- **Solution**: TCA9548A at 0x70 (A0 = A1 = A2 = GND). Writing one byte with bit *n* set connects downstream channel *n* to the main bus (`as5600_calibration.md:133-134`).
- **(M) Channels actually used: 5, 6, 7** for J1, J2, J3 (`FIRMWARE_PLAN.md:39`). The plan said 0, 1, 2. The mapping was found by turning each joint by hand during bring-up 03.

Alternatives (worth knowing):

| Alternative | Trade-off |
|---|---|
| AS5600L (programmable address) | different part to buy |
| AS5600 analog OUT pin into the ESP32 ADC | the ESP32 ADC is noisy and non-linear |
| PWM output | slow |
| A second hardware I2C controller | still only 2 controllers for 3 sensors |
| SPI encoders (AS5048A, MT6816) | more wires over 1.5 m of cable |

**Electrical (M)** (`FIRMWARE_PLAN.md:40-41`, `:252`):

- Cable lengths: 0.35 m (J1), 1.2 m (J2), 1.5 m (J3). SDA twisted with GND, SCL twisted with 3.3 V.
- Pull-ups of 2.2–2.7 kΩ on each downstream channel.
- **100 kHz** (`I2C_HZ`, `config.h:18`) rather than 400 kHz because of cable capacitance.
- `Wire.setTimeOut(50 ms)` (`config.h:19`).
- Result: **0 failed reads in 324** (bench), **134** (moving), **2160** (validation series).

::: pitfall
**No I2C bus-recovery.** A slave that holds SDA low after a glitch is the classic I2C lock-up. The firmware relies on the 50 ms Wire timeout and counts failures, but it has no 9-clock bus-clear and does not reset the mux (the RESET pin is not wired to a GPIO). It has never been needed so far.
:::

### 6.4 From raw count to joint angle: wrap, no multi-turn

`zero.cpp:45-52`:

```cpp
int32_t d = (int32_t)brut - (int32_t)valeur[axe];   // raw - zero, in counts
if (d > 2048) d -= 4096;                             // shortest way round: d in [-2048, 2048]
if (d < -2048) d += 4096;
degres = AXES[axe].signeEncodeur * d * 360.0f / 4096.0f;
```

- **Single-turn, absolute.** At power-up the angle is known immediately, with no homing. That is the main reason for a joint-side absolute sensor.
- **No unwrapping or multi-turn counting.** Every joint travels less than 360° (J1 −97° to +106°). The modulo-4096 difference is folded into ±180°, so ±180° is ambiguous. Hence `ZONE_MORTE_DEG = 178°` (`config.h:94`): jog refuses any target beyond ±178° (`jog.cpp:125-128`).
- **Filtering**: none on the main path. What exists:
  - the chip's internal default filter;
  - averaging: 20 reads to take a zero (`main.cpp:193-211`), 5 reads at stream entry (`flux.cpp:84-93`);
  - 3 retries per read in jog and moves (`mouvement.cpp:7-13`);
  - in stream mode, a **jump rejection**: a reading more than 3° away from the previous one is discarded (`FLUX_SAUT_ENCODEUR_DEG`, `flux.cpp:200`);
  - a stability check at rest: ≤ 6 counts over 20 reads (`DIAG_ECART_MAX`, `config.h:63`).

### 6.5 Magnet distance: too far, then too close

**(M)** History (`FIRMWARE_PLAN.md:43`, `:254`; `GUIDE_UTILISATION.md:310-320`; `JOURNAL_2026-11-24_25.md`):

| Date | J1 | J2 | J3 | Note |
|---|---|---|---|---|
| 17 Nov | ML, AGC 128 | ML, AGC 128 | ML, AGC 128 | **too far**; J1 gap 8 mm vs ~1.5 mm target |
| 23 Nov (longer holders: +5 / +2 / +2 mm) | AGC 5–7 | 6–7 | 2 | **too close** |
| 24 Nov | 5 | 7 | **72** | J3 magnet moved, zero redone (3711) |

Shorter holders are being printed (`GUIDE_UTILISATION.md:318`). After any magnet change the **zero must be retaken**, because the zero is a raw count that depends on where the magnet sits angularly on the shaft.

::: pitfall
**Lesson learned: a zero that moves by itself.** On 24 Nov the J2 zero was **wrong by 25°** (`GUIDE_UTILISATION.md:231`). Either the zero of the 23rd was taken with the arm not straight, or the J2 magnet cap turned on its shaft. Software cannot detect this: the encoder is the only absolute reference. And because learned limits are stored **relative to the zero**, a wrong zero shifts every limit by the same amount on the real arm. Hence the project rule "check the zero by eye before moving towards the limits" (skill `zeros-et-limites`).
:::

### 6.6 Calibration: zero, sweep, and the planned correction table

1. **Zero** (*zéro*): straight-arm reference pose, motors held, arm brought straight with the arrow keys, then `zero`. The firmware averages 20 reads and refuses if the spread is more than 6 counts (`main.cpp:183-221`). The value goes to NVS (`zero.cpp:33-43`) and survives power cycles and reflashes.
2. **Sweep** (*balayage des encodeurs*, `tools/balayage_encodeurs.py`): each axis goes across its whole range in 5° steps (2° in the last 20°), up then down, the other axes at zero. At each step the tool records the motor angle (31H × 360 / 16384 / ratio) and the encoder angle. From the error $e(\theta) = \theta_{enc} - \theta_{mot}$ in both directions it derives:
   - **backlash** = $e_-(\theta) - e_+(\theta)$;
   - **ratio error** = slope of the line fitted to the mean;
   - **encoder accuracy** = residual after removing that line (`balayage_encodeurs.py:208-236`).
3. **(M)** Results of 24 Nov (`logs/balayage_encodeurs/2026-11-24_01h12/rapport.md`):

| Axis | Backlash | Encoder accuracy (line removed) | Ratio seen |
|---|---|---|---|
| J1 | 1.73° mean (0.97–2.10) | 0.71° worst, 0.31° RMS | 36.22 |
| J3 | 0.22° mean | 0.91° worst, 0.40° RMS | 36.06 |
| J2 | ≈ 3°, a step when the arm crosses vertical (gravity flips the backlash side) | ≈ 0.9° | not conclusive |

4. **Planned, not done**: a per-axis correction table (*table de correction*) in the firmware, built from the mean of the two directions (`A_FAIRE.md`, "Étalonnage logiciel des encodeurs").

::: theory
**Background: why averaging the two directions separates backlash from encoder error.** Eccentricity error is a function of *angle only*: the same in both directions. Backlash is a function of *direction*: the output lags the motor by $\pm b/2$ depending on which flank is in contact. So:

$$e_+(\theta) = \epsilon(\theta) - b/2, \qquad e_-(\theta) = \epsilon(\theta) + b/2$$

$$\Rightarrow\ \epsilon(\theta) = \tfrac{1}{2}(e_+ + e_-),\quad b = e_- - e_+$$

This breaks on J2, where gravity, not direction, decides which flank is loaded.
:::

## 7. Zero and limits: `zero.cpp` and `jog.cpp`

**Two kinds of joint limit:**

- **Ceiling** (*plafond*), compiled in `config.h:50-52`:
  - J1 ±180°, decided by Jibs;
  - J2 ±95° and J3 ±130°: first contact between two parts in the CAD, minus 5° (`config.h:38-41`).
  The ceiling cannot be changed without a reflash.
- **Learned limits** (*limites apprises*): taught with the arrow keys, stored in NVS (`zero.cpp:57-68`), **5° inside** the position shown (`MARGE_LIMITE_DEG`, `config.h:96`; `jog.cpp:182`). The `limites <axe> <min> <max>` command can restore noted values. It refuses anything outside the ceiling, and requires min < 0 < max (`main.cpp:284-286`).

**Values in force (M)** (`GUIDE_UTILISATION.md:235-239`):

| Axis | Zero | Low limit | High limit |
|---|---|---|---|
| J1 | 3566 | −97.48° | +106.09° |
| J2 | 3861 | −94.49° | +94.58° |
| J3 | 3711 | −121.56° | +117.87° |

J2 and J3 limits must be re-checked because their zeros changed.

**The jog session** (*séance pas à pas*, `jog.cpp`): one axis at a time; `jog J2`, then `pas <deg>` (at most 45°), `va <deg>`, `limite min|max`, `fin`.

- `jogDebut` requires a passing self-test, a defined zero and a readable encoder, and it enables the motor (`:34-48`).
- Jog respects **only the ceiling**, not the learned limits (`ciblePermise`, `:119-130`), because it is the tool used to *teach* them.
- **End-stop detection** (`executer`, `:132-160`) after each step, two checks:
  1. **Motor side, insensitive to backlash**: the motor stopped progressing for 1.5 s before its target (`BLOCAGE_MS`), or covered less than 50 % of the order (`BUTEE_FRACTION`).
  2. **Joint side**, only for steps larger than twice the tolerated backlash (2 × 2.5°): the encoder moved less than 50 % of (step − backlash).
- On a stop, that direction is **forbidden** (`sensBloque`) until a step in the other direction succeeds.
- **Completion by polling, not by the board's message**: every 50 ms the firmware reads `31H`. It counts the step as done when the motor is within 200 counts of its target (`ARRIVEE_TOLERANCE`, 0.12° of J1 joint) **and** has moved less than 20 counts since the last poll (`ARRET_TOLERANCE`, about 1.5 rpm).

::: pitfall
**Three false end-stop alarms, three different causes** (`JOURNAL_2026-11-17_18.md`, "Erreurs"):

1. J1 backlash made the joint look stuck after a reversal.
2. J2's board stopped sending its completion message.
3. Friction on the J4 servo, on the other board.

Each fix made the detector more physical: check the motor side first, then the joint side only beyond the backlash; stop trusting a message that is optional.
:::

## 8. Coordinated moves: `bouge` (`mouvement.cpp`)

**Command**: `bouge <j1> <j2> <j3> [t=<s>]`, where `=` leaves an axis where it is. `duree <j1> <j2> <j3>` runs every check without moving and replies with the minimum duration (`mouvement.h:8-22`). The PC (`tools/bras.py`) asks both boards for their `duree`, takes the larger one and sends the same `t=` to both, so all six axes start and arrive together. **(M)** The two boards finished 0.05 s and 0.25 s apart on a 4.4 s move (`FIRMWARE_PLAN.md:534`).

**Checks before moving** (`mouvementAller`, `:148-172`):

- the self-test passed (`diagOk`);
- the duration is within 0–600 s;
- for each axis that moves: zero defined, encoder readable, both limits learned, target inside the learned limits, motor enabled (`3AH`);
- no jog session open (`main.cpp:316-319`).

**Trapezoidal profile and synchronised arrival** (`:32-48`). Let $d$ be the motor travel in turns, $v$ the cruise speed in turns/s and $a$ the ramp in turns/s². Accelerating to $v$ takes $v/a$ seconds and covers $v^2/2a$; decelerating is symmetric.

If $d \ge v^2/a$ there is a cruise phase:

$$T(d, v) = \frac{d - v^2/a}{v} + 2\frac{v}{a} = \frac{d}{v} + \frac{v}{a}$$

Otherwise the profile is a triangle: $T = 2\sqrt{d/a}$.

To make an axis last exactly $T$, solve $T = d/v + v/a$ for $v$:

$$v^2 - aTv + ad = 0 \Rightarrow v = \frac{a}{2}\left(T - \sqrt{T^2 - 4d/a}\right)$$

This is exactly `vitessePourDuree()` (`:43-48`), rounded up to whole rpm and clamped to 1–60 rpm. The duration used is the largest over the axes (and at least the requested `t=`).

**Worked example (J2 from 0 to 30°)**:

- $d = 30/360 \times 88.33 = 7.36$ turns.
- $v = 60$ rpm = 1 turn/s.
- $a = 78.74/60 = 1.312$ turns/s².
- $d > v^2/a = 0.76$ turn, so there is a cruise phase: $T = 7.36 + 0.76 = 8.12$ s.
- **(M)** The real move took 9.3 s (`FIRMWARE_PLAN.md:434`). That adds two 200 ms settling pauses, one correction pass at 20 rpm and the final reading.

**During the move** (`executer`, `:55-136`):

- Each axis gets a **relative** `F4H`.
- Every 50 ms the firmware reads `31H` and the encoder for every moving axis.
- **All axes stop** (`F7H`) and stay held if:
  - a character arrives on the serial port;
  - a joint goes more than 2° past a learned limit (`LIMITE_TOLERANCE_DEG`);
  - a motor makes no progress for 1.5 s before its target;
  - a board or encoder fails 5 polls in a row;
  - an overall timeout of 6 s + 2 × duration expires.

**Backlash correction at arrival** (`:177-204`). After 200 ms of settling, the error target − encoder is computed per axis:

- above 0.2° (`MVT_CORRECTION_SEUIL_DEG`): a correction move at 20 rpm, at most 2 passes;
- above **5° + 10 % of the travel** (`MVT_CORRECTION_MAX_DEG` + `MVT_CORRECTION_PART`): the firmware refuses to correct and reports "Moteur et encodeur ne sont pas d'accord".

The proportional part was added after the J3 ratio problem: 7° on a 95° move (`config.h:133-138`). So the final position follows the **joint encoder**, but the trajectory follows the motor. **(M)** Final errors on the 18 Nov validation: 0.00 to 0.18° (`FIRMWARE_PLAN.md:429-437`).

::: pitfall
**The arrival correction can hide a slip.** If the transmission slips by a few degrees during a move, the correction silently brings the joint back. That is good for accuracy, but the slip is only *reported* as a large correction value in the `REP` line, not as an event. And the at-rest coherence reference is retaken after every command (`main.cpp:417`). This is part of why the 9.6° slip of J2 during the 24 Nov sweep was not flagged by the firmware (`GUIDE_UTILISATION.md:330`). The PC script now stops on such an event. A firmware-side check, "correction larger than backlash + encoder error ⇒ event", would be a sensible addition.
:::

## 9. Stream mode (`flux.cpp`)

### 9.1 Protocol

From `flux.h:4-18`:

```text
PC -> board  flux                          enter the mode
board -> PC  REP;ok;J1 a, J2 b, J3 c;flux actif, retard 100 ms
PC -> board  c <t_ms> <j1> <j2> <j3>       setpoint for PC-clock time t, every 20 ms, even at rest
board -> PC  T;<t>;<j1>;<j2>;<j3>;<buffer_ms>;<cycle_max_ms>   every 2 cycles (25/s)
board -> PC  D;<t>;<us>;{motor;enc;rest;speed;corr;fail;readtime} x3   every cycle (diagnostic)
PC -> board  stop                          leave; ANY other line also stops (as an error)
board -> PC  REP;ok;...;flux termine (...)  or  REP;refus;...;ARRET : <reason> (...)
```

**Entry checks** (`:66-100`), the same as `bouge` plus:

- the joint must be still: 5 reads within 1°;
- inside the limits (±2°);
- the first setpoint within 2° of the measured position (`FLUX_ECART_DEPART_DEG`).

**Per-setpoint checks** (`:141-153`):

- inside the learned limits;
- the implied speed below 1.25 × the axis maximum + 0.5°/s (`FLUX_SURVITESSE`). For J1 that is 12.9°/s, for J2 5.6°/s;
- duplicate or out-of-order timestamps are ignored.

### 9.2 Buffer, clock sync and interpolation

- **Ring buffer** (*tampon*) of 24 setpoints (480 ms of history; `:16-28`). When full, the oldest is dropped.
- **Clock offset** (`:156-160`). Each received setpoint gives `ecart = local_ms − pc_ms` = clock offset + transmission delay. The firmware keeps the **minimum** seen, so the setpoint that came through fastest defines the offset (a "min filter", as in NTP-like one-way sync). It lets the estimate creep up by 0.002 ms per message (about 0.1 ms/s at 50 Hz, i.e. 100 ppm) so it can follow crystal drift:

  ```cpp
  decalage = calee ? min(decalage + 0.002, ecart) : ecart;
  ```

- **Playback delay** (`FLUX_RETARD_MS = 100`). The board plays the setpoint stream 100 ms in the past: $t_{play} = t_{local} - \text{offset} - 100$. USB and Python jitter up to about 100 ms is absorbed, like a jitter buffer in VoIP. **(M)** 80, 100 and 120 ms gave the same line quality. At 80 ms a few setpoints arrived late (`config.h:153`, `JOURNAL_2026-11-24_25.md` §3).
- **Linear interpolation** between the two setpoints that bracket $t$ (`reference()`, `:32-44`). Before the first setpoint or after the last, the nearest one is held.

### 9.3 The tracking law, derived

Problem: the MKS board's absolute move `F5H` runs its own trapezoid **to a target and stops there**. If you send each interpolated point as a target every 20 ms, the motor accelerates, brakes, arrives and waits: stop-and-go. The trick is to **always aim ahead** and to control the *speed* explicitly:

$$\text{target}_i = r(t + 60\,\text{ms}) + \delta_i$$

$$v_i = \underbrace{\frac{r(t+20\,\text{ms}) - r(t)}{0.02}}_{\text{feed-forward}} \;+\; \underbrace{K_s\,\big(r(t) + \delta_i - \theta_{mot}\big)}_{\text{motor-side P},\ K_s = 6\ \text{s}^{-1}}$$

$$\delta_i = \underbrace{(\theta_{mot,0} - \theta_{enc,0})}_{\text{offset at entry}} + c_i,\qquad c_i \mathrel{+}= K_c\,(r(t) - \theta_{enc})\,\Delta t \quad (K_c = 2\ \text{s}^{-1},\ \text{dead band } 0.1°)$$

Where:

- $r(t)$ is the interpolated setpoint;
- $\theta_{mot}$ is the motor position converted to joint degrees ($31H \times$ sign $/$ counts-per-degree);
- $\theta_{enc}$ is the joint encoder angle.

There are three nested ideas:

1. **Inner loop**: the MKS board servoing the motor at 10 kHz.
2. **Middle loop, in the ESP32**: velocity = feed-forward + P on the *motor* position error. The time constant is $1/K_s \approx 167$ ms. The target is 60 ms ahead, so the board never reaches it mid-way ("Le moteur ne rattrape donc jamais sa cible en cours de route", `config.h:157-159`).
3. **Outer slow loop**: an integral term $c_i$ that shifts the motor target until the **joint encoder** agrees with the setpoint. It compensates backlash and ratio error slowly, without fighting the 0.088° quantisation (thanks to the dead band). It is capped at 12°: beyond that, motor and encoder are declared divergent.

Then (`:227-251`):

- if the target is on the other side, speed is set to 0 (`:229`);
- speed is converted to motor rpm: $\text{rpm} = |v| \cdot R / 6$ (joint deg/s × ratio = motor deg/s; ÷ 360 × 60 = ÷ 6);
- it is **slew-limited** to ±3 rpm per cycle (150 rpm/s; `FLUX_PAS_VITESSE_TR_MIN`) and clamped to 60 rpm;
- if the setpoint is not moving and the motor is within 20 counts (`FLUX_BANDE_POINTS`), nothing is sent and the board just holds;
- otherwise `F5H` goes out with acc 236 (1000 rpm/s). The board ramp is fast because the smoothness is already in the setpoints (`config.h:165-169`). A slow ramp would make the board brake before each intermediate target.

**Worked example (J1 at 5°/s)**:

- $r(t+20) - r(t) = 0.1°$, so the feed-forward is 5°/s.
- The motor lags by 0.05° (joint units), so the P term adds 6 × 0.05 = 0.3°/s, giving 5.3°/s.
- rpm = 5.3 × 36.25 / 6 = **32.0 rpm**.
- If the encoder is 0.5° short of the setpoint, the correction grows by 2 × 0.5 × 0.02 = 0.02° per cycle (1°/s).

### 9.4 Exits: always "stop and hold"

The stream stops, sends `F7H` to moving axes (or to all on error) and **keeps them enabled** (`:284-292`) on any of:

- PC silence for more than 400 ms (`FLUX_SILENCE_MS`): "silence du PC";
- any line other than `c ...`;
- a setpoint out of limits or too fast;
- joint more than 2° past a limit;
- **setpoint − encoder > 5°** (`FLUX_ERREUR_MAX_DEG`);
- correction above 12°;
- 5 consecutive incomplete cycles (board silent, encoder unreadable, or jump rejected);
- 5 refusals in a row from a board;
- a motor counter near the int24 range.

The final `REP` line reports cycles, late setpoints and missing acks.

::: pitfall
**Lesson learned: stream mode after a manual move (24 Nov).** After `libre` on J1–J3, a hand repositioning, `tiens` and new zeros, stream mode made J2 drift by −12° over six attempts. The board's safety stops caught every one ("moteur et encodeur divergent de 12 deg", "écart de 5 deg").

Hypothesis, **not proven**: stream mode is the only mode that sends **absolute** `F5H` orders. `bouge` and jog use relative `F4H`. After a hand move with the motor disabled, the board's internal absolute reference may no longer match the `31H` counter that the firmware reads, so `F5H` aims at a target offset by the hand move.

Workaround: cycle the 24 V (arm supported) before stream mode. Possible fix: re-reference the board at `tiens` (`GUIDE_UTILISATION.md:331`).

Good interview point: two modes that look equivalent (relative vs absolute) rely on two different internal references in a black-box driver.
:::

## 10. Self-test and runtime monitoring

### 10.1 `autodiagnostic()` (`autodiag.cpp`)

Runs at boot (`main.cpp:406`), on `diag`, and automatically when all three boards reappear after a power return (`main.cpp:136-140`). It prints one line per element, `DIAG;<element>;OK|AVERT|ERREUR;<detail>`, then `DIAG;fin;...`.

| Element | Error if | Warning if |
|---|---|---|
| Multiplexer | no ACK at 0x70 | |
| Encoder ×3 (`:16-62`) | no reply; magnet not detected; any failed read out of 20; spread > 6 counts (≈ 0.5°) at rest; **zero not defined** | magnet too far or too close (ML/MH) |
| Board ×3 (`:64-120`) | no reply to `40H`; **wrong type** (42D vs 57D: catches an ID set on the wrong board); **not calibrated**; mode ≠ 5 (SR_vFOC); stall flag set; position or enable unreadable | current unreadable; **motor released** (not held) |
| CAN bus | controller not running | TEC or REC > 95 |
| Coherence | (always prints OK: informational, monitoring happens at rest in `main.cpp`) | |

`diagOk = (errors == 0)` (`main.cpp:108`). **Every motion entry point checks it**: `jogDebut`, `mouvementAller`, `fluxExecuter`.

::: why
**Why nothing moves before the self-test passes.** Every motion computation depends on facts the self-test checks:

- the encoder gives the start angle, and a missing magnet means a random angle;
- the zero defines all limits;
- the board ID and type decide which motor turns;
- the mode decides whether the CAN orders are obeyed at all;
- the calibration decides whether the driver's closed loop is valid.

A single wrong fact turns a "move to 30°" into an unbounded or wrong-axis move. The self-test is also **read-only**: it never moves or releases anything, so it is always safe to run.
:::

### 10.2 Background monitoring (`surveiller()`, every 500 ms)

- **Board presence** (`main.cpp:114-141`): `3AH` on each board.
  - If a board disappears: an event, and `diagOk = false`, so all motion is refused.
  - If a board appears: an event saying whether its motor is held or free, and the coherence reference is invalidated (its `31H` counter restarted). When all three are back, the self-test reruns.
  - **It never sends a release** (comment `config.h:68-69`).
- **Coherence at rest** (`coherenceVerifier`, `:89-104`): after each command the firmware stores (motor angle, joint angle). At rest both must change *together*. If $|\Delta\theta_{enc} - \Delta\theta_{mot}| > 3.5°$ (`COHERENCE_ECART_MAX_DEG`, above J2's ≈ 2–3° backlash), the axis is marked `INCOHERENT`, `diagOk = false`, and motion stays blocked until `diag`. Possible causes it would catch: a slipping transmission, a board that lost its counter, a failing encoder.
  - **(M)** 20 s at rest with no false alarm, and the full demo with no trigger.
  - **(I)** Never tested on a real slip (`FIRMWARE_PLAN.md:544`).
- **CAN upkeep**: `canEntretenir()` (§3.2).

## 11. Safety architecture

### 11.1 Layers

```text
 Hardware           e-stop + fuses cut 24 V and 12 V      -> no brake: J2/J3 fall (backdrivable)
 Driver boards      closed loop, current ceiling Ma (menu), lock at 24 V power-up
 Firmware (this)    compiled ceilings, learned limits in NVS, speed cap 60 rpm, self-test gate,
                    holding rule, stop-and-hold on any anomaly, abort on any serial char
 PC tools           height guard, CAD-mesh collision check, both boards' "duree" before any move
 Human              Jibs present, e-stop in reach, explicit order, first move of each axis validated
```

The key property: **safety does not depend on the PC being right.** Every check that keeps the arm inside its envelope is in the firmware. Limits and speeds are compiled in or stored on the board, and no command disables them. A script can only send targets, which the board accepts or refuses.

### 11.2 The holding rule (*règle de tenue*), and how it was born

::: pitfall
**The defining mistake of the project (18 Nov, ~1 am).**

1. The first firmware followed a textbook-sounding rule: "motors disabled at start-up". It sent `F3 00` at boot and periodically.
2. On an ESP32 DevKit, **opening the USB serial port toggles DTR/RTS, which resets the ESP32.**
3. So launching `tools/jog.py` rebooted the board, the boot code released every motor, and **J2 fell** (`FIRMWARE_PLAN.md:337`, `JOURNAL_2026-11-17_18.md` §4).

Lesson: for an axis that carries load and has no brake, "released" is **not** the safe state. The safe state is "stopped and holding". The bring-up programs 04 and 05 still show the old behaviour: "le programme demande aux cartes de libérer les moteurs" (`bringup/04_axe_moteur_encodeur/src/main.cpp:4-6`).
:::

The rule (`FIRMWARE_PLAN.md:339-343`, `main.cpp:4-9`):

1. While 24 V is present, every motor is locked and holds its position.
2. The firmware **never** releases a motor on its own.
3. Nothing moves without an order. "Held" does not mean "moving".
4. On any problem the reaction is "stop and hold", never "release".

How the code enforces it:

- `setup()` sends no motor order: it only *reads* `3AH` (`main.cpp:400-405`).
- Every abort uses `F7H` (immediate stop; the motor stays enabled).
- The only `F3 00` in the firmware is behind `libre <axe>`, which requires **one named axis** (`main.cpp:359-372`). Bare `libre` is refused.
- `tiens` re-enables one axis or all of them. Holding everything is always allowed.
- Jog `fin` leaves the axis held where it is, with no automatic return to 0 (Jibs's choice).

| Situation | Behaviour (`FIRMWARE_PLAN.md:345-359`) |
|---|---|
| 24 V power-up | boards lock the motors; firmware leaves them |
| ESP32 boot or reset | no motor order, self-test, wait |
| PC program crash, USB unplugged | current step ends, everything stays held; stream mode stops after 400 ms of silence |
| End stop / block detected | stop, hold, that direction forbidden |
| Self-test error / board silent | no motion accepted; a powered board keeps holding by itself |
| 24 V cut / e-stop | **no brake: J2 and J3 fall.** No software can help |

### 11.3 E-stop, flashing and resets

- **E-stop**: cuts 24 V and 12 V in hardware. The firmware does not read the e-stop line. It *observes* the result: boards stop answering (event, `diagOk = false`), the CAN TX queue is purged, and bus-off is recovered. When power returns, the boards lock the motors wherever the arm has fallen, `31H` counters restart at 0, the coherence reference is invalidated and the self-test reruns. **(I)** The behaviour on a deliberate e-stop has **never been tested** (`GUIDE_UTILISATION.md:343`).
- **Flash only with 24 V and 12 V off** (Jibs's rule of 18 Nov; exception only on his explicit request, one flash at a time). Reasons:
  - flashing resets the ESP32 (DTR/RTS) and leaves its pins in undefined states during download mode;
  - **(M)** on 24 Nov a flash under power moved J2 from −15.6° to +2.7°, and later the arm fell to horizontal after a cut (`JOURNAL_2026-11-24_25.md`, "Reset de la carte principale");
  - because there is no brake, cutting power means **the arm must be laid down or supported first**.
- **Why a reset might disturb the motors (hypothesis, not proven)**: during an ESP32 reset GPIO4 (CAN TX) is pulled low. Because the SN65HVD230 has no dominant-timeout, it then drives the bus **dominant** continuously, which disturbs the boards. The carrier board adds **R9 = 10 kΩ pull-up on CAN TX** to keep it recessive during reset (`electronics/PCB_HANDOFF_2026-11-20.md:111, 122`). Suggested check: hold EN and measure CANH − CANL (`A_FAIRE.md`). See the **Electronics** section.
- **`microstep`** writes `84H` and made J1–J3 drift 2–3°, so it gets the same precaution: arm supported.
- **Any character stops a move.** `tools/commande.py` reopens the port on every call. **(M)** Two unexplained "arrêté à la demande" stops happened during `bouge` on 24 Nov. Hence the rule "one program per port, nothing sent during a move".

## 12. `config.h`: every important constant

| Constant | Value | Unit | Why / origin |
|---|---|---|---|
| `PIN_CAN_TX/RX` | GPIO 4 / 5 | | wired and validated 17 Nov (the plan had TX/RX swapped; a first wiring on "D0/D1", then on RX0/TX0 = USB pins, was rejected) |
| `PIN_SDA/SCL` | 21 / 22 | | default ESP32 I2C pins |
| `CAN_TIMING` | 500 kbit/s | | = board `CanRate` default |
| `CAN_ATTENTE_MS` | 30 | ms | reply timeout for reads and settings |
| `I2C_HZ` | 100 000 | Hz | long encoder cables (up to 1.5 m) |
| `I2C_DELAI_MS` | 50 | ms | Wire timeout |
| `ADR_MUX` / `ADR_AS5600` | 0x70 / 0x36 | | A0–A2 to GND / fixed |
| `DEBIT_SERIE` | 115200 | baud | readable text link, bring-up default |
| `AXES[]` J1 | ID 1, 42D, ch 5, 36.25, read +1, enc −1, ±180° | | design ratio 10 × 145/40 |
| `AXES[]` J2 | ID 2, 57D, ch 6, 88.33, +1, +1, ±95° | | 50 × 53/30; ceiling = CAD contact 100.5 − 5 |
| `AXES[]` J3 | ID 3, 57D, ch 7, 36, **−1**, −1, ±130° | | 10 × 72/20; J3 reading inverted |
| `MODE_ATTENDU` | 5 | | SR_vFOC: bus control + closed-loop FOC |
| `DIAG_NB_LECTURES` / `DIAG_ECART_MAX` | 20 / 6 | reads / counts | stability ≈ 0.5° |
| `DIAG_ERREURS_CAN_MAX` | 95 | | just below the CAN error-warning level of 96 |
| `SURVEILLANCE_MS` | 500 | ms | presence and coherence poll |
| `COHERENCE_ECART_MAX_DEG` | 3.5 | ° | above J2 backlash (≈ 2°) |
| `PAS_MAX_DEG` | 45 | ° | Jibs's request |
| `PAS_LENT_MAX_DEG` | 5 | ° | threshold for the "fast" jog speed, now the same speed |
| `JOG_VITESSE[_RAPIDE]_TR_MIN` | 60 / 60 | rpm | **150 rpm made J2 drop under load** (18 Nov) |
| `JOG_ACCELERATION`, `MVT_ACCELERATION` | 2 | | gentlest ramp, 78.7 rpm/s |
| `ZONE_MORTE_DEG` | 178 | ° | ±180 ambiguity of a single-turn encoder |
| `MARGE_LIMITE_DEG` | 5 | ° | learned limit set back from the position shown |
| `BUTEE_FRACTION` | 0.5 | | less than half the step = end stop |
| `JEU_MAX_DEG` | 2.5 | ° | J2 backlash ≈ 2° |
| `ARRIVEE_TOLERANCE` | 200 | counts | 4.4° motor ≈ 0.12° J1 / 0.05° J2 |
| `ARRET_TOLERANCE` | 20 | counts / 50 ms | ≈ 1.5 rpm = "stopped" |
| `BLOCAGE_MS` | 1500 | ms | no progress = stall or end stop |
| `SUIVI_PERIODE_MS` | 50 | ms | poll period in moves |
| `MVT_VITESSE_MAX_TR_MIN` | 60 | rpm | 9.93°/s J1, 4.08°/s J2, 10°/s J3 |
| `MVT_RAMPE_TR_MIN_PAR_S` | 20000/254 = 78.7 | rpm/s | manual formula, used for durations |
| `LIMITE_TOLERANCE_DEG` | 2 | ° | overshoot allowed past a limit during motion |
| `MVT_CORRECTION_SEUIL/MAX/PART/PASSES` | 0.2° / 5° / 10 % / 2 | | arrival correction; proportional part after the J3 ratio issue |
| `MVT_VITESSE_CORRECTION_TR_MIN` | 20 | rpm | slow final approach |
| `FLUX_PERIODE_MS` | 20 | ms | 50 Hz, same as the PC |
| `FLUX_RETARD_MS` | 100 | ms | jitter buffer (120 originally, 80 too short) |
| `FLUX_AVANCE_MS` | 60 | ms | motor target look-ahead |
| `FLUX_SILENCE_MS` | 400 | ms | PC watchdog |
| `FLUX_TAMPON` | 24 | setpoints | 480 ms of history |
| `FLUX_GAIN_SUIVI` | 6 | 1/s | P gain on motor error |
| `FLUX_VITESSE_MAX_TR_MIN` | 60 | rpm | same cap as moves |
| `FLUX_PAS_VITESSE_TR_MIN` | 3 | rpm/cycle | 150 rpm/s slew limit |
| `FLUX_ACCELERATION` | 236 | | 1000 rpm/s board ramp |
| `FLUX_GAIN_CORRECTION` | 2 | 1/s | integral on encoder error |
| `FLUX_BANDE_CORRECTION_DEG` | 0.10 | ° | dead band ≈ 1 AS5600 count |
| `FLUX_CORRECTION_MAX_DEG` | 12 | ° | divergence detection |
| `FLUX_ECART_DEPART_DEG` | 2 | ° | first setpoint must be near the current pose |
| `FLUX_ERREUR_MAX_DEG` | 5 | ° | setpoint vs encoder ⇒ stop |
| `FLUX_SURVITESSE` | 1.25 | | setpoint speed refused above 1.25 × vmax |
| `FLUX_SAUT_ENCODEUR_DEG` | 3 | ° | reading jump ⇒ rejected |
| `FLUX_BANDE_POINTS` | 20 | counts | no order when settled |
| `FLUX_ATTENTE_CAN_MS` | 6 | ms | F5 ack timeout |
| `FLUX_ECHECS_MAX` | 5 | | consecutive bad cycles ⇒ stop |
| `FLUX_TELEMETRIE_TOUS_LES` | 2 | cycles | `T;` at 25 Hz |
| `FLUX_DIAGNOSTIC` | true | | `D;` line every cycle; to set back to false after the J1 investigation |

::: numbers
**Key numbers.**

- 500 kbit/s CAN, 20 TQ per bit, 80 % sample point; IDs 1/2/3.
- 16384 motor counts per turn; 4096 joint counts per turn (0.088°).
- Ratios 36.25 / 88.33 / 36.
- 60 rpm motor cap = 9.9 / 4.1 / 10 °/s at the joints.
- acc 2 = 78.7 rpm/s; acc 236 = 1000 rpm/s.
- Stream: 20 ms period, 100 ms delay, 60 ms look-ahead, 400 ms silence, 5° max error, 11 ms measured cycle.
- Limits learned 5° inside; ceilings ±180 / ±95 / ±130.
- Coherence threshold 3.5°; arrival correction ≤ 5° + 10 % of travel.
- J1 backlash 1.73°; J3 0.22°; J2 ≈ 3° (gravity step).
:::

## 13. The serial command protocol

**Format**: text lines at 115200 baud, one command per line, at most 80 characters (96 in stream mode). Replies are `PREFIX;field;field...`:

| Prefix | Meaning |
|---|---|
| `QUI;` | firmware identity ("bras6dof-principal 0.2 (CAN J1-J3 + encodeurs, flux)", `main.cpp:56`) |
| `DIAG;` | self-test line, ends with `DIAG;fin;...` |
| `ETAT;` | one line per axis + `ETAT;fin` |
| `ZERO;` `LIMITE;` `LIBRE;` `TIENS;` `MICROSTEP;` `COURANT;` | results of the matching commands, each list closed by a `...;fin` line |
| `REP;ok|refus;<angles>;<detail>` | the **final line** of every motion command (jog, `bouge`, `duree`, `flux`) |
| `EVT;` | asynchronous events (board lost or back, `INCOHERENCE`) |
| `T;` `D;` | stream-mode telemetry and diagnostics |

**Commands**: `qui`, `diag`, `etat`, `libre <axe>`, `tiens [axe]`, `zeros`, `zero [axe [valeur]]`, `limites [axe min max]`, `bouge j1 j2 j3 [t=s]`, `duree j1 j2 j3`, `jog <axe>`, `pas <deg>`, `va <deg>`, `limite min|max`, `fin`, `flux`/`c ...`/`stop`, `microstep <axe> <n>`, `courant J1 <mA>` (`main.cpp:15-44`, `GUIDE_UTILISATION.md:263-285`).

::: why
**Why text, and why the same commands on both boards.**

Why text:

- You can type it in a terminal during bring-up, with no tool to write first.
- The logs are human- and LLM-readable.
- The PC parser is trivial.
- At 50 Hz it fits in 115200 baud (a `c` line is about 25 bytes every 20 ms ≈ 11 % of the downlink).

The cost: no CRC on the serial link (USB has its own), parsing work on the ESP32, and the uplink is about 60 % used when the per-cycle `D;` diagnostic is on. The research note's binary COBS protocol would be the next step.

Why the same command set: `tools/bras.py` treats both boards identically. It sends `qui` to check who is on each port, `duree` to both, then `bouge ... t=` with the same duration. The planned merge onto one ESP32 (when the Waveshare "Bus Servo Adapter (A)" arrives) then changes nothing on the PC side (`FIRMWARE_PLAN.md:150-164`).

A unique **final line per command** (`REP;` or `...;fin`) lets the PC know when a command is done without timeouts.
:::

## 14. Bring-up order: what each step proved

The bring-up programs are in `bringup/`, all written and run on 17 Nov (`FIRMWARE_PLAN.md` §16–19):

| Step | Program | Risk | What it proved |
|---|---|---|---|
| 01 | `01_can_lecture` | none: **read-only**, no enable, no motion | bus alive; wiring (after moving CAN off D0/D1 and RX0/TX0); the duplicate-ID saturation; IDs 1/2/3; V1.0.9, calibrated, mode, current read back; `40H` reply is 7 bytes |
| 02 | `02_can_premier_mouvement` | one motor, one turn, 30 rpm, acc 2 | `F4H` works; the board signals completion (code 2); vFOC **locks at 24 V**; **J3's 31H reading is inverted** |
| 03 | `03_encodeurs` | none: I2C read-only, 24 V off | mux at 0x70; encoders on **channels 5, 6, 7**; all three "too far" (AGC 128); 0 failed reads in 324 |
| 04 | `04_axe_moteur_encodeur` | one axis, coupled to the joint | ID ↔ axis ↔ channel confirmed; first ratios; **encoder sign** per axis; physical direction of a positive order |
| 05 | `05_deplacement_absolu` | one axis, absolute | `F5H` uses the same scale as the order; on ID 3 only the *reading* is inverted |

::: why
**Why this order.** Each step proves exactly one assumption that the next step relies on, with the lowest possible risk:

- read before write;
- one bus at a time;
- one motor at a time;
- relative before absolute;
- sensor before sensor + actuator.

When something fails, there is only one new thing to suspect. This is also why the self-test was the **first module of the real firmware** (`00_LIRE_EN_PREMIER.md`, "Ce qu'il fallait produire", item 2).
:::

## 15. Known issues and what the firmware does about them

| Issue | What is known (M) | What the firmware does | Status |
|---|---|---|---|
| **J1 oscillates at 6.5–7 Hz** in stream mode, arm extended, 3–6.5°/s | frequency independent of speed, amplitude proportional to it; absent with the arm vertical; motor oscillates too, about half the joint amplitude (motor 0.033–0.065°, encoder 0.062–0.125°); unchanged by 1600 → 3000 mA; identical in every firmware version that day; mechanics checked by Jibs (`JOURNAL_2026-11-24_25.md`) | nothing yet; the `D;` diagnostic line exists to study it | **open** |
| J1 lags 0.3–0.55° for 2–3 s after a reversal | backlash 1.73°, probably in the 10:1 gearbox | the slow encoder correction catches up at 2/s | open |
| **J2 drops at 150 rpm under load** | during a 45° step in heavily loaded poses (18 Nov) | **every speed capped at 60 rpm** | cause not established |
| **J2 slipped 9.6°** at 55° during the sweep | motor counter unchanged ⇒ slip between motor and joint (belt, pulley on shaft, gearbox); belt and pulleys looked fine; once only | at-rest coherence (3.5°) would flag it, but it was not active (reference retaken after each command); the sweep script now stops | treated as one-off (Jibs's decision) |
| J2 counter jumped by ≈ 46° twice (18 Nov) | ≈ 11.2 motor turns ≈ one 45° step; came back; J1 and J3 counters unaffected | firmware references the joint encoder; at-rest coherence check added | unexplained |
| J2 jumps up to 1.4° at a reversal, full speed only | gravity flips the backlash side | stream stops if > 5° | open |
| J2 board no longer sends its completion message | since 18 Nov; Ma raised to 5200 mA around then | completion by polling `31H` | worked around |
| Encoder accuracy | 0.7–0.9° worst after the linear trend is removed; magnets J1/J2 too close | arrival correction tolerates 5° + 10 % | correction table planned |
| Stream after a manual move | J2 drift −12°, stopped by safeties | none (hypothesis: F5 reference) | workaround: cycle the 24 V |
| Main-board reset can move or drop J1–J3 | 24 Nov flash under power | no software fix possible | R9 on the PCB; rule: arm supported |

::: theory
**Background: reading the J1 symptom like a control engineer.** A frequency that does not depend on speed, with an amplitude proportional to speed, that disappears when the inertia drops (arm vertical), points to a **mechanical resonance**: arm inertia $J$ on the compliance $k$ of belt and gearbox, $f = \frac{1}{2\pi}\sqrt{k/J}$. It is excited by the drive, and possibly by friction (stick-slip at low speed).

The ESP32 loop has a crossover around $K_s/2\pi \approx 1$ Hz, far below 6.5 Hz, so it is unlikely to be the oscillator itself. But **(M)** the speed sent oscillates 15–21 rpm, which means the loop *reacts* to the oscillation.

The candidates in `A_FAIRE.md` follow that reasoning, from cheapest to most invasive:

- set `FLUX_GAIN_SUIVI` on J1 to 0 or 3, and `FLUX_GAIN_CORRECTION` to 0;
- set `FLUX_ACCELERATION` to 0;
- tune the 42D's internal vFOC gains (`96H`, factory Kp 220, Ki 100, Kd 270, Kv 320), damping first;
- last resort: avoid or notch-filter that speed band in the planner.

A stiffer belt would raise $f$ and lower the amplitude.
:::

::: pitch
**How to say it in the interview (30 s), on the J1 problem.** "In stream mode J1 wobbles at 6.5–7 Hz when the arm is stretched out and turning slowly. I instrumented it: a per-cycle diagnostic line at 50 Hz with motor counts and encoder angle. The frequency doesn't change with speed, the amplitude scales with it, and it vanishes with the arm vertical. So it's the arm's inertia against the drive-train compliance, not my 1 Hz outer loop. More current didn't help. Next I'd make the gains runtime-tunable to test one change per flash, then try the driver's internal damping."
:::

::: pitch
**How to say it in the interview (30 s), on safety.** "My first firmware released the motors at boot because I thought 'disabled' was safe. But opening the serial port resets an ESP32 DevKit, so starting my jog tool dropped the shoulder. That's how we arrived at the holding rule: a powered motor is always held, the firmware never releases on its own, any fault means stop-and-hold, and releasing takes an explicit command naming one axis. On top of that: limits compiled into the firmware, a self-test that gates every move, and any character on the serial line aborts a motion."
:::

## Cheat sheet

1. ESP32 = supervisor; the MKS boards run FOC at 10–20 kHz on their own MT6816 encoder (16384 counts/turn).
2. Arduino-ESP32 2.0.17 super-loop on core 1, no application tasks; blocking moves abort on any serial character.
3. CAN 500 kbit/s: 80 MHz/8 = 10 MHz TQ, 20 TQ/bit, 80 % sample point, SJW 3; line topology, 120 Ω at each end (54.3 Ω measured).
4. MKS frame: ID = board ID, `[code, data BE, checksum]`, checksum = (ID + bytes) & 0xFF; reply has the same ID and code.
5. Commands: `31H` position (int48), `3AH` enabled, `3EH` stall, `40H` version/type/cal, `00H` readback mode/current, `F3H` enable, `F4H` relative, `F5H` absolute and updatable, `F7H` stop-and-hold, `84H` microsteps, `83H` current (not saved).
6. acc ramp = 20000/(256 − acc) rpm/s: acc 2 → 78.7, acc 236 → 1000.
7. Ratios 36.25 / 88.33 / 36 (design, confirmed to 0.2 % on J1/J3). Signs: J3 reading −1; encoder −1 on J1 and J3.
8. AS5600: Hall + CORDIC, 12 bits = 0.088°; read STATUS 0x0B, RAW ANGLE 0x0C, AGC 0x1A; AGC 0–128, target 40–90. Fixed address 0x36 ⇒ TCA9548A 0x70, channels 5/6/7, 100 kHz.
9. Angle = sign × wrap(raw − zero) × 360/4096, no multi-turn, ±178° dead zone; zero stored in NVS.
10. Holding rule: powered motor always held, never released by the firmware, stop-and-hold, `libre` needs one named axis. Origin: J2 fell when the USB-open reset hit a firmware that released at boot.
11. Self-test checks mux, encoders (magnet, 20-read stability ≤ 6 counts, zero), boards (type, calibration, mode 5, stall, enabled), CAN counters (warning > 95). Any error blocks all motion.
12. `bouge`: relative `F4H`, trapezoid $T = d/v + v/a$, same duration for every axis, poll every 50 ms, then encoder-based correction ≤ 5° + 10 %.
13. Stream: 50 Hz setpoints, min-filter clock sync, 100 ms jitter buffer, target 60 ms ahead, v = feed-forward + 6/s × motor error, integral 2/s on encoder error (dead band 0.1°, cap 12°), stop on 400 ms silence or 5° error.
14. All speeds 60 rpm because J2 dropped at 150 rpm under load.
15. J1 oscillation 6.5–7 Hz, arm extended, 3–6.5°/s: mechanical resonance suspected, open.
16. Flash with 24 V and 12 V off, arm supported; resets and `microstep` can move J1–J3; R9 pull-up on CAN TX on the PCB.

## Open points and honest limits

- **No absolute verification.** Joint angles come from AS5600s with 0.7–0.9° residual error, and magnets J1/J2 are still too close. The correction table is planned, not implemented. *How to present it*: "I characterised the sensor with a bidirectional sweep, I know backlash and accuracy per axis, and the correction table is the next step."
- **J1 oscillation** unresolved. The diagnostic tooling (`D;` lines, `tools/diagnostic_flux/`) exists and the root-cause analysis is sound; the fix is not done.
- **J2 robustness**: the 150 rpm drop and the 9.6° slip are unexplained. The 60 rpm cap is a conservative workaround, and it makes J2 the slowest axis (≈ 4°/s).
- **E-stop behaviour, arm reaction to resets, and the stall-protection state of the boards** have not been tested or documented. Present them as known risks with mitigations: arm supported, flash unpowered, R9 on the PCB.
- **Architecture debt**:
  - super-loop with blocking moves;
  - text protocol at 115200 with no TX buffer;
  - unpinned PlatformIO platform;
  - no I2C bus recovery;
  - dead code (`mksAttendreFin`) and two inactive experiments (microstep speed scaling, anti stick-slip constants on the servo board);
  - stale comments: `platformio.ini:3-4` still says "motors released at start-up, no motion command"; `config.h:150-151` says stream mode was "never tried on the arm", while it has been used since 24 Nov.

  *How to present it*: "it was the fastest path to a safe, measurable system; I'd move to ESP-IDF tasks and a binary protocol when merging both boards."
- **Stream after `libre` + hand move** drifts. The hypothesis (F5 reference) is unproven, and there is a procedural workaround.
- **Contradiction with the project rule**: `courant J1` sets the current from the firmware (not saved, bounded), while the rule says current is set only in the board menu. Explain it as a deliberate, temporary experiment hook.
