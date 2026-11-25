"""J1 : ondulation cote moteur et cote encodeur, a 50 Hz, par balayage (journal diag_principal).
Ondulation = signal moins sa moyenne glissante sur 0,5 s (garde ce qui est au-dessus de 2 Hz environ)."""
import csv, math, cmath, sys
D = "/home/jibben/bras6dof_journaux/diag_principal_2026-11-25.csv"
K1 = 36.25 * 16384.0 / 360.0          # points moteur par degre d'articulation (J1)
rows = list(csv.DictReader(open(D), delimiter=';'))
def passe_haut(x, w=12):
    out = []
    for i in range(len(x)):
        a, b = max(0, i-w), min(len(x), i+w+1)
        out.append(x[i] - sum(x[a:b])/(b-a))
    return out[w:-w]
def raie(x):
    n = len(x); t = [i*0.02 for i in range(n)]; best = (0, 0); amps = []
    for k in range(20, 245):
        f = k*0.1
        a = abs(sum(x[i]*cmath.exp(-2j*math.pi*f*t[i]) for i in range(n)))/n*2
        amps.append(a)
        if a > best[0]: best = (a, f)
    return best[1], best[0]/max(sorted(amps)[len(amps)//2], 1e-9)
rms = lambda x: math.sqrt(sum(e*e for e in x)/len(x))
print(f"{'balayage':34s} vitesse  duree | MOTEUR ondul.  raie        | ENCODEUR ondul. raie        | vitesse envoyee")
for l in open(sys.argv[1]):
    _, nom, a, b = l.strip().split(";")
    if "J1" not in nom: continue
    R = [r for r in rows if a <= r['heure'][:8] <= b and r['mouvement'] == 'trajectoire']
    if len(R) < 150: print(f"{nom}: trop court ({len(R)})"); continue
    vit = [int(r['vit1']) for r in R]; vmax = max(vit)
    idx = [i for i, v in enumerate(vit) if v >= 0.9*vmax]
    R = R[idx[0]:idx[-1]+1]
    if len(R) < 100: print(f"{nom}: palier trop court ({len(R)})"); continue
    mot = [int(r['mot1'])/K1 for r in R]; enc = [int(r['enc1'])/100 for r in R]
    v = abs(mot[-1]-mot[0])/(len(R)*0.02)
    m = passe_haut(mot); e = passe_haut(enc)
    fm, rm = raie(m); fe, re_ = raie(e)
    vv = [int(r['vit1']) for r in R]
    print(f"{nom:34s} {v:4.1f} d/s {len(R)*0.02:4.1f} s | {rms(m):.4f} deg  {fm:4.1f} Hz ({rm:3.0f}x) | {rms(e):.4f} deg  {fe:4.1f} Hz ({re_:3.0f}x) | {min(vv)}-{max(vv)} tr/min")
