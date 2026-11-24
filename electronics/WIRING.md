# 6-DOF hybrid robot arm — wiring reference

Companion to `robot_schematic.py` (renders `robot_schematic.svg` / `.png`).
This file is the point-to-point netlist, the review of that netlist, a
cross-check against the parts in the **BOM 6dof arm** Google Sheet, and the
items that still need a decision from you.

Regenerate the drawing with:

```sh
pip install schemdraw matplotlib
python robot_schematic.py
```

---

> **Status 2026-11-18 (after bring-up).** Corrected in this file: CAN pins
> (TX = GPIO4, RX = GPIO5), encoder channels (5, 6, 7), servo IDs
> (J4 = 4, J5 = 6, J6 = 5). As built today the servos are NOT on the main
> ESP32: they hang off a Waveshare "Servo Driver with ESP32" board (its own
> ESP32, GPIO18 RX / GPIO19 TX, 1 Mbit/s) and the PC coordinates both boards
> over USB. The "Bus Servo Adapter (A)" wiring in §2.7 is the target once the
> adapter is delivered. Values in force: the two `config.h` files and
> `GUIDE_UTILISATION.md`. The 24 V supply is a Mean Well **RSP-320-24**
> (24 V, 13.4 A), confirmed by Jibs on 2026-11-18; this file used to name the
> LRS-350 (24 V, 14.6 A), as does the stale `BOM.md` snapshot (the BOM sheet itself is right; regenerate `BOM.md` with `tools/update_bom.py`). The
> fourth ST3215 (gripper) is dropped for now. Flashing rule: cut 24 V and 12 V
> before flashing either board, unless Jibs explicitly asks otherwise for
> that flash.

## 1. System at a glance

```
230 V~ ──► WAGO ──┬──► RSP-320-24 ──► F1 10 A ──► S1-1 (11-12) ──► +24V_SW ──► 2× MKS SERVO57D + 1× MKS SERVO42D (CAN)
                  │                                                                       ▲ CAN_H / CAN_L
                  └──► LRS-150-12 ──► F2 7.5 A ──┬──► S1-2 (21-22) ──► +12V_SW ──► Waveshare adapter ──► ST3215 servos
                                                 │                       (C1 1000 µF)      ▲ UART2
                                                 └──► Buck 12→5 V ──► ESP32 5V ──► 3V3 ──► SN65HVD230, TCA9548A, AS5600s
```

Design intent, as drawn:

- Two independent DC rails, each with its own fuse and its own E-stop pole.
- The ESP32 is fed from the **fused but un-switched** 12 V branch, so pressing
  the E-stop removes power from every actuator while the controller stays up
  and keeps its state.
- One star point ties the two supplies' COM and all logic grounds together
  at a single location.

---

## 2. Point-to-point netlist

Net colours match the drawing. "Star" is the star-ground block.

### 2.1 AC input (brown L · blue N · green/yellow PE)

| From | To | Via |
|---|---|---|
| Mains L | RSP-320-24 L, LRS-150-12 L | 3-conductor lever connector (see §4, item 2) |
| Mains N | RSP-320-24 N, LRS-150-12 N | 3-conductor lever connector |
| Mains PE | RSP-320-24 FG, LRS-150-12 FG, **chassis bond** | 5-conductor lever connector |

### 2.2 +24 V rail (red)

| Segment | From | To |
|---|---|---|
| +24 V | RSP-320-24 +V | F1 (10 A normOTO blade, holder H1335) |
| +24 V | F1 | S1-1 terminal 11 |
| +24V_SW | S1-1 terminal 12 | J1 SERVO42D V+ → J2 SERVO57D V+ → J3 SERVO57D V+ (daisy-chained) |
| 24 V return | J1/J2/J3 GND (daisy-chained) | RSP-320-24 −V (terminal A) |
| 24 V COM | RSP-320-24 −V (terminal B) | Star |

### 2.3 +12 V rail (orange)

