"""Controle independant de la carte : recalcule les liaisons depuis la
geometrie du cuivre (pastilles, pistes, vias, plans de masse) sans utiliser
les noms de reseaux de KiCad, puis compare a la liste attendue (WIRING.md)."""
import math, sys, itertools
import pcbnew

carte = pcbnew.LoadBoard(sys.argv[1])
MM = pcbnew.ToMM

ESP_G = ["EN","VP","VN","D34","D35","D32","D33","D25","D26","D27","D14","D12","D13","GND","VIN"]
ESP_D = ["D23","D22","TX0","RX0","D21","D19","D18","D5","TX2","RX2","D4","D2","D15","GND","3V3"]
TCA_1 = ["VIN","GND","SDA","SCL","RST","A0","A1","A2","SD0","SC0","SD1","SC1"]
TCA_2 = ["SC7","SD7","SC6","SD6","SC5","SD5","SC4","SD4","SC3","SD3","SC2","SD2"]
def numero(ref, nom):
    """Numeros de pastille portant ce nom (GND existe deux fois sur l'ESP32)."""
    if ref == "U1":
        l = ESP_G + ESP_D
    elif ref == "U2":
        l = TCA_1 + TCA_2
    else:
        return [nom]
    return [str(i + 1) for i, n in enumerate(l) if n == nom]

# Liste attendue, ecrite a la main d'apres WIRING.md 2.4 a 2.8.
ATTENDU = {
    "3V3": [("U1","3V3"),("U2","VIN"),("X2","1"),("X4","1"),("X5","1"),("X6","1")]
           + [(f"R{i}","1") for i in range(1,10)],
    "GND": [("U1","GND"),("U2","GND"),("U2","A0"),("U2","A1"),("U2","A2"),("X1","1"),
            ("X2","2"),("X3","3"),("X4","2"),("X5","2"),("X6","2")],
    "5V_BUCK": [("X1","2"),("D1","2")],
    "5V": [("D1","1"),("U1","VIN")],
    "I2C_SDA": [("U1","D21"),("U2","SDA"),("R1","2")],
    "I2C_SCL": [("U1","D22"),("U2","SCL"),("R2","2")],
    "ENC_J1_SDA": [("U2","SD5"),("X4","3"),("R3","2")],
    "ENC_J1_SCL": [("U2","SC5"),("X4","4"),("R4","2")],
    "ENC_J2_SDA": [("U2","SD6"),("X5","3"),("R5","2")],
    "ENC_J2_SCL": [("U2","SC6"),("X5","4"),("R6","2")],
    "ENC_J3_SDA": [("U2","SD7"),("X6","3"),("R7","2")],
    "ENC_J3_SCL": [("U2","SC7"),("X6","4"),("R8","2")],
    "CAN_TX": [("U1","D4"),("X2","3"),("R9","2")],
    "CAN_RX": [("U1","D5"),("X2","4")],
    "SERVO_TX": [("U1","TX2"),("X3","1")],
    "SERVO_RX": [("U1","RX2"),("X3","2")],
}
attendu = {}
for nom, broches in ATTENDU.items():
    attendu[nom] = frozenset((r, n) for r, b in broches for n in numero(r, b))

