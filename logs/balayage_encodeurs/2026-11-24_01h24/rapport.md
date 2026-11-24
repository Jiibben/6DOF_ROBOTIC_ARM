# Balayage des encodeurs du 2026-11-24 a 01:24

Moteur contre encodeur, aller et retour, un axe a la fois, les autres a zero. Ecart = angle de l'encodeur - angle que donnerait le moteur seul.

Reglages : pas 5 deg, 2 deg dans les 20 derniers degres, allure 1.5 a 5, retrait 10 deg.

Diagnostic des encodeurs au depart :

    DIAG;J1 encodeur;OK;articulation 0.00 deg, brut 3566, gain 6, ecart au repos 0 points
    DIAG;J2 encodeur;OK;articulation -0.18 deg, brut 3859, gain 8, ecart au repos 0 points
    DIAG;J3 encodeur;OK;articulation 0.09 deg, brut 1889, gain 2, ecart au repos 0 points

### J2 : de -84.5 a 84.6 deg

- Jeu (ecart entre les deux sens) : 2.30 deg en moyenne, de -0.33 a 9.24 selon l'angle.
- Justesse de l'encodeur, droite retiree : 2.55 deg au pire (vers 55 deg), 1.46 deg efficace.
- Ecart brut encodeur - moteur (moyenne des deux sens) : de 4.16 a 8.73 deg sur la course.
- Pente : l'encodeur avance de +1.09 % par rapport au moteur (reduction du firmware 88.33, reduction vue par l'encodeur 87.38).

| Angle | Ecart a l'aller (+) | Ecart au retour (-) | Jeu | Justesse |
|---:|---:|---:|---:|---:|
| -82.5 | 5.79 | 5.71 | -0.08 | 0.24 |
| -80.5 | 5.86 | 5.84 | -0.02 | 0.32 |
| -78.5 | 5.86 | 5.85 | -0.00 | 0.30 |
| -76.5 | 5.80 | 5.85 | 0.05 | 0.25 |
| -74.5 | 5.85 | 5.91 | 0.06 | 0.28 |
| -72.5 | 5.73 | 5.95 | 0.22 | 0.23 |
| -70.5 | 5.73 | 6.06 | 0.32 | 0.26 |
| -68.5 | 5.68 | 6.07 | 0.39 | 0.21 |
| -66.5 | 5.63 | 6.13 | 0.50 | 0.20 |
| -64.5 | 5.61 | 6.17 | 0.56 | 0.19 |
| -60.0 | 5.58 | 6.28 | 0.70 | 0.18 |
| -55.0 | 5.56 | 6.40 | 0.84 | 0.17 |
| -50.0 | 5.55 | 6.50 | 0.95 | 0.16 |
| -45.0 | 5.55 | 6.59 | 1.04 | 0.16 |
| -40.0 | 5.65 | 6.78 | 1.12 | 0.24 |
| -35.0 | 5.94 | 6.85 | 0.92 | 0.37 |
| -30.0 | 6.17 | 7.01 | 0.85 | 0.51 |
| -25.0 | 6.41 | 7.12 | 0.70 | 0.63 |
| -20.0 | 6.79 | 7.20 | 0.42 | 0.81 |
| -15.0 | 7.08 | 7.33 | 0.25 | 0.96 |
| -10.0 | 7.47 | 7.45 | -0.03 | 1.16 |
| -5.0 | 7.80 | 7.64 | -0.16 | 1.37 |
| 0.0 | 8.16 | 7.83 | -0.33 | 1.59 |
| 5.0 | 0.32 | 8.00 | 7.68 | -2.30 |
| 10.0 | 0.39 | 8.09 | 7.70 | -2.28 |
| 15.0 | 0.19 | 8.28 | 8.10 | -2.33 |
| 20.0 | 0.13 | 8.39 | 8.26 | -2.36 |
| 25.0 | 0.01 | 8.53 | 8.53 | -2.41 |
| 30.0 | -0.11 | 8.65 | 8.76 | -2.47 |
| 35.0 | -0.22 | 8.80 | 9.02 | -2.49 |
| 40.0 | -0.23 | 9.01 | 9.24 | -2.45 |
| 45.0 | -0.13 | 9.02 | 9.15 | -2.45 |
| 50.0 | -0.04 | 9.02 | 9.06 | -2.46 |
| 55.0 | -0.02 | 8.92 | 8.94 | -2.55 |
| 60.0 | 8.68 | 8.77 | 0.09 | 1.67 |
| 64.6 | 8.61 | 8.69 | 0.08 | 1.54 |
| 66.6 | 8.65 | 8.67 | 0.02 | 1.53 |
| 68.6 | 8.63 | 8.63 | 0.00 | 1.47 |
| 70.6 | 8.63 | 8.57 | -0.06 | 1.42 |
| 72.6 | 8.65 | 8.58 | -0.07 | 1.41 |
| 74.6 | 8.59 | 8.65 | 0.05 | 1.40 |
| 76.6 | 8.66 | 8.61 | -0.05 | 1.39 |
| 78.6 | 8.64 | 8.54 | -0.11 | 1.33 |
| 80.6 | 8.58 | 8.55 | -0.03 | 1.28 |
| 82.6 | 8.61 | 8.62 | 0.01 | 1.31 |