| Segment | From | To |
|---|---|---|
| +12 V | LRS-150-12 +V | F2 (7.5 A normOTO blade, iMaXX F1575, holder H1335) |
| +12 V (fused) | F2 | S1-2 terminal 21 **and** Buck IN+ (tap is upstream of the E-stop) |
| +12V_SW | S1-2 terminal 22 | Waveshare VIN, C1 + |
| C1 | 1000 µF / 35 V low-ESR, + on +12V_SW, − on Waveshare GND, mounted at the adapter |
| 12 V COM | LRS-150-12 −V | Star |

### 2.4 Logic power (yellow 5 V · green 3.3 V)

| From | To |
|---|---|
| Buck 5 V out | ESP32 5V / VIN pin |
| Buck GND | Star |
| ESP32 3V3 pin | SN65HVD230 3V3, TCA9548A VIN, AS5600 VCC (×3 drawn), 8× 2.2 kΩ pull-ups |

### 2.5 Ground (black)

The star has exactly five conductors:

| Star conductor | Comes from |
|---|---|
| 1 | RSP-320-24 −V (24 V COM) |
| 2 | LRS-150-12 −V (12 V COM) |
| 3 | Buck GND |
| 4 | ESP32 GND pin |
| 5 | Waveshare GND |

Ground **symbols** on the SN65HVD230, TCA9548A and the AS5600 boards mean
"ESP32 GND": wire those pins to the ESP32's GND header with short leads, not
to the star directly.

### 2.6 CAN bus (purple)

| ESP32 | SN65HVD230 | Note |
|---|---|---|
| GPIO4 | CTX (D) | ESP32 TWAI TX |
| GPIO5 | CRX (R) | ESP32 TWAI RX |
| 3V3 | 3V3 | |
| GND | GND | |

| SN65HVD230 | J1 SERVO42D | J2 SERVO57D | J3 SERVO57D | End |
|---|---|---|---|---|
| CANH | CANH in → out | CANH in → out | CANH in → out | R_T 120 Ω |
| CANL | CANL in → out | CANL in → out | CANL in → out | R_T 120 Ω |

Terminations: **two in total**: the 120 Ω on the SN65HVD230 breakout at one
end and R_T after J3 at the other. On the drivers, leave the on-board
termination disabled: SERVO57D → DIP switch **SW1 pin 1 OFF** (factory
default); SERVO42D → **no shorting cap** on the 120 Ω header. Alternative:
enable it on J3 only (J3 is a SERVO57D: DIP switch SW1 pin 1 ON) and omit
R_T. As built: R_T is clamped in the J3 terminal; 54.3 Ω measured between
CAN_H and CAN_L with the bus unpowered.

The Makerbase manual (§2.3) also says: "the host computer and the motor
should share a common ground, and the CAN signal should be transmitted using
shielded twisted-pair cable." Run a GND conductor with the pair.

### 2.7 Servo bus (teal)

**Target wiring, not built yet** (adapter not delivered). Today: Waveshare
"Servo Driver with ESP32" board, servo bus on its GPIO18 (RX) / GPIO19 (TX),
1 Mbit/s, firmware in `firmware_servos/`.

| ESP32 | Waveshare Bus Servo Adapter (A) | Note |
|---|---|---|
| GPIO17 (TX2) | **TX** | **not crossed**, see below |
| GPIO16 (RX2) | **RX** | |
| — | GND | to star (conductor 5) |
| — | VIN | +12V_SW (adapter accepts 9–12.6 V) |
| — | BUS | 3-wire (12 V · GND · DATA) daisy chain → ST3215 J4 (ID 4) → J5 (ID 6) → J6 (ID 5) |
| — | jumper | position **A** (UART control), B is USB |

Waveshare's wiki and docs both state for this adapter: "The connection must
be RX-RX, TX-TX correspondingly." The silkscreen names the MCU pin each pad
goes to, so the usual TX→RX crossing does **not** apply. If no servo answers
at bring-up, swapping these two wires is the first thing to try.

### 2.8 I²C (magenta)

| ESP32 | TCA9548A | Pull-up |
|---|---|---|
| GPIO21 | SDA | 2.2 kΩ to 3V3 |
| GPIO22 | SCL | 2.2 kΩ to 3V3 |
| 3V3 | VIN | |
| GND | GND, A0, A1, A2 | address 0x70 |

