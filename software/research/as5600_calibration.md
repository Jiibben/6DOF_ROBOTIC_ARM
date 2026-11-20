> **Corrected 2026-11-18.** This file is a design written in October 2026, before any code; it does not describe the running system (see `GUIDE_UTILISATION.md` and the two `config.h`). Its hardware values were aligned with the built arm on 2026-11-18: J2 row (reduction 88.33).

> Research note produced 2026-10-27 for the software specification. Confidence tags inside: [V]/[SRC] verified in a fetched source, [D] derived, [M]/[MIRROR] unverified, [UNCONFIRMED]/[VERIFY] open. Local file paths mentioned in the note refer to the research scratch area and are not part of the repository.

# AS5600 joint-side encoder calibration: research note

Scope: research only, no code. Status tags: **[SRC]** = read from a fetched primary PDF (TI); **[MIRROR]** = seen only in a third-party datasheet mirror or search snippet, not the ams PDF; **[UNCONFIRMED]** = no source found; **[DERIVED]** = arithmetic from the project's own numbers.

Important access note: the ams OSRAM AS5600 datasheet (DS000365) could not be read. The Mouser-hosted PDF returned an access-denied page, the ams product page only links to a press release, and the ams AN000271 magnet guide returned 404 (and then timed out). All AS5600 register and magnet numbers below are therefore **[MIRROR]** or **[UNCONFIRMED]** and must be checked against the ams PDF before they go into the spec.

---

## 1. AS5600 datasheet facts

