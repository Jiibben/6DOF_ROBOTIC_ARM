# Balayage des encodeurs du 2026-12-13 a 02:12

Moteur contre encodeur, aller et retour, un axe a la fois, les autres a zero. Ecart = angle de l'encodeur - angle que donnerait le moteur seul.

Reglages : pas 5 deg, 2 deg dans les 20 derniers degres, allure 1.5 a 5, retrait 0.5 deg.

Diagnostic des encodeurs au depart :

    DIAG;J1 encodeur;OK;articulation 0.09 deg, brut 3045, gain 19, ecart au repos 0 points
    DIAG;J2 encodeur;OK;articulation 0.00 deg, brut 3722, gain 6, ecart au repos 0 points
    DIAG;J3 encodeur;OK;articulation 0.00 deg, brut 3734, gain 53, ecart au repos 0 points

**Balayage interrompu : mouvement arrete, axes tenus sur place.
  principal : ARRET pendant la correction : J2 : hors limites a -99.67 deg**

### J1 : de -97.0 a 105.6 deg

- Jeu (ecart entre les deux sens) : 0.93 deg en moyenne, de 0.45 a 1.28 selon l'angle.
- Justesse de l'encodeur, droite retiree : 1.38 deg au pire (vers -15 deg), 0.57 deg efficace.
- Ecart brut encodeur - moteur (moyenne des deux sens) : de -0.09 a 2.15 deg sur la course.
- Pente : l'encodeur avance de -0.27 % par rapport au moteur (reduction du firmware 36.25, reduction vue par l'encodeur 36.35).

| Angle | Ecart a l'aller (+) | Ecart au retour (-) | Jeu | Justesse |
|---:|---:|---:|---:|---:|
| -95.0 | 1.68 | 2.31 | 0.64 | 0.49 |
| -93.0 | 1.66 | 2.34 | 0.68 | 0.50 |
| -91.0 | 1.68 | 2.44 | 0.76 | 0.56 |
| -89.0 | 1.71 | 2.43 | 0.72 | 0.58 |
| -87.0 | 1.78 | 2.48 | 0.71 | 0.65 |
| -85.0 | 1.76 | 2.52 | 0.75 | 0.66 |
| -83.0 | 1.77 | 2.52 | 0.75 | 0.68 |
| -81.0 | 1.71 | 2.51 | 0.80 | 0.65 |
| -79.0 | 1.73 | 2.48 | 0.76 | 0.64 |
| -77.0 | 1.72 | 2.52 | 0.79 | 0.66 |
| -75.0 | 1.70 | 2.44 | 0.74 | 0.62 |
| -70.0 | 1.56 | 2.32 | 0.76 | 0.50 |
| -65.0 | 1.44 | 2.06 | 0.63 | 0.33 |
| -60.0 | 1.11 | 1.88 | 0.77 | 0.09 |
| -55.0 | 0.92 | 1.59 | 0.67 | -0.14 |
| -50.0 | 0.55 | 1.36 | 0.82 | -0.43 |
| -45.0 | 0.37 | 1.12 | 0.75 | -0.63 |
| -40.0 | 0.04 | 0.94 | 0.90 | -0.86 |
| -35.0 | -0.18 | 0.76 | 0.94 | -1.06 |
| -30.0 | -0.34 | 0.65 | 0.98 | -1.17 |
| -25.0 | -0.38 | 0.53 | 0.91 | -1.24 |
| -20.0 | -0.37 | 0.58 | 0.95 | -1.20 |
| -15.0 | -0.36 | 0.17 | 0.53 | -1.38 |
| -10.0 | -0.20 | 0.69 | 0.89 | -1.03 |
| -5.0 | -0.03 | 0.80 | 0.84 | -0.88 |
| 0.0 | 0.14 | 1.03 | 0.89 | -0.66 |
| 5.0 | 0.28 | 0.73 | 0.45 | -0.73 |
| 10.0 | 0.43 | 1.36 | 0.93 | -0.33 |
| 15.0 | 0.59 | 1.60 | 1.01 | -0.11 |
| 20.0 | 0.63 | 1.70 | 1.07 | -0.03 |
| 25.0 | 0.68 | 1.80 | 1.12 | 0.06 |
| 30.0 | 0.74 | 1.79 | 1.05 | 0.10 |
| 35.0 | 0.72 | 1.78 | 1.06 | 0.10 |
| 40.0 | 0.53 | 1.80 | 1.26 | 0.02 |
| 45.0 | 0.54 | 1.81 | 1.28 | 0.05 |
| 50.0 | 0.46 | 1.72 | 1.26 | -0.03 |
| 55.0 | 0.48 | 1.71 | 1.23 | -0.00 |
| 60.0 | 0.42 | 1.60 | 1.18 | -0.08 |
| 65.0 | 0.46 | 1.66 | 1.20 | -0.01 |
| 70.0 | 0.46 | 1.71 | 1.25 | 0.03 |
| 75.0 | 0.57 | 1.75 | 1.18 | 0.12 |
| 80.0 | 0.64 | 1.87 | 1.23 | 0.22 |
| 85.0 | 0.81 | 1.80 | 0.99 | 0.29 |
| 85.6 | 0.73 | 1.82 | 1.08 | 0.26 |
| 87.6 | 0.76 | 1.89 | 1.12 | 0.31 |
| 89.6 | 0.73 | 1.85 | 1.11 | 0.28 |
| 91.6 | 0.81 | 1.88 | 1.07 | 0.34 |
| 93.6 | 0.82 | 1.84 | 1.02 | 0.33 |
| 95.6 | 0.86 | 1.79 | 0.93 | 0.33 |
| 97.6 | 0.83 | 1.84 | 1.01 | 0.35 |
| 99.6 | 0.82 | 1.87 | 1.05 | 0.37 |
| 101.6 | 0.92 | 1.88 | 0.96 | 0.43 |
| 103.6 | 0.95 | 1.78 | 0.83 | 0.40 |