| TCA9548A channel | AS5600 | Pull-ups |
|---|---|---|
| SD5 / SC5 | J1 SDA / SCL | 2.2 kΩ each to 3V3 |
| SD6 / SC6 | J2 SDA / SCL | 2.2 kΩ each to 3V3 |
| SD7 / SC7 | J3 SDA / SCL | 2.2 kΩ each to 3V3 |

Each AS5600 is powered from 3V3 and grounded to ESP32 GND. Eight pull-up
resistors in total: two on the master bus and two per channel. The three
other AS5600 in the BOM are spares. On each AS5600 board the DIR pin floats
and must be bridged to GND (4 wires per encoder: 3V3, GND, SDA, SCL). Bus
speed in the firmware: 100 kHz.

---

## 3. Verification performed

### 3.1 Automatic netlist check

A script walked the wire list the drawing is generated from (54 wires, 101
pin stubs, 13 junction dots) and confirmed:

- every wire endpoint lands on a pin stub, a component lead, or another wire
  of the same net, and every such T-junction carries a dot;
- no wire of one net terminates on a pin assigned to another net;
- no two wires of different nets overlap on the same line;
- the only pins without a wire are the seven served by a ground or +3V3
  symbol (TCA9548A GND, AS5600 VCC and GND ×3).

### 3.2 Manual review against the specification

| Requirement | Result |
|---|---|
| L/N/PE split to two supplies via WAGO | ✓ 3 conductors each for L and N, 4 for PE |
| Chassis PE bond | ✓ fourth PE conductor to chassis |
| 10 A ATO on +24 V, 7.5 A ATO on +12 V | ✓ both directly at the PSU +V, before any load |
| S1 pole 1 (11-12) breaks +24 V to Makerbase | ✓ |
| S1 pole 2 (21-22) breaks +12 V to Waveshare | ✓ |
| Buck tapped upstream of the E-stop | ✓ tap sits between F2 and terminal 21, so the buck is fused but not switched |
| 5 V → ESP32 VIN/5V | ✓ |
| ESP32 3V3 → SN65HVD230 and TCA9548A | ✓ |
| CAN TX→GPIO4, RX→GPIO5, 120 Ω terminated | ✓ standard ESP32 TWAI pins; two terminations |
| Waveshare on switched 12 V with 1000 µF/35 V across VIN/GND | ✓ on the switched side, so it discharges with the servos on E-stop |
| UART TX2→GPIO17, RX2→GPIO16, half-duplex bus to ST3215 (target, see §2.7) | ✓ mapped per the Waveshare instruction (TX-TX, RX-RX) |
| TCA9548A on GPIO21 SDA / GPIO22 SCL, AS5600s, 2.2 kΩ pull-ups | ✓ |
| Star: 24 V COM, 12 V COM, buck GND, ESP32 GND, Waveshare GND | ✓ exactly these five |

### 3.3 Electrical sanity

- **E-stop polarity and placement.** Both poles are NC, in series with the
  rail, after the fuse. Pressing opens both; the ESP32 keeps power.
- **C1 polarity.** `+` on +12V_SW, `−` on Waveshare GND.
- **Ground references for the buses.** CAN: SN65 GND = ESP32 GND → star →
  RSP-320 −V = driver GND. UART: Waveshare GND → star ← ESP32 GND. I²C: all
  on ESP32 GND.
- **CAN level compatibility.** The drivers use a TJA1051T (5 V transceiver),
  the ESP32 side an SN65HVD230 (3.3 V). Bus levels are compatible; only the
  MCU-side logic level matters, and that is 3.3 V on the SN65.
- **3V3 budget.** SN65HVD230 ≈ 20 mA, TCA9548A < 1 mA, AS5600 ≈ 6.5 mA each,
  pull-ups ≈ 12 mA worst case: ≈ 50–70 mA on top of the ESP32's own draw.
  Within the DevKit's on-board 3.3 V regulator.
- **I²C pull-up strength.** 2.2 kΩ at 3.3 V sinks 1.5 mA per line, inside
  the 3 mA I²C limit.
- **Fuse vs. supply.** F1 10 A < RSP-320-24's 13.4 A; F2 7.5 A < LRS-150-12's
  12.5 A. Both fuses protect the wiring, not the supply.

