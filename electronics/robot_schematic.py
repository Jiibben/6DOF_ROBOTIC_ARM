#!/usr/bin/env python3
"""
6-DOF hybrid robot arm: power, safety and signal architecture.

Renders a colour-coded schematic to robot_schematic.svg and robot_schematic.png
using schemdraw (>= 0.15) with the matplotlib backend.

Layout is coordinate-driven: every block, pin and wire sits on an explicit
grid so routing stays orthogonal and labels never collide. Where two wires
from different nets must cross, the vertical wire gets a small "hop" arc so
the crossing can't be mistaken for a junction (junctions are always dotted).

    pip install schemdraw matplotlib
    python robot_schematic.py
"""
from __future__ import annotations

import matplotlib
matplotlib.use('Agg')  # headless: file output only, no GUI backend needed

import schemdraw
import schemdraw.elements as elm
from schemdraw.segments import Segment, SegmentArc, SegmentPoly, SegmentText

schemdraw.use('matplotlib')

# --------------------------------------------------------------------------
# Style
# --------------------------------------------------------------------------
FONT = 'DejaVu Sans'
LW_WIRE = 1.8
LW_POWER = 2.4
LEAD = 0.5          # pin stub length
HOP_R = 0.22        # radius of crossing hops
POWER_NETS = {'L', 'N', 'PE', '24V', '12V', '5V', '3V3', 'GND'}

NET = {
    'L':     '#8B4513',   # AC line (brown)
    'N':     '#1565C0',   # AC neutral (blue)
    'PE_G':  '#2E7D32',   # protective earth (green / yellow stripes)
    'PE_Y':  '#F9D71C',
    '24V':   '#D32F2F',   # red
    '12V':   '#F57C00',   # orange
    '5V':    '#E3B000',   # yellow (darkened so it reads on white)
    '3V3':   '#2E9E44',   # green
    'GND':   '#111111',   # black
    'CAN':   '#7B1FA2',   # purple
    'UART':  '#00838F',   # teal
    'I2C':   '#C2185B',   # magenta
    'SERVO': '#00695C',   # dark teal (bundled servo bus)
    'MECH':  '#555555',   # mechanical linkage
}

FILL = {
    'ac':    '#FBEFE6',
    'psu':   '#FDECEC',
    'gnd':   '#ECEFF1',
    'logic': '#EAF5EC',
    'mcu':   '#E8F0FB',
    'can':   '#F3E8F7',
    'servo': '#E3F4F3',
    'i2c':   '#FCE8F0',
    'buck':  '#FFF8DC',
}
EDGE = '#37474F'
TEXT = '#212121'
SUBTEXT = '#546E7A'


# --------------------------------------------------------------------------
# Drawing primitives
# --------------------------------------------------------------------------
class Shape(elm.Element):
    """Free-form element whose segments are given in drawing coordinates."""

    def __init__(self, segments, **kwargs):
        super().__init__(**kwargs)
        self.segments.extend(segments)


def add_shape(d, segments):
    d.add(Shape(segments).at((0, 0)).theta(0))


def text(d, xy, s, size=8, color=TEXT, align=('center', 'center'), rot=0):
    add_shape(d, [SegmentText(xy, s, align=align, fontsize=size, color=color,
                              font=FONT, rotation=rot, zorder=6)])


