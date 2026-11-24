"""Mesure de la cadence de la boucle du pilote (diagnostic des saccades).

Fonctions pures : elles ne touchent ni au materiel ni a la boucle, pour
pouvoir etre testees sans bras.
"""


def centiles(valeurs, quantiles=(0.5, 0.99, 0.999)):
    """Quantiles par interpolation lineaire sur une liste triee."""
    if not valeurs:
        return {q: None for q in quantiles}
    s = sorted(valeurs)
    n = len(s)
    sortie = {}
    for q in quantiles:
        x = q * (n - 1)
        bas = int(x)
        haut = min(bas + 1, n - 1)
        sortie[q] = s[bas] + (s[haut] - s[bas]) * (x - bas)
    return sortie


def resumer(dts_ms):
    """Resume une liste de periodes de cycle (ms) : nombre, quantiles, max, et
    combien depassent 30 ms et 100 ms."""
    q = centiles(dts_ms)
    return {
        "n": len(dts_ms),
        "p50": q[0.5],
        "p99": q[0.99],
        "p999": q[0.999],
        "max": max(dts_ms) if dts_ms else None,
        "au_dessus_30": sum(1 for d in dts_ms if d > 30),
        "au_dessus_100": sum(1 for d in dts_ms if d > 100),
    }


def quantiles_ms(dts_ms):
    """Texte court : nombre, mediane, p99 et max, sans seuils (pour les lignes T;)."""
    if not dts_ms:
        return ""
    q = centiles(dts_ms)
    return (f"{len(dts_ms)} intervalles, p50 {q[0.5]:.1f} ms, p99 {q[0.99]:.1f} ms, "
            f"max {max(dts_ms):.1f} ms")


def formater(nom, r):
    """Une ligne lisible pour le journal, a partir de resumer()."""
    if not r["n"]:
        return f"cadence {nom} : aucun cycle"

    def f(x):
        return "-" if x is None else f"{x:.1f}"

    return (f"cadence {nom} : {r['n']} cycles, p50 {f(r['p50'])} ms, p99 {f(r['p99'])} ms, "
            f"p99.9 {f(r['p999'])} ms, max {f(r['max'])} ms, >30 ms : {r['au_dessus_30']}, "
            f">100 ms : {r['au_dessus_100']}")