### 3.4 Issues found and fixed in the drawing

1. **Missing pull-ups on the master I²C segment.** The TCA9548A isolates each
   downstream channel, so the channel pull-ups do not pull up the ESP32 ↔
   TCA9548A bus. Two 2.2 kΩ were added on the master side.
2. **UART mapping was crossed.** The first revision wired GPIO17 → adapter RX
   and GPIO16 → adapter TX, the normal UART convention. Waveshare's
   documentation for this adapter says TX-TX, RX-RX. Corrected.
3. **J1 / J3 driver model.** The BOM has two NEMA 23 (SERVO57D) and one NEMA 17
   (SERVO42D); the drawing showed three SERVO57D, then had the NEMA 17 on J3.
   Per the assembly guide the NEMA 17 with the MG17 10:1 planetary is the
   **J1 base motor**, so J1 = SERVO42D and J2, J3 = SERVO57D (decided
   2026-10-27, software/_archive_conception_2026-10/OPEN_QUESTIONS.md Q14). Corrected in the drawing and
   in §2.2 / §2.6.

---

## 4. BOM cross-check

Checked against the "Elec" section of the BOM sheet. Sources: bastelgarage
product pages, the Makerbase CAN user manual V1.0.9 (github.com/makerbase-
motor/MKS-SERVO42D-57D), the Waveshare wiki, distributor pages for iMaXX and
WAGO, and the DECA A20-series contact block rating table.

### 4.1 Problems in the BOM

1. **Resolved: 7.5 A fuse form factor.** The sheet originally listed the
   F7075, an iMaXX **miniOTO** (mini blade), which would not fit the
   normOTO H1335 holders. It now lists the **F1575** (normOTO 7.5 A), which
   does. Nothing left to do here unless you move F2 to 10 A (§5 item 2), in
   which case a second F1510 is the part.
2. **No multi-way WAGO connectors in the BOM.** (An earlier row listed the
   221-2411, a 2-conductor inline splice that cannot make a split; it has
   since been removed.) The drawing needs four lever connectors:
   2× **221-413** (L and N, 3 conductors each) and 2× **221-415** (PE with
   4 conductors, star point with 5). A few 221-2411 are still handy for
   extending runs and the fuse-holder pigtails.
3. **No 12 V → 5 V buck converter in the BOM.** The ESP32 supply depends on
   it. Any 2–3 A module (e.g. an LM2596 board set to 5.0 V, or a fixed 5 V
   module) is fine; keep its input on the fused, un-switched 12 V.
4. **No electrolytic capacitor chosen.** The row's link points back at the
   sheet. Spec: 1000 µF, ≥ 25 V (35 V is comfortable), low-ESR, 105 °C.
5. **Small parts not listed:** 8× 2.2 kΩ, 1× 120 Ω (R_T), ESP32 DevKitC
   (WROOM-32, 38-pin). Probably on hand; listed so nothing is missing on
   build day.

### 4.2 Parts that need a look at the board before wiring

6. **CAN transceiver board (AliExpress, ×5): confirmed SN65HVD230** (3.3 V
   logic, no level shifting needed on GPIO4/5). One thing left to look at:
   the drawing counts on the board's 120 Ω being fitted. Most of these
   modules have it; the 60 Ω bus measurement in §7 step 5 confirms it.
7. **I²C multiplexer board (AliExpress, ×5).** Assumed TCA9548A. Many clones
   carry 10 kΩ pull-ups on the master side; if yours do, the two master-side
   2.2 kΩ in the drawing can be omitted (the channel pull-ups stay).
8. **AS5600 boards (bastelgarage "3.3 V" version, ×6).** The 3.3 V supply
   matches the drawing. Check for on-board pull-ups; if present, the channel
   resistors can be dropped on those channels.

### 4.3 Parts confirmed against the drawing