def block(d, x0, y0, x1, y1, title, sub=None, pins=(), fill='#F5F5F5',
          title_xy=None, title_size=9.5, pin_size=7.2):
    """Rounded box with pin stubs.

    pins: (key, label, side, pos, net) with side in 'LRTB' and pos the
    absolute y (L/R) or x (T/B) of the pin. Returns {key: anchor_xy}, the
    anchor being the outer end of the stub.
    """
    segs = [SegmentPoly([(x0, y0), (x0, y1), (x1, y1), (x1, y0)],
                        cornerradius=0.3, color=EDGE, fill=fill, lw=1.4,
                        zorder=1)]
    tx, ty = title_xy or ((x0 + x1) / 2, (y0 + y1) / 2)
    if sub:
        segs.append(SegmentText((tx, ty + 0.12), title, align=('center', 'bottom'),
                                fontsize=title_size, color=TEXT, font=FONT, zorder=6))
        segs.append(SegmentText((tx, ty - 0.12), sub, align=('center', 'top'),
                                fontsize=6.8, color=SUBTEXT, font=FONT, zorder=6))
    else:
        segs.append(SegmentText((tx, ty), title, align=('center', 'center'),
                                fontsize=title_size, color=TEXT, font=FONT, zorder=6))

    anchors = {}
    for key, label, side, pos, net in pins:
        color = NET['PE_G'] if net == 'PE' else NET[net]
        if side == 'L':
            edge, anchor = (x0, pos), (x0 - LEAD, pos)
            lxy, al, rot = (x0 + 0.15, pos), ('left', 'center'), 0
        elif side == 'R':
            edge, anchor = (x1, pos), (x1 + LEAD, pos)
            lxy, al, rot = (x1 - 0.15, pos), ('right', 'center'), 0
        elif side == 'T':
            edge, anchor = (pos, y1), (pos, y1 + LEAD)
            lxy, al, rot = (pos, y1 - 0.15), ('center', 'top'), 0
        else:  # 'B'
            edge, anchor = (pos, y0), (pos, y0 - LEAD)
            lxy, al, rot = (pos, y0 + 0.15), ('center', 'bottom'), 0
        lw = LW_POWER if net in POWER_NETS else 3.2 if net == 'SERVO' else LW_WIRE
        segs.append(Segment([edge, anchor], color=color, lw=lw, zorder=2))
        if label:
            segs.append(SegmentText(lxy, label, align=al, fontsize=pin_size,
                                    color=TEXT, font=FONT, rotation=rot, zorder=6))
        anchors[key] = anchor
    add_shape(d, segs)
    return anchors


# --------------------------------------------------------------------------
# Wiring with automatic crossing hops
# --------------------------------------------------------------------------
WIRES: list[dict] = []
DOTS: list[tuple] = []


def wire(net, *pts, lw=LW_WIRE):
    """Orthogonal polyline. Consecutive points must share x or y."""
    WIRES.append({'net': net, 'pts': [(float(x), float(y)) for x, y in pts], 'lw': lw})


def dot(net, xy):
    DOTS.append((net, xy))


def _segments(w):
    p = w['pts']
    return list(zip(p[:-1], p[1:]))


def _crossings(idx, a, b):
    """y-coords where vertical segment a-b of wire idx crosses another wire."""
    eps = 1e-6
    x = a[0]
    ylo, yhi = sorted((a[1], b[1]))
    hits = []
    for j, other in enumerate(WIRES):
        if j == idx:
            continue
        for c, e in _segments(other):
            if abs(c[1] - e[1]) > eps:          # only horizontal segments
                continue
            xlo, xhi = sorted((c[0], e[0]))
            y = c[1]
            if xlo + eps < x < xhi - eps and ylo + eps < y < yhi - eps:
                hits.append(y)
    return sorted(set(hits))


def render_wires(d):
    for i, w in enumerate(WIRES):
        pe = w['net'] == 'PE'
        color = NET['PE_G'] if pe else NET[w['net']]
        segs = []
        for a, b in _segments(w):
            vertical = abs(a[0] - b[0]) < 1e-6 and abs(a[1] - b[1]) > 1e-6
            hops = _crossings(i, a, b) if vertical else []
            if not hops:
                segs.append(Segment([a, b], color=color, lw=w['lw'],
                                    capstyle='round', joinstyle='round', zorder=3))
                continue
            x = a[0]
            up = b[1] > a[1]
            ys = hops if up else hops[::-1]
            cur = a[1]
            for y in ys:
                stop = y - HOP_R if up else y + HOP_R
                segs.append(Segment([(x, cur), (x, stop)], color=color,
                                    lw=w['lw'], zorder=3))
                segs.append(SegmentArc((x, y), 2 * HOP_R, 2 * HOP_R,
                                       theta1=-90, theta2=90, color=color,
                                       lw=w['lw'], zorder=3))
                cur = y + HOP_R if up else y - HOP_R
            segs.append(Segment([(x, cur), b], color=color, lw=w['lw'], zorder=3))
        if pe:  # green/yellow striped earth conductor
            segs += [Segment(s.path, color=NET['PE_Y'], lw=w['lw'], ls=(0, (3, 3)),
                             zorder=4) for s in segs if isinstance(s, Segment)]
        add_shape(d, segs)
    for net, xy in DOTS:
        d.add(elm.Dot(radius=0.12).at(xy).color(NET[net]).zorder(7))