# ---- objets de cuivre -----------------------------------------------------
objets = []   # dict(type, couches, forme, etiquette)
def d_point_segment(p, a, b):
    ax, ay, bx, by = *a, *b
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return math.hypot(p[0] - ax, p[1] - ay)
    t = max(0, min(1, ((p[0] - ax) * dx + (p[1] - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)
def d_segments(a1, a2, b1, b2):
    def croise(p, q, r, s):
        o = lambda u, v, w: (v[0]-u[0])*(w[1]-u[1]) - (v[1]-u[1])*(w[0]-u[0])
        return o(p,q,r)*o(p,q,s) < 0 and o(r,s,p)*o(r,s,q) < 0
    if croise(a1, a2, b1, b2):
        return 0.0
    return min(d_point_segment(a1, b1, b2), d_point_segment(a2, b1, b2),
               d_point_segment(b1, a1, a2), d_point_segment(b2, a1, a2))
def ecart(o1, o2):
    """Distance cuivre a cuivre (negative = recouvrement)."""
    return d_segments(o1["a"], o1["b"], o2["a"], o2["b"]) - o1["r"] - o2["r"]

HAUT, BAS = pcbnew.F_Cu, pcbnew.B_Cu
pastilles = {}
for fp in carte.GetFootprints():
    for p in fp.Pads():
        if not p.GetNumber():
            continue
        c = (MM(p.GetPosition().x), MM(p.GetPosition().y))
        o = dict(type="pastille", couches={HAUT, BAS}, a=c, b=c, r=MM(p.GetSize().x) / 2,
                 nom=(fp.GetReference(), p.GetNumber()), percage=MM(p.GetDrillSize().x),
                 reseau=p.GetNetname())
        objets.append(o)
for t in carte.GetTracks():
    if t.GetClass() == "PCB_VIA":
        c = (MM(t.GetPosition().x), MM(t.GetPosition().y))
        objets.append(dict(type="via", couches={HAUT, BAS}, a=c, b=c, r=MM(t.GetWidth(HAUT)) / 2,
                           nom=None, reseau=t.GetNetname(), percage=MM(t.GetDrillValue())))
    else:
        objets.append(dict(type="piste", couches={t.GetLayer()},
                           a=(MM(t.GetStart().x), MM(t.GetStart().y)),
                           b=(MM(t.GetEnd().x), MM(t.GetEnd().y)), r=MM(t.GetWidth()) / 2,
                           nom=None, reseau=t.GetNetname()))

parent = list(range(len(objets)))
def racine(i):
    while parent[i] != i:
        parent[i] = parent[parent[i]]
        i = parent[i]
    return i
def unir(i, j):
    parent[racine(i)] = racine(j)

plus_petit = (9e9, None, None)
for i, j in itertools.combinations(range(len(objets)), 2):
    o1, o2 = objets[i], objets[j]
    if not (o1["couches"] & o2["couches"]):
        continue
    e = ecart(o1, o2)
    if e < -1e-6:
        unir(i, j)

# ---- plans de masse : ilots de cuivre remplis ------------------------------
ilots = {}
nb_ilots = 0
for z in carte.Zones():
    if z.GetIsRuleArea():
        continue
    couche = z.GetLayer()
    poly = z.GetFilledPolysList(couche)
    for k in range(poly.OutlineCount()):
        nb_ilots += 1
        objets.append(dict(type="plan", couches={couche}, nom=None, reseau=z.GetNetname()))
        parent.append(len(objets) - 1)
        idx = len(objets) - 1
        for i, o in enumerate(objets[:-1]):
            if o["type"] == "plan" or couche not in o["couches"]:
                continue
            # echantillonne le pourtour du cuivre de l'objet, 0,05 mm a l'interieur
            pts = []
            n = 1 if o["a"] == o["b"] else max(2, int(math.hypot(o["b"][0]-o["a"][0], o["b"][1]-o["a"][1]) / 0.2))
            for s in range(n):
                t = s / max(1, n - 1)
                cx = o["a"][0] + t * (o["b"][0] - o["a"][0])
                cy = o["a"][1] + t * (o["b"][1] - o["a"][1])
                rr = max(0.0, o["r"] - 0.05)
                for ang in range(0, 360, 10):
                    pts.append((cx + rr * math.cos(math.radians(ang)), cy + rr * math.sin(math.radians(ang))))
            touche = any(poly.Contains(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)), k)
                         for x, y in pts)
            if touche:
                unir(i, idx)
                o.setdefault("plans", set()).add(z.GetNetname())

# ---- comparaison ----------------------------------------------------------
groupes = {}
for i, o in enumerate(objets):
    if o["type"] == "pastille":
        groupes.setdefault(racine(i), set()).add(o["nom"])
trouve = {frozenset(g) for g in groupes.values()}
ok = True
for nom, broches in attendu.items():
    if broches in trouve:
        print(f"  bon   {nom:11s} {len(broches):2d} pastilles reliees entre elles et a rien d'autre")
    else:
        ok = False
        g = [t for t in trouve if t & broches]
        print(f"  FAUX  {nom} : attendu {sorted(broches)}")
        for t in g:
            print("        trouve :", sorted(t))
reste = [t for t in trouve if t not in attendu.values()]
mauvais = [t for t in reste if len({(r, n) for r, n in t}) > 1]
print(f"  {len(reste)} autres groupes : pastilles libres (broches non utilisees, borne NC)")
if mauvais:
    ok = False
    for t in mauvais:
        print("  FAUX  liaison non prevue :", sorted(t))
libres = sorted(n for t in reste for n in t)
print("  bornes libres hors modules :", [n for n in libres if n[0] not in ("U1", "U2")])

# ---- isolements ------------------------------------------------------------
mini = (9e9, None, None)
for i, j in itertools.combinations(range(len(objets)), 2):
    o1, o2 = objets[i], objets[j]
    if "plan" in (o1["type"], o2["type"]) or not (o1["couches"] & o2["couches"]):
        continue
    if racine(i) == racine(j):
        continue
    e = ecart(o1, o2)
    if e < mini[0]:
        mini = (e, o1, o2)
d = lambda o: f"{o['type']} {o['nom'] or ''} {o['reseau']}"
print(f"\nplus petit isolement entre deux reseaux (pistes, pastilles, vias) : {mini[0]:.3f} mm"
      f"  [{d(mini[1])}  /  {d(mini[2])}]")
# objets d'un autre reseau touchant un plan de masse
fautes = [o for o in objets if o["type"] != "plan" and o.get("plans") and o["reseau"] not in o["plans"]]
print("objets touchant un plan de masse sans etre a la masse :", len(fautes))
ok = ok and not fautes and mini[0] >= 0.2

# ---- largeurs, percages, bords ---------------------------------------------
larg = {}
for o in objets:
    if o["type"] == "piste":
        larg.setdefault(o["reseau"], set()).add(round(2 * o["r"], 2))
print("\nlargeur des pistes par reseau :")
for nom in sorted(larg):
    print(f"   {nom:16s} {sorted(larg[nom])} mm")
perc = {}
for fp in carte.GetFootprints():
    for p in fp.Pads():
        cle = (fp.GetFPID().GetUniStringLibItemName(), round(MM(p.GetDrillSize().x), 2), round(MM(p.GetSize().x), 2))
        perc[cle] = perc.get(cle, 0) + 1
print("percages (empreinte, trou, pastille, nombre) :")
for (e, t, s), nb in sorted(perc.items()):
    print(f"   {e[:52]:52s} trou {t} pastille {s} x{nb}")
print("vias :", sum(o["type"] == "via" for o in objets), "| segments de piste :",
      sum(o["type"] == "piste" for o in objets), "| ilots de plan de masse :", nb_ilots)
bb = carte.GetBoardEdgesBoundingBox()
x0, y0, x1, y1 = MM(bb.GetLeft()), MM(bb.GetTop()), MM(bb.GetRight()), MM(bb.GetBottom())
bord = min(min(o["a"][0], o["b"][0]) - o["r"] - x0 for o in objets if o["type"] != "plan")
bord = min(bord, min(x1 - max(o["a"][0], o["b"][0]) - o["r"] for o in objets if o["type"] != "plan"))
bord = min(bord, min(min(o["a"][1], o["b"][1]) - o["r"] - y0 for o in objets if o["type"] != "plan"))
bord = min(bord, min(y1 - max(o["a"][1], o["b"][1]) - o["r"] for o in objets if o["type"] != "plan"))
print(f"carte {x1 - x0:.2f} x {y1 - y0:.2f} mm ; cuivre des pistes et pastilles le plus pres du bord : {bord:.2f} mm")

# ---- pastilles dessinees plusieurs fois (rangees doublees ou triplees) ------
copies = {}
for i, o in enumerate(objets):
    if o["type"] == "pastille":
        copies.setdefault(o["nom"], set()).add(racine(i))
nb_copies = {}
for i, o in enumerate(objets):
    if o["type"] == "pastille":
        nb_copies[o["nom"]] = nb_copies.get(o["nom"], 0) + 1
multiples = {n: c for n, c in nb_copies.items() if c > 1}
separees = [n for n in multiples if len(copies[n]) > 1]
print(f"\npastilles dessinees plusieurs fois : {len(multiples)} noms "
      f"({sum(c == 3 for c in multiples.values())} en 3 exemplaires, "
      f"{sum(c == 2 for c in multiples.values())} en 2) ; copies non reliees entre elles : {len(separees)}")
ok = ok and not separees

# ---- zones sans cuivre -----------------------------------------------------
for z in carte.Zones():
    if not z.GetIsRuleArea():
        continue
    b = z.GetBoundingBox()
    zx0, zy0, zx1, zy1 = MM(b.GetLeft()), MM(b.GetTop()), MM(b.GetRight()), MM(b.GetBottom())
    dedans = [o for o in objets if o["type"] in ("piste", "via")
              and min(o["a"][0], o["b"][0]) - o["r"] < zx1 and max(o["a"][0], o["b"][0]) + o["r"] > zx0
              and min(o["a"][1], o["b"][1]) - o["r"] < zy1 and max(o["a"][1], o["b"][1]) + o["r"] > zy0]
    if z.GetZoneName() != "antenne":      # disque : affiner par la distance au centre
        cx, cy, ray = (zx0 + zx1) / 2, (zy0 + zy1) / 2, (zx1 - zx0) / 2
        dedans = [o for o in dedans if d_point_segment((cx, cy), o["a"], o["b"]) - o["r"] < ray]
    plein = 0
    for zz in carte.Zones():
        if zz.GetIsRuleArea():
            continue
        poly = zz.GetFilledPolysList(zz.GetLayer())
        for ix in range(1, 20):
            for iy in range(1, 20):
                x, y = zx0 + (zx1 - zx0) * ix / 20, zy0 + (zy1 - zy0) * iy / 20
                if z.GetZoneName() != "antenne" and math.hypot(x - cx, y - cy) > ray - 0.1:
                    continue
                plein += poly.Contains(pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y)))
    print(f"zone sans cuivre '{z.GetZoneName()}' : {len(dedans)} piste ou via, {plein} point de plan de masse dedans")
    ok = ok and not dedans and not plein

print("\nRESULTAT :", "tout est conforme" if ok else "DEFAUT")