| BOM row | Confirmed | Effect on the design |
|---|---|---|
| Mean Well RSP-320-24 / LRS-150-12 | 24 V 13.4 A / 12 V 12.5 A | as drawn |
| MKS SERVO57D ×3, SERVO42D ×3 | 12–24 V; working current 0–5.2 A (57D), 0–3 A (42D); TJA1051T CAN; 125k/250k/**500k default**/1M; default CAN ID 1 | 24 V rail OK; set IDs 1–3 |
| MKS termination | 57D: DIP SW1 pin 1 (OFF by default); 42D: shorting cap | leave all off, use R_T |
| ST3215 ×4 | 6–12.6 V; 180 mA – **2.7 A**; 30 kg·cm at 12 V | 12 V rail OK; see §5 item 2 for F2 |
| Waveshare Bus Servo Adapter (A) ×2 | VIN 9–12.6 V; UART; jumper A = UART, B = USB; "RX-RX, TX-TX" | drawing corrected to match |
| AS5600 3.3 V ×6 | 3.3 V supply, I²C + PWM, 12-bit | 3V3 feed as drawn |
| iMaXX H1335 holder ×2 | normOTO, 40 A, 32 V, 2.5 mm² pigtails, IP56 | fine for both rails |
| iMaXX F1510 | normOTO 10 A 32 V | F1 as drawn |
| iMaXX F1575 | normOTO 7.5 A 32 V | F2 as drawn |
| DECA A20L-V4E02Q5R | 2 NC, 240 V AC 6 A, IP65, terminals 11-12 / 21-22 | see §5 item 1 |
| Twisted pair 24 AWG | — | use for CAN, per the Makerbase manual (shielded if possible) |
| CH340G USB-TTL, ST-Link V2 | programming tools | not part of the schematic |

### 4.4 Quantities that differ from the drawing

Confirmed as spares: the extra ST3215 (4 bought, 3 used), AS5600 (6 bought,
3 used), the second adapter, and the extra CAN and mux boards. The drawing's
counts are the installed set. Two notes for later:

- The fourth ST3215 (gripper) is dropped for now (Jibs, 2026-11-18). If it is ever added, it joins the daisy chain and
  the stall budget becomes ≈ 10.8 A (§5 item 2).
- The spare adapter in USB mode (jumper B) is handy for bench-testing
  servos without the ESP32.

---

## 5. Open points: decide before building

1. **E-stop contact rating.** The DECA A20 contact block is rated
   **8 A resistive / 4 A inductive at 24 V DC** (10 A AC). The drawing
   breaks the rails directly in these contacts, as specified. Steady
   currents are inside the rating; stall or multi-axis peaks on the 24 V
   rail (two 57D at up to 5.2 A phase current, one 42D at 3 A) and on the
   12 V rail (ST3215 at 2.7 A each) are not. Breaking DC into motor drivers
   is the inductive case. Options:
   - accept it for a lab prototype that stops under light load, knowing the
     contacts may wear early or weld if it ever has to break a full stall;
   - or (recommended) let S1 drop the coil of a 24 V DC relay/contactor
     rated for the rail currents and have that break +24V_SW / +12V_SW.
     This is also the normal route to a rated stop category.
2. **F2 vs. servo stall.** Three ST3215 at 2.7 A each = 8.1 A, four = 10.8 A,
   plus ≈ 0.3 A for the ESP32 branch, against a 7.5 A fuse. Short stalls are
   fine for a blade fuse; a sustained multi-servo stall will blow F2 and
   take the ESP32 down with it. If that is unacceptable, use a 10 A fuse
   with ≥ 1.5 mm² wiring, or give the ESP32 branch its own small fuse off
   the 12 V rail.
3. **ESP32 module variant.** GPIO16/17 are used by PSRAM on WROVER modules.
   The pin plan assumes a WROOM-32 DevKitC (38-pin).
4. **GPIO5 is a strapping pin** (must be high at boot). It is now the TWAI RX
   pin, driven by the SN65HVD230 R output, which idles high while the bus is
   recessive, so this works; do not add an external pull-down.
5. **DC ground to PE.** Both Mean Well outputs float relative to PE. Decide
   whether to bond the star point to PE at one place (common for noise and
   ESD reasons) or leave the DC side floating. The drawing bonds only the
   chassis.