| Item | Value | Status | Source |
|---|---|---|---|
| Resolution | 12 bit = 4096 counts/rev, 360/4096 = 0.0879° (derived) | [MIRROR] for 12-bit; 0.0879° is arithmetic | [Soldered AS5600 overview](https://docs.soldered.com/as5600/overview/); [alldatasheet mirror](https://htmlapp.alldatasheet.com/html-pdf/1452014/OSRAM/AS5600/1613/9/AS5600.html) |
| I2C fixed address | 0x36 | [MIRROR] | [Soldered AS5600 overview](https://docs.soldered.com/as5600/overview/) |
| Supply | 3.0–3.6 V with VDD5V and VDD3V3 tied together for 3.3 V operation; 5 V via on-chip LDO | [MIRROR] | [solicomp.de](https://solicomp.de/?p=7966) (search snippet) |
| AGC range | 0–255 counts at 5 V; 0–128 at 3.3 V | [MIRROR] | [Mouser AS5600 search snippet, ams datasheet text](https://www.mouser.com/pdfDocs/AMS_AS5600_Datasheet_EN.PDF) |
| AGC target | Set air gap so AGC sits near the middle of its range | [MIRROR] | same as above |
| Hysteresis | HYST bits in CONF: 1–3 LSB enable; fixed 10-LSB hysteresis applied at the 0/360° wrap | [MIRROR] | same |
| Slow filter | SF bits: 16x default, selectable 8x, 4x, 2x | [MIRROR] | same |
| Fast filter | FTH bits in CONF; FTH = 000 means slow filter only; fast filter acts only when input change exceeds the threshold | [MIRROR] | same |
| MAGNITUDE register | Magnitude value of the internal CORDIC | [MIRROR] | same |
| Magnet field window | Required orthogonal field at die surface on a 1 mm circle: 30–90 mT | [MIRROR] | [alldatasheet mirror](https://www.alldatasheet.net/html-pdf/1452014/OSRAM/AS5600/6113/34/AS5600.html) (search snippet) |
| Magnet detection minimum | 8 mT (Bz_ERROR threshold) | [MIRROR] | same |
| Typical air gap | 0.5–3 mm, depends on magnet; larger/stronger magnet allows larger gap | [MIRROR] | same |
| Magnet type | Diametrically magnetised, on-axis | [MIRROR] | same |
| I2C speed | Not confirmed. A board page says "up to 1 MHz", which conflicts with the 400 kHz in the question. | [UNCONFIRMED] | [chipdip listing / board doc snippet](https://www.chipdip.ru/product0/8002385410) is not a valid source for this |
| INL / accuracy (deg) | Not found in any readable source | [UNCONFIRMED] | none |
| Output update rate, latency vs filter setting | Not found | [UNCONFIRMED] | none |
| Power modes (NOM/LPM1–3, poll times) | Not found | [UNCONFIRMED] | none |
| RAW ANGLE vs ANGLE, ZPOS/MPOS/MANG | Exist per the datasheet; register-level semantics not verified here | [UNCONFIRMED] detail | none read |
| STATUS bits MH (magnet too strong), ML (too weak), MD (detected) | Named in the question; not verified against the PDF | [UNCONFIRMED] | none |
| Burn commands (ZPOS/MPOS/MANG OTP) | Not verified; OTP writes are one-time and should be avoided during development | [UNCONFIRMED] detail | none |
| Temperature drift | Not found | [UNCONFIRMED] | none |
| DIR pin | Sets output polarity relative to rotation direction; described in the ams-era datasheet | [MIRROR] for existence | [Mouser search snippet](https://www.mouser.com/datasheet/2/588/AS5600-SO_EK_AB_Operation_Manual-372042.pdf) (search snippet) |

Note on the 0.0879° figure: at a joint with ratio R, one AS5600 LSB is worth 0.0879° of joint motion, which is 0.0879 × R motor-encoder counts (see section 4 for the numbers).

---

## 2. Magnet placement and error vs misalignment

**Magnet size.** The question's Ø4×2 mm magnet is below the usual Ø6×2.5 mm sizing used in ams-family guidance. Ams magnet-selection material is in the AN000271 family but could not be read. The only reference point I found for a ~Ø6×3 mm magnet is the TI simulation set ([SBAA539 section 4](https://ti.com/lit/pdf/SBAA539)), which uses Ø6×3 mm at 4 mm sensor distance for a different (Hall) sensor. Whether Ø4×2 mm produces 30–90 mT at the chip at your air gap is **[UNCONFIRMED]**. Measure it: read the AS5600 AGC and MAGNITUDE registers at the intended gap and check AGC is near mid-range.

**Air gap and lateral tolerance.** Typical gap 0.5–3 mm [MIRROR]. The ±0.25 mm radial-displacement figure in the question is only from a forum post about the AS5600L with Ø6 mm magnet, not the AS5600 datasheet ([Hackaday log 194869](https://hackaday.io/project/180493/log/194869)), so treat it as **[UNCONFIRMED]** for this project.

**Error vs misalignment (the important part).** The only quantitative source I could read is TI SBAA539 (Achieving Highest System Angle Sensing Accuracy, SBAA539A, Mar 2022 / rev May 2023), section 4 "Mechanical Error Sources" (pp. 11–17). It simulates a Ø6×3 mm magnet at 4 mm sensor distance for a TMAG5170 Hall sensor, so the magnitudes apply to that sensor, not the AS5600. The qualitative conclusions do carry over.

- Radial eccentricity: "An offset from center of 0.1 mm produces the following errors" (Figs. 4-8 to 4-14). The error curves are figures; the peak numbers could not be extracted from the text layer. **[SRC]** the 0.1 mm case, **[UNCONFIRMED]** the peak degree value.
- Magnet tilt: 2° of magnet tilt is the simulated case (Figs. 4-2 to 4-7). Peak values are in figures only. **[SRC]** 2°, **[UNCONFIRMED]** peak.
- Sensor tilt: "rotation by just a few degrees" (Figs. 4-15 to 4-21). **[SRC]** qualitative only.
- Position offset of the sensor: 0.5 mm in both X and Y (Figs. 4-22 to 4-28). **[SRC]** 0.5 mm, **[UNCONFIRMED]** peak.
- Shape of the error: all eccentricity and tilt errors are a sinusoid with one period per mechanical revolution (first harmonic dominant). This is stated in the TI note's Fig. 6-1 description: the cyclical amplitude varies during one rotation, and the error is zero at the axis crossings. **[SRC]** qualitative.

**Derived estimate (my own, not sourced, verify by measurement).** For a dipole-like field and sensor offset e from the rotation axis at gap d, the first-order direction error amplitude is roughly e/d rad (small angle). With e = 0.1 mm and d = 1 mm this would be about 5.7° peak, which seems large compared with typical reports, so the model is probably too crude. **[UNCONFIRMED]**. Do not put this number in the spec.

**Consequence for the project.** Even small eccentricity gives a first-harmonic error that is far larger than the 0.088° LSB. Calibration in section 3 is therefore mandatory, not optional, for absolute joint position to reach a useful accuracy.

---

## 3. Calibration methods for eccentric magnetic encoders

Source for (a) and (b): TI SBAA539 section 6, "Calibration Methods" (pp. 21–22). This is the best primary source found.

**(a) Harmonic (Fourier) compensation.** TI: "the error is cyclical... it is possible to make an approximation using the sum of the combination of a sine and cosine value of each harmonic... after correcting the first 4 harmonics" [SRC]. Model:

  error(θ) ≈ a1·sinθ + b1·cosθ + a2·sin2θ + b2·cos2θ + a3·sin3θ + b3·cos3θ + a4·sin4θ + b4·cos4θ

Fit by linear least squares against reference angle minus measured angle. The project's version uses the motor encoder as reference (section 3c). Use 1st harmonic first; add 2nd only if residual is structured; check residual against a held-out sweep.

**(b) Lookup table with interpolation.** TI: "a multi-point lookup table to generate a piecewise approximation... linear between known values" [SRC]. TI shows 8-, 16-, and 32-point tables (Figs. 6-2 to 6-4): more points → closer to the true curve. Exact residual numbers for each N are in figures only **[UNCONFIRMED]**.

Forum evidence on LUT implementation (non-authoritative): SimpleFOC community thread on eccentricity calibration, which reports linear interpolation, LUT size tied to pole pairs and stair-stepping without interpolation. [SimpleFOC forum topic 2212](https://community.simplefoc.com/t/simplefoc-sensor-eccentricity-calibration/2212). The maintainers note the eccentricity LUT addresses low-frequency error, while high-frequency ripple is cogging and needs a separate current-based calibration. Ben Katz's method is cited as the origin (offset plus eccentricity via forward/reverse open-loop sweeps; LUT of radians of error, linearly interpolated).

**(c) Reference-based calibration using the motor encoder.** Not found as a published procedure for AS5600 on geared joints. Closest sourced material: the SimpleFOC/Katz approach (open-loop forward and reverse sweep, sensor angle vs reference angle, difference stored as LUT) [SimpleFOC topic 2212](https://community.simplefoc.com/t/simplefoc-sensor-eccentricity-calibration/2212). The project adaptation (motor angle × gear ratio as reference, slow sweep, forward and reverse) is an engineering extrapolation, **[UNCONFIRMED]** as a validated method for this hardware.

Separation of eccentricity from backlash: the eccentricity error is a function of joint angle, the same in both directions. Backlash shows as a direction-dependent difference (hysteresis loop). Averaging forward and reverse sweeps at each angle cancels the backlash offset to first order, leaving the eccentricity term. This is standard reasoning; no single source found that states it for AS5600 **[UNCONFIRMED]** as a validated claim.

**(d) Points and revolutions; limited-range joints.** Not sourced. Engineering guidance:
- Harmonic fit: at least 4× the number of unknowns; with 8 harmonic coefficients, sample at least ~32 points per the TI 8/16/32 comparison, but the TI figures do not give a count-to-error mapping **[UNCONFIRMED]**.
- Limited-range joints (for example ±100°): a full-revolution Fourier fit is ill-conditioned on a partial sweep. Options: fit only the first harmonic over the used range, or use a LUT over the used range only, with clamping outside it. Both are standard practice but no source found **[UNCONFIRMED]**.

---

## 4. Dual-encoder practice on geared joints

Numbers below are **[DERIVED]** from the project's ratios and the MT6816 16384 counts/turn.

| Joint | Ratio (motor:joint) | Motor counts per joint rev | Motor counts per joint degree | Motor counts per AS5600 LSB (0.0879°) |
|---|---|---|---|---|
| J1 | 36.25 | 593,920 | 1649.8 | 145.0 |
| J2 | 88.33 | 1,447,253 | 4020.1 | 353.3 |
| J3 | 36 | 589,824 | 1638.4 | 144.0 |

Motor encoder alone: 360/16384 = 0.022° per count at the motor, which after the gearbox is far finer than the AS5600 at the joint.

**Practice (sourced).**
- A joint encoder (absolute, output side) plus a motor encoder is the standard dual-loop arrangement. The motor encoder gives commutation and velocity, the output encoder gives true position. [Synapticon dual-loop control](https://www.synapticon.com/en/motion-control-academy/dual-loop-positionsregelung): "a single motor encoder cannot detect the load-side position errors that backlash creates" [SRC via search summary, not verified in full].
- Backlash measured as the difference between motor-side and output-side readings during direction reversal. Polito group: "for a direct measurement of the backlash, two encoders are needed, one at the input (i.e., on the motor) and one at the output (i.e., on the link) of the joint" [Polito virtual backlash abstract](https://iris.polito.it/retrieve/c7cea9b2-8612-4cf2-8bc6-81e876563405/conv_abstract_virtual_measurement_of_backlash_in_industrial_manipulators.pdf). Confirmed by search snippet only, not full PDF read.
- Industrial dual-encoder hardware: [HEIDENHAIN KCI 120 Dplus](https://www.heidenhain.us/?p=17702) reads motor and gearbox-output scales through one head, marketed for counteracting gearbox inaccuracy in robots (marketing, not a method paper).
- Patent on single-encoder backlash monitoring: [US 11602838](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11602838) (gear backlash in an industrial robot joint from motor encoder only).

**Backlash magnitudes.** Budget planetary (NEMA-type) gearboxes: ≤1° / 15–30 arcmin is the usual vendor claim **[UNCONFIRMED]** for the specific gearbox in the project; check its datasheet. GT2 and HTD3M belt backlash: **[UNCONFIRMED]**; belt backlash is mostly pulley play and tooth clearance, and needs measurement. Do not assume values.

**Compensation strategies (sourced in principle, not validated numbers).**
- Direction-dependent offset: store a backlash offset, add it on direction reversal. Supported by the dual-encoder backlash literature above.
- Approach from one side: always approach the target from the same direction (common practice, **[UNCONFIRMED]** source).
- Output-side closed loop with dead band: close the loop on the AS5600 with a dead band equal to the measured backlash to avoid hunting. Reasoning only; no source found.
- Preload: removes backlash at the cost of friction and wear. No source read.

---

## 5. Belt-slip and magnet-fault detection

**Belt slip / tooth jump.** Sourced in principle from patents:
- Relative motion between motor-side and driven-side encoders, compared against a threshold over a window: [JP-style injection molding patent US 8884775 family / Justia](https://patents.justia.com/patent/8884775) ("relative speed difference between the rotational speed of the driving-side... and driven-side", detected over a set period after start from rest).
- Two-encoder absolute position difference with a magnitude threshold and count threshold before alarm: a steering-device patent (search snippet, [USPTO 11679801](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11679801)).
- Robot joint: "Slipped belt can also manifest itself as inconsistent readings between redundant position sensors... at robot joints and primary position sensors... connected to the motors" [robot condition monitoring patent, search snippet]. Source: [USPTO 11650581](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11650581).

Threshold values: **[UNCONFIRMED]**. Practical starting point: a difference beyond (backlash + eccentricity residual + a margin) for N consecutive samples after a settled move. Numbers must be measured.

**Magnet problems at runtime.** Use STATUS MD/ML/MH and AGC: AGC near 0 or at the top of range means gap or magnet problems [MIRROR for the AGC range; MH/ML semantics UNCONFIRMED against PDF]. MAGNITUDE falls with gap increase. Flag if AGC leaves the middle band or if MD drops.

---

## 6. TCA9548A practicalities

Source: TI TCA9548A datasheet, Rev H (SCPS207H, rev Sep 2024), fetched from [ti.com/lit/ds/symlink/tca9548a.pdf](https://www.ti.com/lit/ds/symlink/tca9548a.pdf) and read via pdftotext. **[SRC]** unless noted. Page numbers are from the datasheet footers.

- Address: 0x70 with A2=A1=A0=0 (Table 7-1, p. 17). Address byte is 1110 A2 A1 A0 (Fig. 7-3, 7-1).
- Control register: single 8-bit register (Table 7-2, p. 18). Bit n = 1 enables channel n. 0x00 = all channels disabled (power-up/reset default). Write one byte to 0x70; no register address.
- Switching/propagation: tpd 0.3 ns (C_L = 15 pF) to 1 ns (C_L = 50 pF) through the switch; trst (RESET to SDA clear) max 500 ns (Section 5.8, p. 8).
- I2C speed: 0–400 kHz (Fast-mode), 100 kHz standard mode (Section 5.6, 1 and 6).
- RESET: active-low, must be pulled up to VCC; min pulse tW(L) listed as 6 ns in the Section 5.7 table (p. 8). Use a longer pulse in practice **[UNCONFIRMED] practical value**.
- Pull-ups: each downstream channel SDn/SCn is pulled up to its own VDPUn; upstream SDA/SCL to VDPUM. Per-channel pull-up is the datasheet recommendation (pin table p. 4–5, footnote on VDPUX).
- Bus capacitance: Cb ≤ 400 pF per bus line (Section 5.6). Pull-up sizing: see TI I2C pull-up application report (linked from the datasheet).
- 5 V tolerant I/O: stated in features [SRC].
- Power-up: all channels deselected after POR (Section 7.4.2, p. 21–22). Re-select the channel after any reset.

**Overhead per switch.** Each channel switch is one I2C write (address + 1 byte + stop). At 400 kHz that is about 27 bits, roughly 70 µs per switch **[DERIVED]**. Three joints read in a loop are three switch writes + three AS5600 read transactions.

**ESP32 Wire + TCA9548A known issues.** Not found in a source read. Common reports involve bus lockups after a reset-less power glitch; **[UNCONFIRMED]**. Mitigation: keep the mux RESET wired to a GPIO for recovery.

---

## 7. Practical limits of the AS5600 as a joint encoder

- Noise / LSB jitter: TI SBAA539 section 5 gives quantization error ≤ 1/2 LSB per sample and input-referred noise effects [SRC qualitative]. AS5600 noise figure: **[UNCONFIRMED]**.
- Filter latency: slow filter 16x by default; fast filter only when input change exceeds FTH [MIRROR]. Latency in ms vs setting: **[UNCONFIRMED]**.
- Speed limit vs update rate: update rate **[UNCONFIRMED]**. Estimate in project units: at a joint speed of ω deg/s, the AS5600 sees one LSB every 0.0879/ω s; with the datasheet update rate unknown, sample rate required is unknown.
- Hysteresis on or off for a joint: the AS5600 hysteresis (1–3 LSB, plus fixed 10 LSB at the 0/360 wrap) is a deadband that holds the output still near a reading change. For a joint that must be tracked through slow motion and reversals, it adds up to 3 LSB (0.26° at the joint) of dead zone **[DERIVED]** and would hide small backlash-related changes; leave hysteresis off (HYST = 0) and filter in software. The 10-LSB wrap hysteresis is fixed and cannot be disabled per the mirror text **[MIRROR]**.
- Recommendation derived from the above: HYST off, slow filter at default or 8x, fast filter off, and handle noise in the ESP32 using a short moving average. Verify against the ams PDF.

---

## Sources

1. TI, *Achieving Highest System Angle Sensing Accuracy*, SBAA539A (2022/2023): [https://ti.com/lit/pdf/SBAA539](https://ti.com/lit/pdf/SBAA539). Fetched and read (local copy).
2. TI, *TCA9548A Low-Voltage 8-Channel I2C Switch with Reset*, SCPS207H (rev Sep 2024): [https://www.ti.com/lit/ds/symlink/tca9548a.pdf](https://www.ti.com/lit/ds/symlink/tca9548a.pdf). Fetched and read (local copy).
3. ams OSRAM, *AS5600 datasheet* DS000365: primary PDF not reachable. Mirrors used with caution: [Mouser AMS_AS5600_Datasheet_EN.PDF](https://www.mouser.com/pdfDocs/AMS_AS5600_Datasheet_EN.PDF) (search snippet only), [alldatasheet 6113/34](https://www.alldatasheet.net/html-pdf/1452014/OSRAM/AS5600/6113/34/AS5600.html) (snippet), [Mouser DS000365 link](https://www.mouser.com/datasheet/2/588/AS5600_DS000365_5_00-1877365.pdf) (access denied).
4. ams AN000271, *Magnet selection guide / AnglePositionOnAxis*: [Mouser AN000271](https://www.mouser.com/pdfDocs/AnglePositionOnAxis_AN000271_2-00.pdf) (fetch timed out, not read); [ams magnet selection guide](https://look.ams-osram.com/m/1f9fec31c21d8f4d/original/Magnet-selection-guide-rotary-magnetic-position-sensors.pdf) (404).
5. ams OSRAM AS5600 product page: [https://ams-osram.com/products/sensor-solutions/position-sensors/ams-as5600-position-sensor](https://ams-osram.com/products/sensor-solutions/position-sensors/ams-as5600-position-sensor). Only a press release (no datasheet content).
6. Soldered, AS5600 overview and troubleshooting (address, magnet distance): [https://docs.soldered.com/as5600/overview/](https://docs.soldered.com/as5600/overview/), [https://docs.soldered.com/as5600/arduino/troubleshooting/](https://docs.soldered.com/as5600/arduino/troubleshooting/)
7. Hackaday log on AS5600L displacement (forum-level, AS5600L): [https://hackaday.io/project/180493/log/194869](https://hackaday.io/project/180493/log/194869)
8. SimpleFOC community, *Sensor Eccentricity Calibration*: [https://community.simplefoc.com/t/simplefoc-sensor-eccentricity-calibration/2212](https://community.simplefoc.com/t/simplefoc-sensor-eccentricity-calibration/2212)
9. ODrive forum, *Encoder Eccentricity Correction*: [https://discourse.odriverobotics.com/t/encoder-eccentricity-correction/6787](https://discourse.odriverobotics.com/t/encoder-eccentricity-correction/6787)
10. Synapticon, *Dual-loop position control with two encoders*: [https://www.synapticon.com/en/motion-control-academy/dual-loop-positionsregelung](https://www.synapticon.com/en/motion-control-academy/dual-loop-positionsregelung)
11. Politecnico di Torino, *Virtual measurement of backlash in industrial manipulators* (conference abstract): [https://iris.polito.it/retrieve/c7cea9b2-8612-4cf2-8bc6-81e876563405/conv_abstract_virtual_measurement_of_backlash_in_industrial_manipulators.pdf](https://iris.polito.it/retrieve/c7cea9b2-8612-4cf2-8bc6-81e876563405/conv_abstract_virtual_measurement_of_backlash_in_industrial_manipulators.pdf)
12. HEIDENHAIN KCI 120 Dplus (dual encoder, marketing): [https://www.heidenhain.us/?p=17702](https://www.heidenhain.us/?p=17702)
13. US 11602838, process for monitoring backlash in a robot joint gear: [https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11602838](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11602838)
14. US 8884775, belt monitoring (injection molding; relative speed difference): [https://patents.justia.com/patent/8884775](https://patents.justia.com/patent/8884775)
15. US 11679801, steering device tooth-jump detection (search snippet): [https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11679801](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11679801)
16. US 11650581, condition monitoring incl. slipped belt at robot joints (search snippet): [https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11650581](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11650581)
17. Allegro, *Guidelines for Using Allegro Angular Sensors* (offset ±1.5 mm tested; not AS5600, same physics): [https://allegromicro.com/insights-and-innovations/technical-documents/hall-effect-sensor-ic-publications/guidelines-for-using-allegro-angular-sensors](https://allegromicro.com/insights-and-innovations/technical-documents/hall-effect-sensor-ic-publications/guidelines-for-using-allegro-angular-sensors) (search snippet only)

---

## Uncertainties

- **AS5600 datasheet primary not read.** All register, magnet and filter facts marked [MIRROR] must be checked against ams DS000365 before the spec is written.
- **Unconfirmed numbers:** INL/accuracy in degrees; I2C speed (400 kHz vs 1 MHz claim); output update rate; filter latency in ms; noise in LSB; temperature drift; STATUS bit semantics (MH/ML/MD); burn/OTP details; DIR pin semantics; Ø4×2 mm magnet field at chip and usable air gap.
- **Eccentricity error peak values:** SBAA539 figures give curves for 0.1 mm eccentricity, 2° tilt and 0.5 mm offset, but the peak degrees are only in figures, not extractable from the text layer. The TI simulations use a TMAG5170 Hall sensor, not the AS5600.
- **Derived e/d estimate in section 2** is my own rough model, not sourced, not to be used in the spec.
- **Calibration procedure details:** the motor-encoder-referenced sweep (section 3c), points needed (3d), and partial-range handling have no validated source.
- **Backlash values:** no source for the project's specific planetary gearbox or for GT2/HTD3M belt backlash.
- **Belt-slip thresholds:** no numbers found; must be measured.
- **TCA9548A + ESP32 Wire issues:** no source read; the RESET pulse width practical value is unconfirmed.
- Search-only sources (snippets, not full PDFs read) are: AS5600 mirrors, Polito abstract, Synapticon page, the three patents, Allegro guidelines, the SimpleFOC and ODrive forum posts. Treat their statements as leads.
