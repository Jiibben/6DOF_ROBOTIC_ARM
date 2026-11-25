#!/usr/bin/env python3
"""Metriques d'hesitation d'un essai, a partir de logs/telemetrie_AAAA-MM-JJ.csv (lecture seule).
Usage : python3 metriques.py <telemetrie.csv> <HH:MM:SS debut> <HH:MM:SS fin> [retard_ms=100]
Par axe, pendant que la consigne depasse un seuil de vitesse :
  ondul  = ecart-type de (mesure - consigne), tendance lente retiree (moyenne glissante 0,36 s) ; plancher
           de quantification de l'encodeur = 0,025 a 0,030 deg
  zero%  = part des echantillons (40 ms) ou la mesure n'a pas change
  saut   = mediane des sauts (LSB de 0,088 deg) entre deux echantillons immobiles
  pic    = frequence dominante de l'ondulation et sa part de puissance
"""
import sys, numpy as np
LSB = 360 / 4096
SEUIL = (2.5, 1.5, 2.5, 2.5, 2.5, 2.5)   # deg/s

def charger(chemin, debut, fin):
    h, v = [], []
    with open(chemin) as f:
        next(f)
        for l in f:
            if not (debut <= l[:8] <= fin): continue
            p = l.rstrip("\n").split(";")
            if len(p) != 21: continue
            try: v.append([float(x) for x in p[3:]]); h.append(p[0])
            except ValueError: pass
    v = np.array(v)
    return h, v[:, 0:6], v[:, 6:12], v[:, 12:18]

def main():
    chemin, debut, fin = sys.argv[1:4]
    retard = int(sys.argv[4]) if len(sys.argv) > 4 else 100
    h, ref, mes, ec = charger(chemin, debut, fin)
    print(f"{len(h)} cycles de {h[0]} a {h[-1]}")
    lag = round(retard / 20)
    for ax in range(6):
        b = ax // 3
        frais = np.r_[True, (np.abs(np.diff(mes[:, 3*b:3*b+3], axis=0)).sum(1) +
                             np.abs(np.diff(ec[:, 3*b:3*b+3], axis=0)).sum(1)) > 0]
        rows = np.where(frais)[0]
        vref = np.gradient(ref[:, ax]) / 0.02
        vd = np.r_[np.zeros(lag), vref[:-lag]][rows]
        e = -ec[rows, ax]
        st = np.round(mes[rows, ax] / LSB).astype(int)
        ok = (np.diff(rows) == 2) & (np.abs(vd[1:]) > SEUIL[ax]) & (np.abs(vd[:-1]) > SEUIL[ax])
        if ok.sum() < 50:
            print(f"J{ax+1} : moins de 2 s au-dessus de {SEUIL[ax]} deg/s"); continue
        hp = e - np.convolve(e, np.ones(9) / 9, "same")
        m = np.r_[False, ok]
        d = np.abs(np.diff(st))[ok]
        sauts, cur = [], 0
        for q in d:
            if q == 0:
                if cur: sauts.append(cur)
                cur = 0
            else: cur += q
        # spectre : fenetres de 48 echantillons contigus
        P, n, k, W = 0, 0, 0, 48
        idx = np.where(m)[0]
        while k + W <= len(idx):
            if idx[k + W - 1] - idx[k] == W - 1:
                x = e[idx[k]:idx[k] + W]; t = np.arange(W)
                x = x - np.polyval(np.polyfit(t, x, 2), t)
                P = P + np.abs(np.fft.rfft(x * np.hanning(W))) ** 2; n += 1; k += W
            else: k += 1
        pic = ""
        if n:
            f = np.fft.rfftfreq(W, 0.04); j = np.argmax(P[2:]) + 2
            pic = f"pic {f[j]:.1f} Hz ({100 * P[j-1:j+2].sum() / P[1:].sum():.0f} %, {n} fenetres)"
        print(f"J{ax+1} : {ok.sum()*0.04:5.1f} s > {SEUIL[ax]} deg/s | ondul {hp[m].std():.3f} deg | zero {100*(d==0).mean():2.0f} % | "
              f"saut median {np.median(sauts) if sauts else 0:.0f} LSB | pas moyen {d.mean():.2f} LSB/40 ms | {pic}")

if __name__ == "__main__":
    main()