6. **USB and 5 V at the same time.** The DevKitC has a diode between USB
   5 V and the 5V pin, so programming over USB while the buck is live is
   fine on genuine boards. Some clones omit it.
7. **Firmware behaviour on E-stop.** With 24 V cut, the Makerbase nodes
   vanish from the bus; the ESP32 will see CAN TX errors and possibly
   bus-off. Handle recovery in software rather than resetting the MCU.

---

## 6. Assembly notes

| Run | Suggested wire |
|---|---|
| Mains L / N / PE | 1.0 mm² (AWG 17–18), PE green/yellow |
| +24 V, 24 V return (10 A fuse) | 1.5 mm² (AWG 16); the H1335 pigtails are 2.5 mm² |
| +12 V, Waveshare GND (7.5 A fuse) | 1.0–1.5 mm² (AWG 16–17) |
| Star conductors | same gauge as the heaviest current they carry; Waveshare GND carries the servo return, so 1.5 mm² |
| 5 V, 3.3 V, signal grounds | 0.25–0.5 mm² (AWG 20–24) |
| CAN_H / CAN_L | the 24 AWG twisted pair from the BOM + a GND conductor; keep stubs to each driver short |
| I²C to encoders | as short as possible; the mux lets you run them separately. As built: 0.35 m (J1), 1.2 m (J2), 1.5 m (J3), SDA twisted with GND and SCL with 3V3, 100 kHz |

- Mount C1 as close to the Waveshare VIN/GND terminals as possible.
- Keep the ESP32-side logic grounds (SN65, TCA, AS5600) on the ESP32 header,
  not on the star; only the ESP32 GND itself goes to the star.
- Label S1's four terminals 11/12 and 21/22 at the block so a future rewire
  cannot swap a pole onto the wrong rail.
- Set the Waveshare adapter jumper to **A** before expecting UART control.

## 7. Bring-up checklist

1. AC side only, DC outputs disconnected: verify 24 V and 12 V at the PSU
   terminals and that PE reads 0 Ω to the chassis.
2. Fit F1/F2, connect the rails, leave the drivers unplugged: verify
   +24V_SW and +12V_SW read 0 V with S1 pressed and full voltage released.
3. Confirm 5 V at the ESP32 5V pin and that it **stays** with S1 pressed.
4. Confirm 3.3 V at SN65, TCA9548A and each AS5600.
5. Measure ≈ 60 Ω between CAN_H and CAN_L with the bus unpowered (two 120 Ω
   in parallel). 120 Ω means one termination, 40 Ω means three.
6. Scan I²C: 0x70 should answer on the master bus; 0x36 should answer on
   TCA channels 5, 6, 7 in turn.
7. Plug one Makerbase at a time, set its CAN ID (default 1) to 1, 2, 3, and
   check it answers at 500 kbit/s before adding the next.
8. Plug the servo chain last; verify servo IDs 4–6 respond at 12 V (J4 = ID 4, J5 = ID 6, J6 = ID 5). If
   nothing answers, swap the TX/RX wires at the adapter before anything else.

## Mechanical mounting (2026-11-23)

- The TCA9548A I2C multiplexer is currently soldered on a 64 x 42 mm veroboard (not a standalone module on the plate). The veroboard sits in a printed socket (`Electronics_Veroboard_Socket_64x42.stl`). A future PCB must include a slot for the mux.
- The ESP32 sits pins up in a printed socket (`Electronics_ESP32_Socket_PinsUp.stl`).
- Both sockets are screwed from above with countersunk M3 screws into M3 threads tapped in the 3 mm aluminium plate. Hole table: `mechanics/lasercut/Electronics_Plate_trous.md`.
- The CAN module (29.5 x 11 mm) and the buck converter (44 x 21 mm) each sit in a printed socket, same fixing as above.
- The Waveshare servo board sits on 4 threaded M2.5 standoffs, screwed from below the plate.
- AS BUILT: the inline fuse holders (10 A on 24 V, 7.5 A on 12 V) described in this document are NOT fitted. The only overcurrent protection is the current limit of the two power supplies.
- AS BUILT: 4 Wago connectors only (24V+, 24V-, 12V+, 12V-), not screwed to the plate.
- Electrical wiring is unchanged.
