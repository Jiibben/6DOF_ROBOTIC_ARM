"""Mesures du poignet (J5, J6) et de J1 sur un passage de demo_lignes.
usage : analyse_demo.py HH:MM   (heure de debut du passage, la derniere occurrence dans le fichier)"""
import csv, glob, math, sys
LOGS = "/home/jibben/Drive/epfl/ba5/6DOF_ROBOTIC_ARM/logs/"
rows = []
for f in sorted(glob.glob(LOGS + "telemetrie_2026-11-2[45].csv")):
    rows += list(csv.DictReader(open(f), delimiter=';'))
blocs = []; cur = []
for r in rows:
    if r['mouvement'] == 'trajectoire': cur.append(r)
    elif cur: blocs.append(cur); cur = []
if cur: blocs.append(cur)
cand = [b for b in blocs if len(b) > 4000 and b[0]['heure'].startswith(sys.argv[1])]
if not cand: sys.exit("aucun passage long commencant a " + sys.argv[1])
b = cand[-1]
print(f"passage {b[0]['heure'][:8]} -> {b[-1]['heure'][:8]} ({len(b)*0.02:.0f} s)")
for j in (1, 5, 6):
    ref = [float(r[f'ref{j}']) for r in b]; mes = [float(r[f'mes{j}']) for r in b]
    n = len(b)
    best = None
    for lag in range(0, 16):
        m = sum((mes[i]-ref[i-lag])**2 for i in range(lag, n))/(n-lag)
        if best is None or m < best[1]: best = (lag, m)
    lag = best[0]
    err = [mes[i]-ref[i-lag] for i in range(lag, n)]
    v = [abs(ref[i-lag]-ref[i-lag-1])/0.02 if i-lag-1 >= 0 else 0 for i in range(lag, n)]
    # partie rapide de l'erreur : erreur moins sa moyenne glissante sur 1 s
    w = 25; rapide = []
    for i in range(len(err)):
        a, c = max(0, i-w), min(len(err), i+w+1)
        rapide.append(err[i]-sum(err[a:c])/(c-a))
    sel = [rapide[i] for i in range(len(err)) if v[i] > 2.5]
    ondul = math.sqrt(sum(e*e for e in sel)/max(1, len(sel)))
    arrets = 0; run = 0; plus_long = 0
    for i in range(1, n):
        if abs(ref[i]-ref[i-1])/0.02 > 3.0:
            if abs(mes[i]-mes[i-1]) < 1e-9:
                run += 1; plus_long = max(plus_long, run)
                if run == 4: arrets += 1
            else: run = 0
        else: run = 0
    # sauts : avance (en pas de 0,088 deg) de la mesure a 25 Hz qui suit une mesure figee, au-dessus de 2,5 deg/s
    m25 = mes[::2]; r25 = ref[::2]; sauts = []; figees = 0; tot = 0
    for k in range(2, len(m25)):
        if abs(r25[k]-r25[k-1])/0.04 > 2.5:
            tot += 1
            d0 = abs(m25[k-1]-m25[k-2]); d1 = abs(m25[k]-m25[k-1])
            if d1 < 1e-9: figees += 1
            if d0 < 1e-9 and d1 > 1e-9: sauts.append(round(d1/0.0879))
    sauts.sort(); med = sauts[len(sauts)//2] if sauts else 0
    print(f"J{j}: ondulation rapide {ondul:.3f} deg | arrets >= 80 ms : {arrets} (max {plus_long*0.02:.2f} s) | mesures figees {100*figees/max(1,tot):.0f} % | saut median apres arret {med} pas | retard {lag*20} ms")