def net_label(d, xy, s, net, align=('left', 'bottom'), size=7.5):
    text(d, xy, s, size=size, color=NET[net], align=align)


# --------------------------------------------------------------------------
# Schematic
# --------------------------------------------------------------------------
def build() -> schemdraw.Drawing:
    d = schemdraw.Drawing(show=False)
    d.config(fontsize=8, font=FONT, lw=1.6, inches_per_unit=0.3, margin=0.6)

    # Lane heights shared by several blocks
    Y24 = 40.0       # +24 V rail / switched rail
    Y12 = 2.0        # +12 V rail / switched rail
    X_ES = 34.5      # E-stop mechanical link

    # ===================== 1. POWER INPUT & SUPPLIES ======================
    mains = block(d, 0, 18.5, 3.4, 25.5, '230 V~', 'MAINS\nL · N · PE',
                  title_xy=(1.55, 23.0), fill=FILL['ac'], pins=[
                      ('L', 'L', 'R', 24, 'L'),
                      ('N', 'N', 'R', 22, 'N'),
                      ('PE', 'PE', 'R', 20, 'PE')])

    wago = block(d, 5.9, 18, 10.3, 26, 'WAGO', '221-413\n(L, N)\n221-415\n(PE)',
                 title_xy=(8.25, 22.6), fill=FILL['ac'], pin_size=6.4, pins=[
                     ('iL', '', 'L', 24, 'L'),
                     ('iN', '', 'L', 22, 'N'),
                     ('iPE', '', 'L', 20, 'PE'),
                     ('tL', 'L', 'T', 7.0, 'L'),
                     ('tN', 'N', 'T', 8.0, 'N'),
                     ('tPE', 'PE', 'T', 9.0, 'PE'),
                     ('bCH', 'CH', 'B', 6.6, 'PE'),
                     ('bPE', 'PE', 'B', 7.6, 'PE'),
                     ('bN', 'N', 'B', 8.6, 'N'),
                     ('bL', 'L', 'B', 9.6, 'L')])
    for k in ('L', 'N', 'PE'):
        wire(k, mains[k], wago['i' + k], lw=LW_POWER)

    psu24 = block(d, 12, 31, 17.6, 41.6, 'MEAN WELL', 'LRS-350-24\n24 V · 14.6 A',
                  title_xy=(14.8, 35.4), fill=FILL['psu'], pins=[
                      ('L', 'L', 'L', 40, 'L'),
                      ('N', 'N', 'L', 38.5, 'N'),
                      ('PE', 'PE', 'L', 37, 'PE'),
                      ('V+', '+V', 'R', Y24, '24V'),
                      ('V-a', '−V', 'R', 38, 'GND'),
                      ('V-b', '−V', 'R', 33, 'GND')])
    psu12 = block(d, 12, 0.8, 17.6, 11, 'MEAN WELL', 'LRS-150-12\n12 V · 12.5 A',
                  title_xy=(14.8, 5.6), fill=FILL['psu'], pins=[
                      ('L', 'L', 'L', 9.5, 'L'),
                      ('N', 'N', 'L', 8, 'N'),
                      ('PE', 'PE', 'L', 6.5, 'PE'),
                      ('V-', '−V', 'R', 9, 'GND'),
                      ('V+', '+V', 'R', Y12, '12V')])

    # AC fan-out: the order of the risers keeps every route crossing-free
    wire('L', wago['tL'], (7.0, 40), psu24['L'], lw=LW_POWER)
    wire('N', wago['tN'], (8.0, 38.5), psu24['N'], lw=LW_POWER)
    wire('PE', wago['tPE'], (9.0, 37), psu24['PE'], lw=LW_POWER)
    wire('L', wago['bL'], (9.6, 9.5), psu12['L'], lw=LW_POWER)
    wire('N', wago['bN'], (8.6, 8), psu12['N'], lw=LW_POWER)
    wire('PE', wago['bPE'], (7.6, 6.5), psu12['PE'], lw=LW_POWER)
    wire('PE', wago['bCH'], (6.6, 15.2), lw=LW_POWER)
    d.add(elm.GroundChassis().at((6.6, 15.2)).theta(0).color(NET['PE_G']))
    text(d, (6.1, 14.0), 'CHASSIS\nPE bond', size=6.8, color=NET['PE_G'],
         align=('right', 'top'))

    # ======================= 2. FUSING & E-STOP ===========================
    # +24 V: PSU -> F1 -> S1-1 (11-12) -> Makerbase drivers
    wire('24V', psu24['V+'], (19, Y24), lw=LW_POWER)
    d.add(elm.FuseIEC(lw=LW_POWER).at((19, Y24)).to((22, Y24)).color(NET['24V'])
          .label('F1  10 A ATO', loc='top', fontsize=7.5))
    wire('24V', (22, Y24), (33, Y24), lw=LW_POWER)
    es1 = d.add(elm.Button(nc=True, lw=LW_POWER).at((33, Y24)).to((36, Y24))
                .color(NET['24V']).flip())
    text(d, (33.15, Y24 + 0.35), '11', size=6.5, align=('center', 'bottom'))
    text(d, (35.85, Y24 + 0.35), '12', size=6.5, align=('center', 'bottom'))
    net_label(d, (23, Y24 + 0.2), '+24 V', '24V')

    # +12 V: PSU -> F2 -> tap (buck) -> S1-2 (21-22) -> Waveshare
    wire('12V', psu12['V+'], (19, Y12), lw=LW_POWER)
    d.add(elm.FuseIEC(lw=LW_POWER).at((19, Y12)).to((22, Y12)).color(NET['12V'])
          .label('F2  7.5 A ATO', loc='top', fontsize=7.5))
    wire('12V', (22, Y12), (33, Y12), lw=LW_POWER)
    d.add(elm.Button(nc=True, lw=LW_POWER).at((33, Y12)).to((36, Y12)).color(NET['12V']))
    text(d, (33.15, Y12 - 0.35), '21', size=6.5, align=('center', 'top'))
    text(d, (35.85, Y12 - 0.35), '22', size=6.5, align=('center', 'top'))
    net_label(d, (27, Y12 + 0.2), '+12 V (fused)', '12V')

    # Mechanical link of the two NC poles (dashed = not electrical)
    add_shape(d, [Segment([(X_ES, Y24 - 0.3), (X_ES, Y12 + 0.3)],
                          color=NET['MECH'], lw=1.3, ls='--', zorder=2)])
    text(d, (X_ES + 0.9, 22.5),
         'S1  EMERGENCY STOP  (mushroom, latching, 2 × NC)\n'
         'S1-1 (11-12) breaks +24 V   ·   S1-2 (21-22) breaks +12 V',
         size=7, color=NET['MECH'], align=('center', 'center'), rot=90)

    # ======================== 5. COMMON STAR GROUND =======================
    star = block(d, 24, 22, 30, 34.5, 'STAR GND', 'WAGO 221-415\nsingle point',
                 title_xy=(27, 29.4), fill=FILL['gnd'], pin_size=6.6, pins=[
                     ('24', '24V COM', 'L', 33, 'GND'),
                     ('12', '12V COM', 'L', 25, 'GND'),
                     ('esp', 'ESP32', 'R', 31, 'GND'),
                     ('ws', 'WS', 'R', 24, 'GND'),
                     ('buck', 'BUCK', 'B', 27, 'GND')])
    wire('GND', psu24['V-b'], star['24'], lw=LW_POWER)
    wire('GND', psu12['V-'], (20, 9), (20, 25), star['12'], lw=LW_POWER)

    # ===================== 3. LOGIC POWER & ESP32 =========================
    buck = block(d, 24, 11, 30, 17, 'BUCK', 'DC-DC 12 V → 5 V',
                 title_xy=(27, 14.4), fill=FILL['buck'], pin_size=6.6, pins=[
                     ('vin', 'IN+', 'B', 26, '12V'),
                     ('gnd', 'GND', 'T', 27, 'GND'),
                     ('5v', '5V', 'R', 14, '5V')])
    wire('12V', (26, Y12), buck['vin'], lw=LW_POWER)
    dot('12V', (26, Y12))
    text(d, (25.8, 6.5), 'tap upstream\nof E-stop', size=6.5, color=NET['12V'],
         align=('right', 'center'))
    wire('GND', buck['gnd'], star['buck'], lw=LW_POWER)

    esp = block(d, 39, 9, 46, 36, 'ESP32', 'DevKit (30-pin)',
                title_xy=(42.5, 21.5), fill=FILL['mcu'], title_size=11, pins=[
                    ('gnd', 'GND', 'L', 31, 'GND'),
                    ('vin', 'VIN / 5V', 'L', 14, '5V'),
                    ('io5', 'GPIO5', 'R', 33, 'CAN'),
                    ('io4', 'GPIO4', 'R', 32, 'CAN'),
                    ('3v3', '3V3', 'R', 30.5, '3V3'),
                    ('io21', 'GPIO21 SDA', 'R', 26, 'I2C'),
                    ('io22', 'GPIO22 SCL', 'R', 25, 'I2C'),
                    ('io17', 'GPIO17 TX2', 'R', 11, 'UART'),
                    ('io16', 'GPIO16 RX2', 'R', 10, 'UART')])
    wire('5V', buck['5v'], esp['vin'], lw=LW_POWER)
    net_label(d, (35.6, 14.2), '+5 V', '5V')
    wire('GND', star['esp'], esp['gnd'], lw=LW_POWER)

    # ====================== 4a. CAN bus — Makerbase =======================
    can = block(d, 50, 29.5, 55, 37.3, 'SN65HVD230', 'CAN transceiver\n120 Ω on-board',
                title_xy=(52.5, 36.55), fill=FILL['can'], title_size=8,
                pin_size=6.6, pins=[
                    ('ctx', 'CTX', 'L', 33, 'CAN'),
                    ('crx', 'CRX', 'L', 32, 'CAN'),
                    ('vcc', '3V3', 'L', 30.5, '3V3'),
                    ('canh', 'CANH', 'R', 34.6, 'CAN'),
                    ('canl', 'CANL', 'R', 33.6, 'CAN'),
                    ('gnd', 'GND', 'R', 30.5, 'GND')])
    wire('CAN', esp['io5'], can['ctx'])
    wire('CAN', esp['io4'], can['crx'])
    wire('3V3', esp['3v3'], can['vcc'], lw=LW_POWER)
    text(d, (47.9, 33.15), 'TX', size=6.2, color=NET['CAN'], align=('center', 'bottom'))
    text(d, (47.9, 32.15), 'RX', size=6.2, color=NET['CAN'], align=('center', 'bottom'))
    wire('GND', can['gnd'], (56.3, 30.5))
    d.add(elm.Ground().at((56.3, 30.5)).theta(0).color(NET['GND']))

    mb_x = [58, 65, 72]
    # per the BOM and the assembly guide: the NEMA 17 (SERVO42D) drives J1 (base,
    # MG17 10:1 planetary); J2 and J3 are NEMA 23 on SERVO57D
    # (decided 2026-10-27, software/OPEN_QUESTIONS.md Q14)
    mb_model = ['SERVO42D', 'SERVO57D', 'SERVO57D']
    mb_motor = ['NEMA 17', 'NEMA 23', 'NEMA 23']
    mb = []
    for i, x in enumerate(mb_x):
        last = i == len(mb_x) - 1
        pins = [('v+', 'V+', 'L', Y24, '24V'), ('gnd', 'GND', 'L', 38, 'GND'),
                ('hi', 'CANH', 'L', 34.6, 'CAN'), ('lo', 'CANL', 'L', 33.6, 'CAN'),
                ('hi_o', 'CANH', 'R', 34.6, 'CAN'), ('lo_o', 'CANL', 'R', 33.6, 'CAN')]
        if not last:
            pins += [('v+_o', 'V+', 'R', Y24, '24V'), ('gnd_o', 'GND', 'R', 38, 'GND')]
        mb.append(block(d, x, 32, x + 4.6, 41.4, 'MAKERBASE',
                        f'MKS {mb_model[i]}\n{mb_motor[i]} · J{i + 1}\nCAN ID {i + 1}',
                        title_xy=(x + 2.3, 36.6), fill=FILL['can'], title_size=7.6,
                        pin_size=6.2, pins=pins))
    wire('24V', es1.end, mb[0]['v+'], lw=LW_POWER)
    net_label(d, (37, Y24 + 0.2), '+24 V_SW  (switched, to stepper drivers)', '24V')
    wire('GND', psu24['V-a'], mb[0]['gnd'], lw=LW_POWER)
    net_label(d, (37, 38.2), '24 V return → PSU −V', 'GND')
    wire('CAN', can['canh'], mb[0]['hi'])
    wire('CAN', can['canl'], mb[0]['lo'])
    for a, b in zip(mb, mb[1:]):
        wire('24V', a['v+_o'], b['v+'], lw=LW_POWER)
        wire('GND', a['gnd_o'], b['gnd'], lw=LW_POWER)
        wire('CAN', a['hi_o'], b['hi'])
        wire('CAN', a['lo_o'], b['lo'])
    # far-end CAN termination
    xt = 79.6
    wire('CAN', mb[-1]['hi_o'], (xt, 34.6))
    wire('CAN', mb[-1]['lo_o'], (78.6, 33.6), (78.6, 31.0), (xt, 31.0))
    d.add(elm.ResistorIEC().at((xt, 34.6)).to((xt, 31.0)).color(NET['CAN'])
          .label('R_T\n120 Ω', loc='bottom', fontsize=7))
    dot('CAN', (xt, 34.6))
    text(d, (71, 31.2), 'exactly 2 terminations: SN65 board + R_T\n'
         '57D: DIP SW1-1 OFF  ·  42D: 120 Ω cap removed', size=6.2,
         color=NET['CAN'], align=('left', 'top'))
    net_label(d, (55.7, 34.75), 'CAN_H', 'CAN', size=6.3)
    net_label(d, (55.7, 32.75), 'CAN_L', 'CAN', size=6.3)

    # ===================== 4b. I2C — TCA9548A + AS5600 ====================
    tca = block(d, 50, 14.2, 56, 27.6, 'TCA9548A', 'I²C mux\naddr 0x70\n(A0-A2 = GND)',
                title_xy=(53, 20.0), fill=FILL['i2c'], title_size=8.5,
                pin_size=6.6, pins=[
                    ('vin', 'VIN', 'T', 52, '3V3'),
                    ('sda', 'SDA', 'L', 26, 'I2C'),
                    ('scl', 'SCL', 'L', 25, 'I2C'),
                    ('gnd', 'GND', 'B', 53, 'GND'),
                    ('sd0', 'SD0', 'R', 26, 'I2C'), ('sc0', 'SC0', 'R', 25, 'I2C'),
                    ('sd1', 'SD1', 'R', 21, 'I2C'), ('sc1', 'SC1', 'R', 20, 'I2C'),
                    ('sd2', 'SD2', 'R', 16, 'I2C'), ('sc2', 'SC2', 'R', 15, 'I2C')])
    wire('3V3', (48, 30.5), (48, 29.0), (52, 29.0), tca['vin'], lw=LW_POWER)
    dot('3V3', (48, 30.5))
    net_label(d, (46.7, 30.65), '+3V3', '3V3', size=6.5)
    wire('I2C', esp['io21'], tca['sda'])
    wire('I2C', esp['io22'], tca['scl'])
    d.add(elm.Ground().at(tca['gnd']).theta(0).color(NET['GND']))
    # master-side pull-ups: the mux isolates its channels, so the ESP32 side
    # needs its own pair (SDA up, SCL down, like the channel pull-ups)
    d.add(elm.ResistorIEC().at((47.5, 26)).to((47.5, 27.6)).color(NET['I2C']))
    d.add(elm.Vdd().at((47.5, 27.6)).theta(0).color(NET['3V3']))
    text(d, (47.05, 26.8), '2k2', size=6.2, align=('right', 'center'))
    text(d, (47.5, 28.22), '+3V3', size=6, color=NET['3V3'])
    dot('I2C', (47.5, 26))
    d.add(elm.ResistorIEC().at((48.7, 25)).to((48.7, 23.4)).color(NET['I2C']))
    d.add(elm.Vdd().at((48.7, 23.4)).theta(180).color(NET['3V3']))
    text(d, (49.15, 24.2), '2k2', size=6.2, align=('left', 'center'))
    text(d, (48.7, 22.78), '+3V3', size=6, color=NET['3V3'])
    dot('I2C', (48.7, 25))

    for ch, (y_sd, y_sc) in enumerate([(26, 25), (21, 20), (16, 15)]):
        enc = block(d, 66, y_sc - 1.3, 70.6, y_sd + 1.3, f'AS5600  #{ch + 1}',
                    'angle encoder', title_xy=(68.6, (y_sd + y_sc) / 2 - 0.05),
                    fill=FILL['i2c'], title_size=7.4, pin_size=6.2, pins=[
                        ('sda', 'SDA', 'L', y_sd, 'I2C'),
                        ('scl', 'SCL', 'L', y_sc, 'I2C'),
                        ('vcc', '', 'T', 69.8, '3V3'),
                        ('gnd', '', 'B', 66.8, 'GND')])
        sd, sc = tca[f'sd{ch}'], tca[f'sc{ch}']
        wire('I2C', sd, enc['sda'])
        wire('I2C', sc, enc['scl'])
        net_label(d, (63.0, y_sd + 0.1), f'SDA{ch}', 'I2C', size=6.2)
        net_label(d, (63.0, y_sc - 0.12), f'SCL{ch}', 'I2C', size=6.2,
                  align=('left', 'top'))
        # 2.2 k pull-ups: SDA to +3V3 above, SCL to +3V3 below
        d.add(elm.ResistorIEC().at((59, y_sd)).to((59, y_sd + 1.9))
              .color(NET['I2C']))
        d.add(elm.Vdd().at((59, y_sd + 1.9)).theta(0).color(NET['3V3']))
        text(d, (58.55, y_sd + 1.0), '2k2', size=6.2, align=('right', 'center'))
        dot('I2C', (59, y_sd))
        d.add(elm.ResistorIEC().at((61, y_sc)).to((61, y_sc - 1.9))
              .color(NET['I2C']))
        d.add(elm.Vdd().at((61, y_sc - 1.9)).theta(180).color(NET['3V3']))
        text(d, (61.45, y_sc - 1.0), '2k2', size=6.2, align=('left', 'center'))
        dot('I2C', (61, y_sc))
        text(d, (59, y_sd + 2.55), '+3V3', size=6, color=NET['3V3'])
        text(d, (61, y_sc - 2.6), '+3V3', size=6, color=NET['3V3'])
        d.add(elm.Vdd().at(enc['vcc']).theta(0).color(NET['3V3']))
        text(d, (69.8, enc['vcc'][1] + 0.62), '+3V3', size=6, color=NET['3V3'])
        d.add(elm.Ground().at(enc['gnd']).theta(0).color(NET['GND']))

    # ================= 4c. UART — Waveshare + ST3215 servos ===============
    ws = block(d, 51, 6.5, 58.5, 11.8, 'WAVESHARE', 'Bus Servo Driver',
               title_xy=(55.2, 9.0), fill=FILL['servo'], title_size=8.5,
               pin_size=6.6, pins=[
                   ('tx', 'TX', 'L', 11, 'UART'),
                   ('rx', 'RX', 'L', 10, 'UART'),
                   ('gnd', 'GND', 'B', 52.5, 'GND'),
                   ('vin', 'VIN', 'B', 57, '12V'),
                   ('bus', 'BUS', 'R', 9.5, 'SERVO')])
    # Waveshare wiki for the Bus Servo Adapter (A): "the connection must be
    # RX-RX, TX-TX" -- the adapter's labels name the MCU pin they go to.
    wire('UART', esp['io17'], ws['tx'])
    wire('UART', esp['io16'], ws['rx'])
    text(d, (48.6, 11.15), 'TX2 →', size=6.2, color=NET['UART'], align=('center', 'bottom'))
    text(d, (48.6, 9.85), '← RX2', size=6.2, color=NET['UART'], align=('center', 'top'))
    text(d, (48.6, 9.2), 'TX→TX, RX→RX\n(per Waveshare wiki,\nnot crossed)', size=5.6,
         color=NET['UART'], align=('center', 'top'))

    wire('12V', (36, Y12), (57, Y12), ws['vin'], lw=LW_POWER)
    net_label(d, (37, Y12 + 0.2), '+12 V_SW  (switched, to servo driver)', '12V')
    y_wsg = 5.0
    wire('GND', star['ws'], (32, 24), (32, y_wsg), (52.5, y_wsg), ws['gnd'],
         lw=LW_POWER)
    net_label(d, (37, y_wsg + 0.15), 'Waveshare GND → star', 'GND')
    # bulk capacitor across VIN / GND at the driver
    xc = 49.0
    d.add(elm.Capacitor2(polar=True, lw=LW_POWER).at((xc, Y12)).to((xc, y_wsg))
          .color(NET['12V']))
    dot('12V', (xc, Y12))
    dot('GND', (xc, y_wsg))
    text(d, (49.7, 3.5), 'C1  1000 µF / 35 V\nlow-ESR', size=6.4,
         align=('left', 'center'))

    # bundled 3-wire servo bus (12 V · GND · DATA), daisy-chained
    sx = [63, 69, 75]
    prev = ws['bus']
    for i, x in enumerate(sx):
        s = block(d, x, 7.5, x + 4.2, 11.5, 'ST3215', f'servo J{i + 4} · ID {i + 4}',
                  title_xy=(x + 2.1, 9.6), fill=FILL['servo'], title_size=7.6,
                  pins=[('in', '', 'L', 9.5, 'SERVO'),
                        ('out', '', 'R', 9.5, 'SERVO')] if i < len(sx) - 1 else
                  [('in', '', 'L', 9.5, 'SERVO')])
        wire('SERVO', prev, s['in'], lw=3.2)
        prev = s.get('out')
    add_shape(d, [Segment([(60.6, 9.15), (61.0, 9.85)], color=NET['SERVO'], lw=1.4,
                          zorder=5)])
    text(d, (60.85, 10.0), '3', size=6.2, color=NET['SERVO'], align=('center', 'bottom'))
    text(d, (63, 6.9), 'half-duplex TTL bus: +12 V · GND · DATA  (daisy-chain)',
         size=6.6, color=NET['SERVO'], align=('left', 'top'))

    render_wires(d)

    # ============================ Title & legend ==========================
    text(d, (0, 45.2), '6-DOF HYBRID ROBOT ARM  —  ELECTRONICS ARCHITECTURE',
         size=15, align=('left', 'bottom'))
    text(d, (0, 44.3), 'Power distribution, safety chain, logic supply, '
         'CAN / UART / I²C buses and single-point (star) grounding',
         size=8.5, color=SUBTEXT, align=('left', 'top'))

    legend = [('L', 'AC line'), ('N', 'AC neutral'), ('PE', 'PE (earth)'),
              ('24V', '+24 V'), ('12V', '+12 V'), ('5V', '+5 V'),
              ('3V3', '+3.3 V'), ('GND', 'GND'), ('CAN', 'CAN'),
              ('UART', 'UART'), ('I2C', 'I²C'), ('SERVO', 'servo bus')]
    lx, ly = 0.0, -1.6
    for net, name in legend:
        if net == 'PE':
            add_shape(d, [Segment([(lx, ly), (lx + 1.2, ly)], color=NET['PE_G'],
                                  lw=LW_POWER),
                          Segment([(lx, ly), (lx + 1.2, ly)], color=NET['PE_Y'],
                                  lw=LW_POWER, ls=(0, (3, 3)), zorder=4)])
        else:
            add_shape(d, [Segment([(lx, ly), (lx + 1.2, ly)], color=NET[net],
                                  lw=LW_POWER)])
        text(d, (lx + 1.45, ly), name, size=7.2, align=('left', 'center'))
        lx += 4.6 if len(name) < 8 else 5.6
    text(d, (0, -2.7),
         'Ground symbols on logic modules = ESP32 GND reference (returns through the star point).   '
         'Wire hops are crossings, dots are junctions.   '
         'The Makerbase 24 V return lands on the second LRS-350 −V terminal; '
         'the 24 V COM to the star carries reference only.',
         size=6.6, color=SUBTEXT, align=('left', 'top'))
    return d


if __name__ == '__main__':
    from pathlib import Path
    out = Path(__file__).resolve().parent   # outputs live next to this script
    drawing = build()
    drawing.save(str(out / 'robot_schematic.svg'))
    drawing.save(str(out / 'robot_schematic.png'), dpi=200)
    print(f'wrote {out / "robot_schematic.svg"} and {out / "robot_schematic.png"}')
