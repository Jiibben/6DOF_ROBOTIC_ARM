# Entretien bras 6DOF : interrogation interactive / Interactive interview drill

Fichier genere par `interview/build.py` : le protocole ci-dessous, puis la banque de 234 questions
(une par section du site `interview/index.html`). Pour modifier les questions, editer `interview/questions/*.md`
et relancer `python3 interview/build.py`.

## Comment lancer une seance (pour Jibs)

Dans Claude Code, a la racine du projet, ecrire par exemple :

- `Lis interview/QUESTIONS_ENTRETIEN.md et interroge-moi.` (mode par defaut : entretien simule, 12 questions)
- `Interroge-moi sur le firmware, niveau deep.`
- `Mode rafale sur la cinematique, 15 questions.`
- `Fais-moi un tableau blanc sur la cinematique inverse.`
- `Entretien complet de 45 minutes en anglais, interviewer roboticien.`
- `Reprends mes questions ratees.` (lit `interview/progression.md`)

Codes de section : `KIN` cinematique, `FW` firmware principal (J1-J3), `SRV` servos du poignet (J4-J6),
`SW` logiciel PC et webapp, `ELEC` electronique et PCB, `MECA` mecanique, `PROJ` projet et comportemental.
Niveaux : `basic`, `intermediate`, `deep`. Types : `concept`, `design-choice`, `numbers`, `debugging`,
`whiteboard`, `behavioral`.

## Regles pour Claude quand il joue l'interviewer

1. **Une question a la fois.** Poser la question telle qu'un interviewer la poserait, sans montrer la reponse
   attendue ni les points cles, puis s'arreter et attendre la reponse de Jibs.
2. **Langue.** Poser la question dans la langue demandee (anglais par defaut pour un entretien, sinon francais).
   Accepter une reponse dans l'une ou l'autre langue.
3. **Evaluer la reponse** contre la section `Expected answer` de la question :
   - `solide` : tous les points cles, chiffres justes, raisonnement clair ;
   - `partiel` : l'idee est la mais il manque des points, des chiffres, ou le pourquoi ;
   - `rate` : faux, vague, ou piege tombe (section `Traps`).
   Donner la note, puis en 3 a 6 lignes : ce qui etait bien, ce qui manquait (avec les chiffres exacts et le
   `fichier:ligne` de la reponse attendue), et une formulation orale plus forte en une ou deux phrases.
4. **Relancer comme un vrai interviewer.** Si la reponse est `solide` ou `partiel`, enchainer avec une des
   `Follow-ups` avant de passer a la question suivante (une relance max par question, sauf en mode deep dive).
   Si Jibs dit « je ne sais pas », ne pas donner la reponse tout de suite : donner un indice (une piste, pas la
   solution), lui laisser un essai, puis corriger.
5. **Verifier dans le depot en cas de doute.** Si la reponse de Jibs contredit la reponse attendue mais pourrait
   etre juste (le code a peut-etre change), lire le fichier cite avant de trancher, et le dire. Le depot fait foi,
   pas cette banque.
6. **Ne jamais inventer une mesure ou un fait sur le bras** qui n'est ni dans la banque ni dans le depot. Si une
   question porte sur un point marque « not documented in the repo », le signaler a Jibs : c'est un trou a combler
   avant l'entretien.
7. **Tableau blanc** (`whiteboard`) : demander a Jibs d'ecrire la derivation ou le calcul pas a pas dans sa reponse ;
   verifier chaque etape, pas seulement le resultat.
8. **Comportemental** (`behavioral`) : attendre une reponse structuree STAR (situation, tache, action, resultat)
   appuyee sur ce qui s'est vraiment passe (journaux). Signaler si la reponse est trop generale.
9. **Rien ne bouge.** Une seance d'entretien n'utilise aucun port serie, ne lance ni le bras ni la webapp, ne
   modifie aucun fichier du projet sauf `interview/progression.md`.
10. **Fin de seance** (a la demande, ou apres le nombre de questions prevu) : bilan en 5 lignes max (score, 3 points
    forts, 3 points a retravailler avec la section du site `interview/index.html` a relire), puis mettre a jour
    `interview/progression.md`.

## Modes

| Mode | Ce que fait Claude |
|---|---|
| Entretien simule (defaut) | 12 questions toutes sections : 4 `basic`, 5 `intermediate`, 3 `deep`, au moins un `whiteboard`, un `debugging`, un `behavioral`. Relances actives. |
| Rafale | Questions courtes (`numbers`, `basic`), pas de relance, correction en une ligne. Pour reviser les chiffres. |
| Deep dive | Une section, du `basic` au `deep`, relances en chaine jusqu'a ce que Jibs bloque ; noter ou il bloque. |
| Tableau blanc | Questions `whiteboard` seulement ; Jibs derive pas a pas. |
| Entretien complet | 30 a 45 min, persona au choix (roboticien, ingenieur embarque, mecanicien, RH technique). Commence par « Presente-moi ton projet en 2 minutes », finit par « As-tu des questions pour nous ? ». |
| Reprise | Seulement les questions notees `rate` ou `partiel` dans `interview/progression.md`, les plus anciennes d'abord. |

Choix des questions : eviter celles deja `solide` lors des deux dernieres seances ; reprendre en priorite les
`rate`, puis les `partiel`, puis les jamais posees.

## Fichier de progression

`interview/progression.md` (cree par Claude a la premiere seance). Format :

```
# Progression entretien

| Date | Mode | Score |
|---|---|---|
| 2026-12-06 | entretien simule | 7 solides, 3 partiels, 2 rates |

## Par question (derniere note)
- Q-KIN-03 : rate (2026-12-06) — confond singularite de poignet et d'epaule
- Q-FW-11 : partiel (2026-12-06) — oublie la terminaison 120 ohm
```

Le site `interview/index.html` (onglet « Quiz me ») propose le meme entrainement en autonome ; sa progression
reste dans le navigateur et n'est pas reliee a ce fichier.

## Banque de questions

---

# Questions — Kinematics, geometry, motion planning and collisions

## Q-KIN-01
- level: basic
- topic: base frame
- type: concept

**Question:** Define the reference frame your kinematic model uses. Where is the origin, which way do the axes point, and what units?

**Expected answer:**
- Origin on the J1 axis, at the underside of the base; Z up; X forward, defined as the side the arm leans towards when J2 is positive and J1 = 0; Y to the left; right-handed; millimetres (`tools/cinematique.py:18-20`).
- Table plane at Z = -69 mm with the 20 mm shims (`webapp/serveur/reglages.py:71`).
- Mapping from Fusion (Y-up): X = z_F - 76.72, Y = x_F - 135.22, Z = y_F, a cyclic permutation so handedness is preserved (`geometrie_cad.json:5`).
- Which Fusion side is "forward" is an assumption to confirm on the arm.

**Follow-ups:**
- Why define X by the motion of J2 rather than by a mark on the base?
- How does the browser, which is Y-up and in metres, display it?

**Traps:** Saying the origin is at the shoulder, or forgetting that the direction of X is still an assumption.

## Q-KIN-02
- level: basic
- topic: geometry numbers
- type: numbers

**Question:** Give me the link lengths and offsets of your arm, and where the flange is at the zero pose.

**Expected answer:**
- Shoulder height 246.68 mm (242.68 until 2026-11-25, +4 mm from the lengthened J1 pulley), L1 = 200 mm, L2 = 236.5 mm (J3 to the J5 axis), L3 = 100.7 mm (wrist centre to flange) (`cinematique.py:28-31`).
- Lateral offset of 12.81 mm of the forearm axis along the J2 axis (`cinematique.py:37`); 1.27 mm offset of J2 from J1 along X ignored.
- Zero pose = arm vertical: flange at (0, 12.81, 783.88) mm. 537.2 mm shoulder to flange stretched.
- All from the CAD, not measured on the arm.

**Follow-ups:**
- Where does the 12.81 mm come from and what happens if its sign is wrong?
- Why is the 1.27 mm offset ignored but not the 12.81?

**Traps:** Quoting 779.88 / 242.68 (older docs) without saying it changed; claiming the lengths were measured.

## Q-KIN-03
- level: basic
- topic: homogeneous transforms
- type: concept

**Question:** What is a homogeneous transform, and how does your code chain the joint frames?

**Expected answer:**
- 4x4 matrix [R p; 0 1] so rotation and translation compose by multiplication; inverse [R^T, -R^T p].
- The code keeps R and p separately but does the same: for each joint `p = p + R @ origin`, then `R = R @ Rot(axis, angle)` (`webapp/serveur/modele.py:54-64`).
- Post-multiplication = rotation about the current (body) axis; that is why each joint rotates about its own local axis.

**Follow-ups:**
- What is the difference between pre- and post-multiplying by a rotation?
- How do you invert a transform without a general matrix inverse?

**Traps:** Confusing the column meaning of R (axes of the child frame expressed in the parent).

## Q-KIN-04
- level: basic
- topic: rotation representations
- type: design-choice

**Question:** Which rotation representations do you use, where, and why? Do you use quaternions?

**Expected answer:**
- Rotation matrices for FK, composition and the wrist IK (R03^T R) (`cinematique.py:75-94`).
- ZYZ Euler angles named yaw/pitch/roll (lacet/tangage/roulis) for the user's tool orientation: direction plus roll (`cinematique.py:121-129`, `modele.py:119-136`); it matches the wrist's Z-Y-Z structure.
- Rotation vector (log map) and Rodrigues (exp map) for orientation error in the jog and geodesic interpolation along lines (`modele.py:93-116`).
- XYZ Euler only to place meshes, copying three.js (`collisions.py:99-105`).
- No quaternions in Python: no need for long integration or filtering; R0 exp(s w) is equivalent to SLERP.

**Follow-ups:**
- Where is the singularity of your Euler convention, and is it a problem for "tool pointing down"?
- How do you extract the rotation vector near 180 degrees?

**Traps:** Calling it roll-pitch-yaw (ZYX); it is ZYZ. Saying Euler angles are "singularity-free".

## Q-KIN-05
- level: basic
- topic: poses and sequences
- type: concept

**Question:** What is a "pose" and what is a "sequence" in your project?

**Expected answer:**
- A pose: a name and six joint angles in degrees, arm convention, J1 to J6, in `poses/poses.json` (droit, reverence, salut, tete_haute).
- A sequence: a text file `sequences/*.seq`, one instruction per line: `pose`, `angles` (with `=` to keep an axis, optional `t=`), `ligne X Y Z [v=]` (web app only), `attends`, `allure`, `repete N ... fin` (parser `webapp/serveur/sequences.py:24-85`).
- In the web app consecutive steps are blended without stopping; only `attends` stops. In `tools/bras.py` the arm stops at each pose.

**Follow-ups:**
- What happens to stored poses when a joint sign changes?
- Why is `ligne` not available in `tools/bras.py`?

**Traps:** Saying poses are stored in Cartesian space; they are joint angles.

## Q-KIN-06
- level: basic
- topic: spherical wrist
- type: concept

**Question:** What is Pieper's condition, and does your arm satisfy it?

**Expected answer:**
- A 6R arm with three consecutive axes intersecting at one point has a closed-form IK; usually the spherical wrist.
- In the CAD chain J4, J5 and J6 meet at one point (J5 origin on the J4 axis, J6 on J5's origin, no offset) (`geometrie_cad.json:13-85`).
- The 12.81 mm lateral offset is upstream of the wrist: it only changes the position sub-problem, not the decoupling.
- On the printed arm it is a hypothesis written in the file header (`cinematique.py:14-15`).

**Follow-ups:**
- What would you do if the wrist had a 2 mm offset?
- How would you check concurrency on the real arm?

**Traps:** Claiming the real wrist is proven spherical; it is only in the CAD.

## Q-KIN-07
- level: basic
- topic: closed-form vs numerical IK
- type: design-choice

**Question:** Why did you write a closed-form IK instead of using a numerical solver or a library?

**Expected answer:**
- Exact, microseconds, returns all solutions so branch selection is global and explicit; distinguishes "out of reach" from "out of limits" (`planif.py:105-112`).
- No dependency (plain `math`), usable from the CLI.
- A numerical solver (Newton, DLS) returns one solution near its guess, may not converge, no control of the branch.
- The research note recommended roboticstoolbox/URDF; the custom version keeps the URDF-style chain but avoids the dependency.
- Numerical differential IK is still used where it fits: the Cartesian jog (velocity command, DLS).

**Follow-ups:**
- When would you switch to numerical IK?
- How do you test that the closed form is right?

**Traps:** Saying numerical IK "is less accurate"; it can be exact to tolerance; the issues are convergence and branch control.

## Q-KIN-08
- level: intermediate
- topic: forward kinematics
- type: whiteboard

**Question:** Compute by hand the flange position at the work pose (0, 35, 75, 0, -70, 0).

**Expected answer:**
- Model angles: J5 sign is -1, so theta5 = +70.
- Elbow: (200 sin35, 0, 246.68 + 200 cos35) = (114.72, 0, 410.51).
- Wrist centre: theta2 + theta3 = 110; + 236.5 (sin110, cos110) = (+222.24, -80.89); plus 12.81 in Y: (336.95, 12.81, 329.62).
- Total pitch 35 + 75 + 70 = 180: tool points straight down; flange (336.95, 12.81, 228.92).
- Angles are from the vertical, so sin gives the horizontal part.

**Follow-ups:**
- What would change with the old 242.68 shoulder height?
- Why does J4 = 0 let you just add the pitches?

**Traps:** Forgetting the sign of J5 or the 12.81 offset; using the textbook cos-for-x convention.

## Q-KIN-09
- level: intermediate
- topic: 2R inverse kinematics
- type: whiteboard

**Question:** Derive the inverse kinematics of a planar two-link arm, with both elbow solutions.

**Expected answer:**
- x = a1 c1 + a2 c12, y = a1 s1 + a2 s12; square and add: x^2 + y^2 = a1^2 + a2^2 + 2 a1 a2 c2.
- c2 = (x^2 + y^2 - a1^2 - a2^2)/(2 a1 a2); theta2 = atan2(+/- sqrt(1 - c2^2), c2): elbow up/down.
- theta1 = atan2(y, x) - atan2(a2 s2, a1 + a2 c2).
- Reachable if |a1 - a2| <= distance <= a1 + a2: 36.5 to 436.5 mm for this arm's wrist centre.
- In the code the same with angles from the vertical (`cinematique.py:157-163`), D clamped to [-1, 1] after a 1e-9 tolerance.

**Follow-ups:**
- Why atan2 and not atan or asin?
- What happens numerically when D is 1.0000000001?

**Traps:** Using acos alone and losing the second branch; dividing by sin(theta2).

## Q-KIN-10
- level: intermediate
- topic: J1 with offset
- type: concept

**Question:** How do you compute J1 when the forearm is offset 12.81 mm from the plane of the J1 axis? Why are the "front" and "back" solutions not 180 degrees apart?

**Expected answer:**
- In the turret frame the wrist centre is at (r, d, z) with d = 12.81 fixed; rho^2 = r^2 + d^2, so r = +/- sqrt(rho^2 - d^2).
- theta1 = atan2(cy, cx) - atan2(d, r) (`cinematique.py:155-156`).
- Back solution differs by 180 - 2 atan2(d, |r|): for (300, 0, 200) tool down, -2.45 vs -177.55, 175.1 degrees apart.
- If rho < 12.81, unreachable: a cylinder of radius 12.81 mm around the J1 axis (`cinematique.py:149-150`).

**Follow-ups:**
- Which robot has the same kind of offset?
- What is the singularity associated with this cylinder?

**Traps:** Saying J1 = atan2(y, x) exactly; ignoring the inner unreachable cylinder.

## Q-KIN-11
- level: intermediate
- topic: wrist orientation
- type: whiteboard

**Question:** Once J1 to J3 are known, how do you get J4, J5, J6? What is the wrist flip?

**Expected answer:**
- R03 = Rz(theta1) Ry(theta2 + theta3); M = R03^T R must equal Rz(theta4) Ry(theta5) Rz(theta6) (`cinematique.py:164-165`).
- theta5 = atan2(+/- sqrt(M02^2 + M12^2), M22); theta4 = atan2(M12, M02); theta6 = atan2(M21, -M20) (`cinematique.py:171-174`).
- Flip: (theta4 + pi, -theta5, theta6 + pi), same tool pose.
- If sin(theta5) ~ 0, only theta4 + theta6 is defined: code returns theta4 = 0, planner keeps J4 at its current value (`planif.py:94-98`).

**Follow-ups:**
- Why do J2 and J3 simply add in R03?
- How would this change for a roll-pitch-yaw wrist?

**Traps:** Writing XYZ or RPY extraction formulas for a ZYZ wrist.

## Q-KIN-12
- level: intermediate
- topic: number of solutions and selection
- type: numbers

**Question:** How many IK solutions are there and how does the code pick one?

**Expected answer:**
- Up to 8: shoulder front/back x elbow x wrist flip (`cinematique.py:137-177`); test `test_huit_solutions_loin_des_singularites`.
- Filter by joint limits, sort by the infinity norm of the difference with the current setpoint (`planif.py:89-102`), take the first.
- Example (300, 0, 200) tool down: only 1 of 8 in limits: (-2.45, 28.88, 91.93, 0, -59.2, 2.45). In mid-workspace typically 4 in limits.
- Error messages distinguish "point hors d'atteinte" from "atteignable seulement hors des limites".

**Follow-ups:**
- Why the infinity norm rather than Euclidean?
- What could go wrong with "nearest" along a long path?

**Traps:** "Always 8", or "16 because 6R" without the decoupling argument.

## Q-KIN-13
- level: intermediate
- topic: DH parameters
- type: whiteboard

**Question:** Write the DH table of your arm. Does your code use DH?

**Expected answer:**
- The code uses a URDF/PoE-style chain: origin + axis per joint, all frames parallel at zero (`modele.py:32-44`).
- Equivalent standard DH (derived and checked numerically against the code): (theta1, 246.68, 0, -90); (theta2 - 90, 0, 200, 0); (theta3 + 90, 12.81, 0, +90); (theta4, 236.5, 0, -90); (theta5, 0, 0, +90); (theta6, 100.7, 0, 0) with (theta, d, a, alpha).
- Reasons not to use DH: offsets needed because zero is vertical; parameters ill-conditioned for parallel axes J2/J3; meshes exported in the URDF-like frames.

**Follow-ups:**
- Standard vs modified DH: what moves?
- Write the PoE screw axis of J2.

**Traps:** Claiming the code is DH-based; forgetting the theta offsets.

## Q-KIN-14
- level: intermediate
- topic: Jacobian construction
- type: concept

**Question:** How is your Jacobian computed, in which units, and how do you know it is right?

**Expected answer:**
- Geometric Jacobian: column i = [z_i x (p_e - o_i); z_i] from the frames of `reperes()` (`modele.py:79-90`).
- Per degree of arm angle (mm/deg and rad/deg), with the joint sign included.
- Tested by central finite differences of FK, +/- 1e-4 degree, linear part and angular part via the rotation vector of Ra Rb^T (`test_planif.py:34-43`).
- Example at the work pose: J1 moves the flange 5.88 mm/deg (radius 337 mm x 0.01745).

**Follow-ups:**
- Geometric vs analytic Jacobian: what is the difference?
- How does J^T relate to static torques?

**Traps:** Mixing degrees and radians; forgetting the sign.

## Q-KIN-15
- level: intermediate
- topic: 2R Jacobian
- type: whiteboard

**Question:** Compute the Jacobian of a planar 2R arm and explain its singularity physically.

**Expected answer:**
- J = [[-a1 s1 - a2 s12, -a2 s12], [a1 c1 + a2 c12, a2 c12]]; det J = a1 a2 sin(theta2).
- Singular at theta2 = 0 (stretched) or pi (folded): both joints move the tip perpendicular to the arm line; nothing moves it along the line.
- Near it, small Cartesian moves need huge joint speeds; statically (tau = J^T F) the arm holds a radial force with almost no torque.
- Here: 200 x 236.5 = 47 300 mm^2 x sin(theta3).

**Follow-ups:**
- What is Yoshikawa's manipulability?
- Where is the elbow singularity of your arm in practice?

**Traps:** Saying "the arm cannot move" at a singularity; it loses one direction only.

## Q-KIN-16
- level: intermediate
- topic: singularities of this arm
- type: concept

**Question:** What are the singularities of your arm, and why do you not start Cartesian moves from the zero pose?

**Expected answer:**
- Shoulder: wrist centre on the 12.81 mm cylinder around J1 (r = 0): J1 to J3 cannot move it across the arm plane.
- Elbow: theta3 = 0 (stretched); +/-180 is outside the limits.
- Wrist: theta5 = 0, J4 and J6 collinear.
- Zero pose = all three at once: singular values of the weighted Jacobian (11.9, 4.5, 2.05, 0, 0, 0), rank 3. Work pose: smallest 1.31 > 0.9 threshold.
- Hence `POSE_TRAVAIL` (0, 35, 75, 0, -70, 0) "loin des singularités" (`reglages.py:91-94`).

**Follow-ups:**
- With the offset, where exactly is the shoulder singularity?
- How does decoupling split det J?

**Traps:** Saying the shoulder singularity is "wrist on the J1 axis" without the offset correction.

## Q-KIN-17
- level: deep
- topic: damped least squares
- type: design-choice

**Question:** Your Cartesian jog uses a damped pseudo-inverse. Write the formula, explain the damping schedule and the weighting.

**Expected answer:**
- SVD of W J = U S V^T, dq = V diag(s_i/(s_i^2 + lambda^2)) U^T W dx (`pilote.py:883-887`).
- lambda^2 = 0 if s_min >= eps, else (1 - (s_min/eps)^2) eps^2 = eps^2 - s_min^2, eps = 0.9 mm/deg (`SEUIL_SINGULARITE`). Then s_min^2 + lambda^2 = eps^2: the weak direction's gain fades linearly to zero, continuous at the threshold.
- W = diag(1,1,1,150,150,150): 150 mm per rad makes rotation rows commensurate with mm rows; the SVD depends on units.
- Then a common scale factor keeps every joint under its speed; a CLIK pull-back (gain 4 /s) removes integration drift.

**Follow-ups:**
- Why not constant damping?
- What does the choice of 150 mm change?
- What is the cost of damping?

**Traps:** Writing (J^T J)^-1 J^T without saying it diverges at singularities; saying damping removes the singularity.

## Q-KIN-18
- level: intermediate
- topic: X-line speed
- type: numbers

**Question:** Straight lines along X only reach about 7 mm/s at half speed while you asked 40 mm/s. Why?

**Expected answer:**
- At the work pose J dq = (1,0,0,0,0,0) gives dq = (0, 0.279, -0.423, 0, -0.144, 0) deg per mm.
- J2 is limited to 3.85 deg/s (`reglages.py:42`): 3.85 / 0.279 = 13.8 mm/s at full speed, 6.9 mm/s at half: matches the journal.
- The planner stretches the step time when an axis would exceed its speed (`planif.py:142-145`); the line stays straight but slower.
- Along Y, J1 needs 0.17 deg/mm at 9.4 deg/s: 55 mm/s, so Y-lines reach 40 mm/s.

**Follow-ups:**
- How would you raise the limit? What stops you raising J2 speed?
- Would a different work pose help?

**Traps:** Blaming the PC or the serial link.

## Q-KIN-19
- level: intermediate
- topic: joint vs Cartesian planning
- type: concept

**Question:** How does your planner handle joint moves and straight-line moves?

**Expected answer:**
- J steps: linear in joint space, duration = max |dq_i|/vmax_i so all axes arrive together (`planif.py:159-166`).
- L steps: points every 1 mm / 0.5 deg, position linear, orientation R0 exp(s w), closed-form IK nearest to the previous point (`planif.py:117-147`).
- Refuse if a joint jumps > 8 deg between neighbours (branch change) or needs > 12x slowdown (singularity); otherwise stretch the step time.
- All steps concatenated at constant speed, then smoothed; output every 20 ms.

**Follow-ups:**
- Why 1 mm steps?
- What does a J move do to the tool orientation?

**Traps:** Saying the tool path of a J move is straight.

## Q-KIN-20
- level: deep
- topic: moving-average smoothing
- type: whiteboard

**Question:** Show that your double moving average bounds velocity, acceleration and jerk, and compute the peak acceleration for J2.

**Expected answer:**
- q1(t) = (1/T) integral over [t-T, t] of q: dq1/dt = mean of raw velocity over the window, so |v| <= vmax by construction.
- d2q1/dt2 = (v(t) - v(t-T))/T: a velocity step dv gives constant accel dv/T for T: trapezoid.
- Second window T2 ramps the acceleration: jerk <= a/T2: S-curve-like.
- T1 = 0.8 s, T2 = 0.24 s (`reglages.py:48-49`). J2: 3.85/0.8 = 4.81 deg/s^2 < ACCEL_MAX 5. J1: 11.75 < 12, J3: 11.9 < 12.
- Reversal (dv = 2 vmax) exceeds: handled by the local slowdown loop.
- Adds (n1 + n2 - 2) dt = 1.0 s to every trajectory.

**Follow-ups:**
- How big is the corner cut? (about T |dv| / 8)
- Is it time-optimal?

**Traps:** Saying the smoothing "might" exceed vmax; it cannot.

## Q-KIN-21
- level: deep
- topic: planner design choice
- type: design-choice

**Question:** Why moving averages rather than trapezoids, quintic splines, Ruckig or TOPP-RA?

**Expected answer:**
- Need: blend many steps without stopping (lines, drawings), bounded speed, bounded acceleration, limited jerk, with numpy only.
- Moving average gives blending for free, velocity bound by construction, accel = dv/T, jerk limited; about 50 lines.
- Costs: not time-optimal, fixed 0.8 s acceleration time even for short moves, +1 s per trajectory, corner cut grows with speed.
- Ruckig: time-optimal online jerk-limited, recommended by the research note, but a dependency and still needs a path; TOPP-RA: optimal along a path but no jerk limit.
- Known in CNC as FIR-filter interpolation.

**Follow-ups:**
- How would you integrate Ruckig if cycle time mattered?
- How would you guarantee a maximum corner deviation?

**Traps:** Claiming the planner is optimal.

## Q-KIN-22
- level: intermediate
- topic: acceleration limit loop
- type: concept

**Question:** What happens when the smoothed trajectory still exceeds an acceleration limit?

**Expected answer:**
- Up to 12 iterations (`planif.py:223-242`): smooth, compute accelerations by second differences, find raw pieces influencing each excess (marge = n1 + n2 - 2 samples before), stretch them by min(excess, 3) x 1.02, resmooth.
- Pieces where the arm is still are not stretched.
- Fails with "trajet impossible a lisser" after 12.
- Test: a J1 reversal +45/-45 accepted, total time < 1.35 x raw (local slowdown).

**Follow-ups:**
- Why does stretching by the excess ratio work (a = dv/T)?
- How do you check velocity at the end?

**Traps:** Saying the whole trajectory is slowed uniformly.

## Q-KIN-23
- level: intermediate
- topic: execution time scaling
- type: concept

**Question:** How do pause, resume and the speed override work during a trajectory without leaving the path?

**Expected answer:**
- The trajectory is a table of joint vectors; the pilot advances a trajectory time tau by rate x dt each 20 ms (`pilote.py:780-793`).
- Rate ramps to the override over 0.9 s plus a 0.12 s first-order filter; pause = rate to 0; soft stop = rate to 0 then end.
- Pure time scaling: the joint path is unchanged; velocities scale by k, accelerations by k^2, so slowing is always safe.

**Follow-ups:**
- What is the acceleration along the path during a pause ramp?
- Why not replan on override change?

**Traps:** Saying the arm leaves the path to stop.

## Q-KIN-24
- level: intermediate
- topic: joint limits
- type: concept

**Question:** How are joint limits defined and enforced, and how do they interact with IK?

**Expected answer:**
- Three layers, tightest wins (`limite_utile`, `cinematique.py:191-195`): limits learned on the arm (stored on the boards, read at connection; copy in `LIMITES`), CAD caps (first contact sweeping one joint, minus 5 degrees, `PLAFONDS_CAD`), firmware caps in config.h.
- Values: J1 -97.48/+106.09, J2 -94.49/+94.58, J3 -121.56/+117.87, J4 and J6 +/-178, J5 -90.36/+91.86.
- IK computes all 8, then filters; refusal messages distinguish out of reach from out of limits.
- Planner checks every 5th sample (100 ms) for limits, height and collisions.

**Follow-ups:**
- Why +/-178 and not +/-180 for the servos?
- Why does a negative sign flip the CAD cap?

**Traps:** Saying limits are only in the firmware.

## Q-KIN-25
- level: intermediate
- topic: signs
- type: debugging

**Question:** The 3D view and the real wrist turn in opposite directions. What do you change?

**Expected answer:**
- First decide the reference: the 3D view must move like the real arm.
- Two places: the model sign (`SIGNES` in `cinematique.py:53`) changes the angles computed for a tool pose; the firmware sign changes the real direction for a command. Changing one without the other moves the problem.
- If the firmware direction is right physically (positive = agreed convention), fix `SIGNES`; check with a one-axis test (`sequences/j4_plus45.seq`).
- Re-check stored poses and sequences: they are joint angles and change meaning.
- Current: SIGNES = (1,1,1,-1,-1,-1); J4 confirmed 2026-11-25 (firmware +1, model -1), J5 observed, J6 on trial.

**Follow-ups:**
- Why can a wrong J6 sign go unnoticed for a while?
- Which test proves J6 cannot move the flange position?

**Traps:** Flipping both signs at once.

## Q-KIN-26
- level: intermediate
- topic: J4 sign story
- type: behavioral

**Question:** Tell me about a time you got confused by a sign convention and how you got out of it.

**Expected answer:**
- 24 November: three round trips on the J4 sign (JOURNAL_2026-11-24_25, "Ce qui a été raté").
- Cause: changing the model sign only changes computed angles; changing the firmware only changes the physical direction; mixing the two kept moving the error.
- Resolution: fix one reference (3D view must match the real wrist), change one thing at a time, confirm with Jibs; final firmware +1, model -1, confirmed 2026-11-25.
- Lesson: write down which layer owns a convention; one change per test.

**Follow-ups:**
- How would you design the software so this cannot happen?
- What test would catch it automatically?

**Traps:** Blaming the tools; not stating the lesson.

## Q-KIN-27
- level: intermediate
- topic: zero error
- type: behavioral

**Question:** Have you ever had a calibration error that made your model wrong? How did you find it and what did it change?

**Expected answer:**
- 2026-11-24: zeros of J1 to J3 retaken with the arm straight; in that pose the old zeros read J2 -25.40 degrees: the J2 zero had been 25 degrees off (GUIDE section 6), cause not established.
- Consequences: every computed tool position wrong (about 15 cm at the tool for 25 degrees at a 340 mm lever), limits counted from zero shifted by 25 degrees on the arm, invisible in any reading.
- Actions: rule "check the zero by eye before moving towards the limits", skill `zeros-et-limites`, J2 limits to recheck.
- In calibration terms: joint zero offsets are the first parameters to identify.

**Follow-ups:**
- How would you detect a drifting zero automatically?
- How do you set a zero more precisely than by eye?

**Traps:** Presenting zeros as precise.

## Q-KIN-28
- level: intermediate
- topic: heart sequence
- type: debugging

**Question:** When playing the heart drawing, the tool rotates at the start and end. Why, and how do you fix it?

**Expected answer:**
- The approach is an `angles ...` step: joint interpolation, which does not keep tool orientation.
- The heart itself is `ligne` steps that keep orientation, so the rotation appears only on the approach and return.
- Fix: approach with a straight line from a clearance pose (A_FAIRE).
- Also: the start angles were computed with the old shoulder height, FK now puts them at Z 283.3 instead of 279.3; the first line absorbs 4 mm.

**Follow-ups:**
- When is a joint move still the right choice?
- How would you compute a clearance pose?

**Traps:** Blaming J6's sign without checking the step types.

## Q-KIN-29
- level: intermediate
- topic: singular line refusal
- type: debugging

**Question:** The planner refuses a line with "ligne droite trop proche d'une singularité" or "le bras devrait changer de configuration". What do you check and do?

**Expected answer:**
- "Trop proche": some axis would need more than 12x the nominal time (`RALENTI_MAX`, `planif.py:142-144`): near theta5 = 0, theta3 = 0 or the 12.81 mm cylinder.
- "Changer de configuration": a joint jumps > 8 deg between points 1 mm apart (`SAUT_MAX_DEG`): IK branch switch, e.g. wrist flip at theta5 = 0 or a joint limit forcing another branch.
- Check the joint values along the line (FK/IK CLI), J5 near 0, J4/J6 near +/-178.
- Remedies: tilt the tool a few degrees (keeps J5 away from 0), change the start pose/branch, split the line, use a joint move for that part.

**Follow-ups:**
- Why is the second message sometimes misleading?
- Why not just allow the jump at low speed?

**Traps:** Raising `RALENTI_MAX` blindly.

## Q-KIN-30
- level: deep
- topic: collision algorithm
- type: concept

**Question:** Explain your collision checker: representation, algorithm, cost.

**Expected answer:**
- CAD meshes per segment (7), sampled once into surface points every 4 mm, voxel-downsampled (`collisions.py:75-96`); e.g. base 83 802 points, tool holder 522.
- One cKDTree per segment in its own frame, plus bounding box and sphere.
- Per non-adjacent pair (15 pairs): bounding-sphere broad phase; transform the smaller cloud into the larger one's frame (trees never rebuilt); AABB filter; nearest-neighbour query capped at the margin (`collisions.py:179-190`).
- Table: lowest z of each cloud.
- Margin 10 mm; documented 1.6 ms median, 8 ms worst per pose (cycle 20 ms); O(m log n) per pair.

**Follow-ups:**
- Why transform points and not rebuild trees?
- Why is the base the largest cloud and does it matter?

**Traps:** Saying it uses capsules or FCL at run time.

## Q-KIN-31
- level: deep
- topic: collision accuracy and alternatives
- type: design-choice

**Question:** How accurate is it, how did you validate it, and why not capsules or FCL?

**Expected answer:**
- Sampled-surface distance overestimates true distance: < 1 mm in 95 % of cases, 3.4 mm worst (4 mm vs 1 mm sampling); alarm between about 6.6 and 10 mm true distance; never misses a contact.
- Validated against Cowork's J2 x J3 map made with python-fcl on full meshes: same verdict on all 1485 compared cells (`test_collisions.py:88-108`).
- Capsules: fast but hand-fitted and conservative; FCL/GJK: exact but C++ dependency and convex decomposition; point clouds: numpy/scipy only, any mesh, known error bound, fast enough.

**Follow-ups:**
- When would point clouds fail (thin parts, interpenetration)?
- How would you add a tool on the flange?

**Traps:** Claiming "exact" collision detection.

## Q-KIN-32
- level: intermediate
- topic: adjacent segments
- type: concept

**Question:** You do not check adjacent segments. Is that a hole?

**Expected answer:**
- Adjacent segments touch by construction (bearings, shafts), so they would always collide.
- Their relative pose depends on one joint only, so their possible contact is fully described by an interval of that joint: the CAD caps (`PLAFONDS_CAD`: sweep each joint alone, first contact minus 5 degrees).
- Contacts found: J2 upper arm vs turret, J3 forearm vs upper arm, J5 wrist nut vs fork: all adjacent pairs.
- So the single-joint sweep is exact for them; non-adjacent pairs need the full check.

**Follow-ups:**
- Why would a single-joint sweep NOT be enough for non-adjacent pairs?
- What about cables?

**Traps:** "It's fine because they never collide."

## Q-KIN-33
- level: deep
- topic: discrete collision checking
- type: concept

**Question:** Your collision checks are discrete. How do you avoid tunnelling and stopping inside an obstacle?

**Expected answer:**
- Planned trajectories: every 5th sample (100 ms) is checked; the 10 mm margin covers the motion between checks (wrist at 33 deg/s: 3.3 deg per 100 ms).
- Joint pursuit: check the braking point p + v|v|/(2 x 0.8 a), not the next step (`pilote.py:810-821`); if it collides, brake to the last verified stopping point. Test: J3 needs 4.7 deg to stop and stops before the margin.
- Escape rule: inside the margin, a step is allowed if it does not get closer, judged with a probe 3 degrees ahead because of 0.5 mm distance noise (`collisions.py:221-244`).
- Continuous methods (swept volumes, conservative advancement) would guarantee it formally.

**Follow-ups:**
- Why the probe 3 degrees ahead?
- What does a model error do to this logic?

**Traps:** Claiming continuous collision detection.

## Q-KIN-34
- level: intermediate
- topic: height guards
- type: design-choice

**Question:** You have two height guards. What do they do and why are they different?

**Expected answer:**
- `tools/bras.py:69-83`: worst-case bound without trusting the kinematics (J3 sign unknown, tool straight down), refuses below 100 mm above the base underside.
- Web app (`planif.py:64-68`): real FK, elbow, wrist centre and flange above 60 mm (`HAUTEUR_MINI_MM`).
- The first was written before the kinematics existed and is conservative; the second relies on the model and is complemented by mesh collisions with the table.

**Follow-ups:**
- What does neither guard see?
- Which one would you keep long-term?

**Traps:** Saying they are the same check.

## Q-KIN-35
- level: deep
- topic: model verification
- type: concept

**Question:** Your file says the kinematics is "not verified on the arm". What exactly is verified, what is not, and how would you verify it?

**Expected answer:**
- Verified in software: FK-IK round trip on 2000 random poses, two FK implementations agree to 1e-9, Jacobian vs finite differences, collision checker vs FCL.
- Verified on the arm: J4 and J5 directions match the 3D view.
- Not verified: lengths, vertical zero, wrist concurrency, sign of X and of the 12.81 offset, J6 sign; no external position measurement, so no accuracy figure (`README.md:225`).
- Plan: zero with a level; J2 = 90 should put the flange 537.2 mm forward, 12.81 left, at 246.68 mm; ruler checks; pen line on paper; same point touched from several configurations; then least-squares calibration.

**Follow-ups:**
- Which single measurement checks the sign of the offset?
- How do you separate backlash from geometry errors?

**Traps:** Saying "the tests prove it works".

## Q-KIN-36
- level: deep
- topic: kinematic calibration
- type: concept

**Question:** Explain kinematic calibration. How many parameters, how many poses, and what goes wrong with DH for your arm?

**Expected answer:**
- x = f(q, phi); measure poses, linearise dx = J_phi dphi, stack, solve least squares, iterate (Gauss-Newton / LM).
- Minimal parameter count 4R + 2P + 6 = 30 for a 6R arm (with base and tool); joint zero offsets included.
- Position-only gives 3 equations per pose: at least 10 poses, in practice several times more, chosen to excite all parameters; check rank/condition of J_phi.
- J2 parallel to J3: DH common normal ill-defined under small misalignment, parameters discontinuous; use Hayati's beta or PoE.
- Floor set by backlash (J1 1.73 deg, J2 about 3 deg) and encoder errors (up to 0.9 deg), which calibration does not remove.

**Follow-ups:**
- Which parameters are not identifiable with position-only data?
- What measurement device would you use on a student budget?

**Traps:** Saying calibration fixes backlash.

## Q-KIN-37
- level: intermediate
- topic: error budget
- type: numbers

**Question:** Roughly what tool error do you expect from your joint errors?

**Expected answer:**
- Tip error ~ lever x angle in rad: 1 degree at a 340 mm lever ~ 6 mm.
- J1 backlash 1.73 deg; the journal measured 0.3-0.55 deg lag after reversal: 2.6 to 3.3 mm at a corner.
- J2 about 3 deg of backlash as a step at vertical; the manual says 2 deg is 1 to 2 cm at the tool, arm extended.
- Encoders: 0.71 deg (J1), 0.91 deg (J3) worst: up to about 5 mm.
- Unknown geometry error on top: no external measurement yet.

**Follow-ups:**
- Which joint dominates and why?
- How does pose choice change the budget?

**Traps:** Giving a sub-millimetre accuracy claim.

## Q-KIN-38
- level: deep
- topic: shoulder height change
- type: debugging

**Question:** You changed the shoulder height from 242.68 to 246.68 mm in the model. What changes on the real arm, and what must be re-checked?

**Expected answer:**
- For the same Cartesian target the IK now gives angles that put the real tool 4 mm lower than before (the old model underestimated the height); A_FAIRE asks to replay `demo_lignes` at low speed and watch the clearance above the table.
- The 3D view, height guard and collisions follow automatically (single source); `tools/bras.py` has its own copy, updated by hand.
- Tests recalibrated: collision reference `J3_CONTACT` 71.0 -> 72.45; `test_bras` uses the constant.
- Stale numbers elsewhere: sequence comments (X=337 Z=225 now 228.9), coeur_z start pose, older docs (779.88).
- No flash needed: firmwares do no kinematics.

**Follow-ups:**
- How would you avoid the duplicated constant in `bras.py`?
- Which safety margins depend on this number?

**Traps:** Saying it only affects the drawing.

## Q-KIN-39
- level: intermediate
- topic: jog near zero pose
- type: debugging

**Question:** In the Cartesian jog, the tool moves slowly and imprecisely when you start from the vertical arm. What is happening?

**Expected answer:**
- The vertical pose is triply singular (elbow stretched, wrist straight, wrist centre on the 12.81 mm cylinder): rank 3.
- s_min < 0.9 mm/deg, so DLS damping is on: lambda^2 = eps^2 - s_min^2; the weak directions get almost no response, the CLIK pull-back cannot correct those directions either.
- Common speed scaling may slow the whole gesture because some joints need large rates.
- Remedy: start from POSE_TRAVAIL (0, 35, 75, 0, -70, 0), smallest singular value 1.31 (`webapp/LISEZ_MOI.md` section 8).

**Follow-ups:**
- How would you show the user how close they are to a singularity?
- Would null-space motion help here?

**Traps:** Blaming communication lag.

## Q-KIN-40
- level: deep
- topic: blending versus accuracy
- type: concept

**Question:** Your straight lines are smoothed in joint space. Are they still straight? How much do corners get cut?

**Expected answer:**
- Averaging joint vectors of a curved joint path pulls inside the curve: error ~ 0.5 q'' sigma^2 with sigma^2 = (0.8^2 + 0.24^2)/12 = 0.058 s^2; small in practice: 0.16 mm measured in simulation on a 120 mm Y-line, test tolerance 0.2 mm (`test_planif.py:67-77`).
- Corners: one box of width T cuts a corner by about T |v_b - v_a| / 8: 90-degree turn at 40 mm/s ~ 5.7 mm; demo_lignes first corner passed at 2.9 mm in my simulation; test allows 5 mm.
- To keep exact corners: `attends` at the point, or lower speed, or Cartesian-space blending with a bounded radius.

**Follow-ups:**
- Why not smooth in Cartesian space?
- How does the speed override affect the corner cut?

**Traps:** Saying lines are "perfectly straight" on the real arm; the model is unverified and backlash adds mm.

---

# Questions — Main ESP32 firmware (J1–J3)

## Q-FW-01
- level: basic
- topic: system role
- type: concept

**Question:** What does the main ESP32 actually do? Does it run the motor control loop?

**Expected answer:**
- No. Each stepper has a Makerbase MKS SERVO42D/57D board that runs field-oriented control on its own MT6816 encoder (16384 counts per turn): torque loop at 20 kHz, speed and position loops at 10 kHz.
- The ESP32 is a supervisor:
  - sends position and speed orders over CAN (`F4H` relative, `F5H` absolute);
  - reads the motor position (`31H`) and the joint-side AS5600 encoders through a TCA9548A;
  - enforces limits, the self-test and the holding rule;
  - runs three motion modes: jog, `bouge`, stream mode (`flux`).
- J4–J6 are on a second board (the Waveshare servo board), coordinated by the PC over USB.

**Follow-ups:**
- Why not close the position loop on the ESP32 with the joint encoder?
- What would change if the ESP32 drove STEP/DIR instead of CAN?

**Traps:** Saying the ESP32 "generates step pulses" or "runs a PID on the motors". It only runs a slow outer correction, in stream mode and at the end of a `bouge`.

## Q-FW-02
- level: basic
- topic: CAN physical layer
- type: concept

**Question:** Explain how CAN works electrically and why you need 120 Ω resistors.

**Expected answer:**
- Differential pair CANH/CANL:
  - recessive = both lines ≈ 2.5 V, difference ≈ 0;
  - dominant = CANH ≈ 3.5 V, CANL ≈ 1.5 V, difference ≈ 2 V.
- Wired-AND: one dominant node wins the bus.
- Receivers look only at the difference, so common-mode noise cancels.
- 120 Ω ≈ the characteristic impedance of the twisted pair. One resistor at each end of a **line** (not a star) absorbs reflections and pulls the bus back to recessive.
- Off power you expect ≈ 60 Ω between H and L. The project measured 54.3 Ω.
- Here: SN65HVD230 module → J1 → J2 → J3, 24 AWG twisted pair, terminator on J3 clamped in the terminal.

**Follow-ups:**
- Why is 54.3 Ω and not 60 Ω worth investigating?
- What happens with a stub or with only one terminator?

**Traps:** Saying the resistors are "pull-ups" or that a star topology is fine. Forgetting that you need two terminators, not one per node.

## Q-FW-03
- level: basic
- topic: CAN frame
- type: concept

**Question:** Walk me through a CAN data frame. What are arbitration and the ACK slot?

**Expected answer:**
- Fields: SOF, 11-bit ID, RTR, IDE, r0, DLC (0–8), data, CRC-15, CRC delimiter, ACK slot, ACK delimiter, EOF (7), IFS (3). That is 47 + 8×DLC bits before stuffing (111 bits for 8 bytes; up to about 135 with stuffing).
- **Arbitration**: nodes send the ID bit by bit and read back. Sending recessive but reading dominant means you lost, so you stop. The lowest ID wins, without destroying the winning frame.
- **ACK**: the transmitter sends recessive; any correct receiver forces dominant. No ACK counts as an error and the frame is retransmitted.
- **Bit stuffing**: one opposite bit after 5 identical bits, for resynchronisation.

**Follow-ups:**
- What happens to the ESP32's error counters when all drivers are unpowered?
- In the MKS protocol, which node has priority, given that the ID is just the board ID?

**Traps:** Saying the ID is a destination address in the CAN sense, or that CAN has no CRC.

## Q-FW-04
- level: basic
- topic: MKS frame and checksum
- type: whiteboard

**Question:** Write the CAN frame that sends J2 (ID 2) to absolute position +16384 counts at 60 rpm with acc 236, including the checksum.

**Expected answer:**
- ID = 0x002, DLC 8.
- Data: `F5 00 3C EC 00 40 00 CS`. Speed is 12 bits big-endian (`00 3C` = 60), acc 0xEC = 236, position is signed int24 big-endian (`00 40 00` = 16384).
- CS = (0x02 + 0xF5 + 0x3C + 0xEC + 0x40) & 0xFF = 0x25F & 0xFF = **0x5F**. The ID is included in the sum.
- Code: `mks_can.cpp:58-83` (`echanger`), `:226-238` (`mksAllerAbsolu`).

**Follow-ups:**
- How is a negative position encoded?
- Why would speed 0 with position 0 be dangerous? (It is the stop frame; the code refuses `trMin == 0`, `mks_can.cpp:227-228`.)

**Traps:** Forgetting the ID in the checksum. Using little-endian. Putting the direction in bit 7 of the speed byte (the code always sends 0 there and uses the sign of the int24).

## Q-FW-05
- level: basic
- topic: why a multiplexer
- type: design-choice

**Question:** Why is there a TCA9548A between the ESP32 and the AS5600s?

**Expected answer:**
- The AS5600 has a **fixed** I2C address, 0x36. Three on one bus would collide.
- The TCA9548A at 0x70 connects one downstream channel at a time: write one byte with bit *n* set.
- Channels actually used: 5, 6, 7 for J1, J2, J3, found during bring-up 03 (the plan said 0, 1, 2).
- Alternatives: AS5600L (programmable address), analog OUT into the ESP32 ADC (noisy), PWM out, SPI encoders, a second I2C controller (only 2 for 3 sensors).

**Follow-ups:**
- What does each encoder read cost on the bus at 100 kHz?
- Why 100 kHz and not 400 kHz?

**Traps:** Saying the multiplexer adds "more bandwidth". It is only for addressing.

## Q-FW-06
- level: basic
- topic: holding rule
- type: behavioral

**Question:** Tell me about a design mistake you made on this project and what you learned.

**Expected answer:**
- The first firmware applied "motors disabled at start-up" and released all motors at boot.
- Opening the USB serial port resets an ESP32 DevKit (DTR/RTS). So launching `tools/jog.py` rebooted the board, which released J2, and **J2 fell** (18 Nov, `FIRMWARE_PLAN.md:337`).
- Lesson: for a loaded axis without a brake, "released" is not the safe state. "Stopped and holding" is.
- Result, the holding rule:
  - a powered motor is always held;
  - the firmware never releases on its own;
  - any fault means stop and hold;
  - release needs `libre <axe>`, one named axis.
- Code: `setup()` only reads `3AH`, aborts use `F7H` (the motor stays enabled).

**Follow-ups:**
- Which situation can no software fix? (Power loss or e-stop: J2 and J3 fall because the drivetrain is backdrivable.)
- How do you prevent a reset from happening at all?

**Traps:** Blaming the hardware, or presenting it as someone else's error. The interviewer wants ownership and the generalised lesson.

## Q-FW-07
- level: basic
- topic: self-test
- type: concept

**Question:** What does the self-test check, and why does nothing move before it passes?

**Expected answer:**
- **Multiplexer** answers at 0x70.
- **Each encoder**:
  - answers;
  - magnet detected;
  - 20 reads with spread ≤ 6 counts (≈ 0.5°);
  - zero defined;
  - warning if the magnet is too far or too close.
- **Each board**:
  - answers to `40H`;
  - board **type** matches (42D vs 57D, which catches an ID set on the wrong board);
  - calibrated;
  - mode = 5 (SR_vFOC);
  - stall flag clear;
  - position and enable readable;
  - warning if the motor is released.
- **CAN**: controller running; warning if TEC or REC > 95.
- `diagOk = errors == 0`, checked by jog, `bouge` and `flux`.
- Why: every motion computation depends on these facts. A missing magnet gives a random angle, a wrong zero shifts every limit, a wrong ID moves the wrong motor. The self-test is read-only, so it is always safe to run.

**Follow-ups:**
- When is it rerun automatically? (At boot, on `diag`, and when all boards reappear after power returns.)
- What is not checked? (Absolute encoder accuracy, real coherence over the full range.)

**Traps:** Claiming it checks motor-encoder coherence across the range. The "coherence" line is informational only.

## Q-FW-08
- level: basic
- topic: values
- type: numbers

**Question:** Give me the gear ratios, the speed cap, and the resulting joint speeds.

**Expected answer:**
- J1 = 10 × 145/40 = **36.25**; J2 = 50 × 53/30 = **88.33**; J3 = 10 × 72/20 = **36** (`config.h:46-52`).
- Cap: **60 rpm** at the motor (`MVT_VITESSE_MAX_TR_MIN`, `JOG_VITESSE*`).
- Joint speed = 360 °/s ÷ ratio: J1 ≈ 9.9 °/s, J2 ≈ 4.1 °/s, J3 = 10 °/s.
- Resolution: 0.088° per AS5600 count; motor 0.0006° (J1, J3) and 0.00025° (J2) per count at the joint.

**Follow-ups:**
- Why 60 and not 150 rpm?
- Why design ratios instead of measured ones?

**Traps:** Quoting the measured ratios 37.2 / 87.2 / 37.8, which were abandoned. Saying J2's pulley has 42 teeth (an old assembly guide).

## Q-FW-09
- level: basic
- topic: serial protocol
- type: design-choice

**Question:** Why a text protocol at 115200 baud instead of a binary one?

**Expected answer:**
- Text can be typed by hand during bring-up, the logs are readable, the PC parser is trivial, and it fits the load: a `c` setpoint line ≈ 25 B every 20 ms ≈ 11 % of the link.
- Format: `PREFIX;fields`, and every command ends with one final line (`REP;ok|refus;...` or `...;fin`), so the PC knows when a command is done.
- Same commands on both boards: `bras.py` treats them identically (`qui`, `duree`, `bouge ... t=`), and the planned merge onto one ESP32 changes nothing on the PC side.
- Cost:
  - no CRC on the serial link;
  - parsing work on the ESP32;
  - uplink ≈ 60 % used with the per-cycle `D;` diagnostic;
  - the research note recommended binary COBS + CRC at 921600 baud.

**Follow-ups:**
- When would you switch to binary?
- How do you handle a garbled line? (sscanf fails; in stream mode any non-`c` line stops the mode.)

**Traps:** Claiming text is "too slow" in general, without numbers.

## Q-FW-10
- level: intermediate
- topic: program structure
- type: design-choice

**Question:** How is the firmware structured in time? Tasks, interrupts, loop?

**Expected answer:**
- Arduino-ESP32 2.0.17. One `loop()` on core 1 (priority-1 `loopTask`); no application FreeRTOS tasks.
- `loop()`:
  - builds a line (max 80 characters), calls `traiter()`, retakes the coherence reference;
  - every 500 ms runs `surveiller()` (board presence, coherence at rest, CAN upkeep);
  - `delay(5)`.
- Moves, jog steps and stream mode are blocking loops that poll `Serial.available()` to abort.
- Timing uses absolute `millis()` deadlines; stream mode skips ahead if more than 4 periods late.
- Background: the TWAI interrupt fills a 32-frame queue; the UART interrupt fills a 256 B RX buffer.
- The research note recommended ESP-IDF with pinned tasks. A super-loop was chosen for simplicity: no races, deterministic order, and 11 ms measured within a 20 ms period.

**Follow-ups:**
- What can't happen during a `bouge`? (At-rest coherence monitoring, presence monitoring.)
- How would you split it into tasks if you needed 200 Hz?

**Traps:** Claiming it uses both cores or RTOS tasks. Claiming it has a watchdog on the control loop.

## Q-FW-11
- level: intermediate
- topic: bit timing
- type: whiteboard

**Question:** Derive the TWAI bit timing for 500 kbit/s. What is the sample point and why does it matter?

**Expected answer:**
- `TWAI_TIMING_CONFIG_500KBITS()` = BRP 8, TSEG1 15, TSEG2 4, SJW 3.
- 80 MHz APB / 8 = 10 MHz, so TQ = 100 ns.
- Bit = 1 + 15 + 4 = 20 TQ = 2 µs, i.e. 500 kbit/s.
- Sample point = 16/20 = **80 %**. It sits late enough for propagation and ringing to settle, early enough to leave SJW room for resynchronisation. 75–87.5 % is the usual target.
- 500 kbit/s = the MKS `CanRate` default; the bus is a few metres long.

**Follow-ups:**
- What limits the bus length at a given bit rate?
- What if the MKS boards were set to 1 Mbit/s and the ESP32 to 500 kbit/s?

**Traps:** Saying CAN has no clock synchronisation, or confusing the bit rate with the frame rate.

## Q-FW-12
- level: intermediate
- topic: bus load
- type: numbers

**Question:** Estimate the CAN bus load in stream mode.

**Expected answer:**
- Per axis per 20 ms cycle:
  - `31H` request (DLC 2, 63–75 bits);
  - `31H` reply (DLC 8, 111–135 bits);
  - `F5H` order (DLC 8, 111–135 bits);
  - ack (DLC 3, 71–85 bits);
  - total ≈ 356–430 bits.
- ×3 axes ≈ 1070–1290 bits per 20 ms ≈ 53–65 kbit/s ≈ **11–13 %** of 500 kbit/s.
- Conclusion: bandwidth is not the bottleneck. Sequential request-reply latency and the I2C reads are. The measured cycle is 11 ms.

**Follow-ups:**
- How would you cut latency? (Pipeline requests to the three IDs, use MKS periodic auto-report `01H`, skip AGC/STATUS reads each cycle, I2C at 400 kHz.)
- Where does the rest of the 11 ms go?

**Traps:** Treating 500 kbit/s as 500 kB/s. Ignoring stuffing and overhead bits.

## Q-FW-13
- level: intermediate
- topic: ID collision
- type: debugging

**Question:** You connect three new drivers to the bus and it is flooded with traffic nobody asked for. What's going on?

**Expected answer:**
- All MKS boards ship with CAN ID 1.
- In this protocol the reply uses **the same ID as the request**. So each board's reply looks like a command to the others, they reply, and the loop never ends.
- Fix: set IDs 1, 2, 3 one board at a time in each board's menu before chaining them (`FIRMWARE_PLAN.md:219`).
- Check afterwards: `bringup/01_can_lecture` reads `40H` from each ID; the bus shows zero errors.

**Follow-ups:**
- How would a better protocol avoid this? (Separate request and response IDs, like CANopen SDO.)
- How does the firmware avoid mistaking a reply? (One outstanding request; filter on ID + code + checksum; flush stale frames.)

**Traps:** Blaming termination or the bit rate first without looking at the IDs.

## Q-FW-14
- level: intermediate
- topic: sign conventions
- type: debugging

**Question:** On J3, a positive order moves the arm correctly but the position reading goes negative. How did you find it and handle it?

**Expected answer:**
- Bring-up 02/04: a +16384 order turned J3's shaft the same physical way as J2's, but `31H` read −16396 to −16400 (`FIRMWARE_PLAN.md:229`).
- Bring-up 05: an absolute `F5H` +16384 went the same physical way; only the *reading* is inverted.
- Handling: a per-axis `signeLecture = -1` (`config.h:52`). Every motor position is used as `signeLecture × 31H`, in the "order scale".
- A separate `signeEncodeur` (−1 for J1 and J3) maps the AS5600 to the same positive direction.
- Root cause not found (possibly the board's `Dir` menu); it is stored as data rather than guessed.

**Follow-ups:**
- Why test absolute and relative separately?
- What would break if the sign were wrong in stream mode? (The P term would push away from the target and run away until the 5°/12° safeties trip.)

**Traps:** Claiming the motor was wired backwards. The order direction was right.

## Q-FW-15
- level: intermediate
- topic: AS5600 principle
- type: concept

**Question:** How does an AS5600 measure an angle, and what does the AGC tell you?

**Expected answer:**
- A diametrically magnetised magnet on the shaft end; Hall plates measure the field components, which vary as sin/cos of the angle; a CORDIC computes atan2. Output is 12 bits = 4096 counts per turn = 0.088°.
- AGC adjusts gain to keep the amplitude constant: **high AGC = weak field (too far), low AGC = strong field (too close)**. At 3.3 V the range is 0–128; target mid-range (project: 40–90).
- STATUS: MD (detected), ML (too weak), MH (too strong).
- Registers read: 0x0B STATUS, 0x0C–0x0D RAW ANGLE, 0x1A AGC (`encodeurs.cpp:30-48`).
- History: AGC 128 "too far" on 17 Nov (J1 gap 8 mm); after longer holders AGC 2–7 "too close"; J3 at 72 after a fix.

**Follow-ups:**
- Does a good AGC mean an accurate encoder? (No. Eccentricity and tilt give a once-per-turn error the AGC doesn't show.)
- Why RAW ANGLE rather than ANGLE with ZPOS burned into the chip?

**Traps:** Saying the AS5600 is optical or incremental. Claiming AGC measures alignment.

## Q-FW-16
- level: intermediate
- topic: angle computation
- type: whiteboard

**Question:** Write the joint-angle computation from a raw AS5600 reading. How do you handle wrap-around and multi-turn?

**Expected answer:**
- `d = raw − zero`; if `d > 2048` then `d −= 4096`; if `d < −2048` then `d += 4096`; angle = `signeEncodeur × d × 360/4096` (`zero.cpp:45-52`).
- Single-turn absolute: every joint travels less than 360°, so no unwrapping or turn counter. The angle is known at power-up without homing.
- ±180° is ambiguous, so jog refuses targets beyond ±178° (`ZONE_MORTE_DEG`).
- The zero is stored in NVS (survives power cycles and reflashes). It is taken as the average of 20 reads, refused if the spread is more than 6 counts.

**Follow-ups:**
- What if a joint needed ±200°?
- Why must the zero be retaken after a magnet is moved?

**Traps:** Using `raw − zero` without folding (a 4095 → 0 crossing gives a 360° jump). Claiming the AS5600 counts turns.

## Q-FW-17
- level: intermediate
- topic: dual encoders
- type: design-choice

**Question:** Why have both a motor encoder and a joint encoder? Which one do you trust for what?

**Expected answer:**
- The motor encoder (16384 counts per turn upstream of a 36–88:1 drivetrain) is very fine and smooth. It is what the driver servoes on. But it can't see backlash, belt slip, or a counter reset at power-up.
- The joint encoder (AS5600) is absolute at power-up and sees the true output, but it is coarse (0.088°) and has 0.7–0.9° residual error.
- Use:
  - trajectories are driven in motor space;
  - **final position, limits and safety follow the joint encoder** (arrival correction in `bouge`, slow integral in stream mode);
  - coherence between the two detects slip or a lost counter (3.5° at rest).

**Follow-ups:**
- How do you separate backlash from encoder error? (Two-direction sweep: mean = encoder error, difference = backlash.)
- What's the risk of correcting from an inaccurate joint encoder?

**Traps:** "The motor encoder is enough because it's closed loop." It cannot see anything after the gearbox.

## Q-FW-18
- level: intermediate
- topic: trapezoid profile
- type: whiteboard

**Question:** Derive the duration of a `bouge` and the speed that makes an axis take exactly T seconds. Apply it to J2 from 0 to 30°.

**Expected answer:**
- Ramp at acc 2: 20000/254 = 78.7 rpm/s = a = 1.312 turns/s²; v = 60 rpm = 1 turn/s.
- If d ≥ v²/a: T = d/v + v/a. Otherwise T = 2√(d/a).
- Inverse: v² − aTv + ad = 0, so v = (a/2)(T − √(T² − 4d/a)) (`mouvement.cpp:35-48`).
- J2, 30°: d = 30/360 × 88.33 = 7.36 turns; T = 7.36 + 0.76 = **8.12 s**. Measured 9.3 s, which adds settling pauses and one correction pass.
- All axes get the longest T, so they arrive together; the PC sends the same `t=` to both boards.

**Follow-ups:**
- Why is the speed rounded up to whole rpm? (The board only takes integer rpm; rounding up keeps T ≤ the target.)
- What would an S-curve profile change?

**Traps:** Forgetting the ramp (T = d/v), or mixing joint degrees and motor turns.

## Q-FW-19
- level: intermediate
- topic: completion detection
- type: debugging

**Question:** Your jog started reporting "the axis is blocked" on J2 although it moved fine. What happened?

**Expected answer:**
- The firmware waited for the board's second `F4H` reply (code 2 = complete). J2's board stopped sending it on 18 Nov (CanRSP on, cause unknown; Ma and Hold Ma had just been changed).
- Fix: don't rely on the optional message. Poll `31H` every 50 ms:
  - done = within 200 counts of the target **and** moved ≤ 20 counts since the last poll;
  - end stop = no progress for 1.5 s before the target.
- The joint-side check applies only for steps larger than 2 × 2.5° of backlash.
- The other false alarms: J1 backlash after a reversal; J4 friction (servo board).

**Follow-ups:**
- What's 200 counts in joint degrees? (≈ 0.12° on J1, 0.05° on J2.)
- What does the manual's `95H` position-reached threshold say about completion messages?

**Traps:** Re-flashing or replacing the board without first checking whether the firmware depended on an optional reply.

## Q-FW-20
- level: intermediate
- topic: limits
- type: design-choice

**Question:** How are joint limits defined and enforced? Can a script disable them?

**Expected answer:**
- Two levels:
  - **compiled ceilings** in `config.h`: J1 ±180, J2 ±95, J3 ±130 (CAD first contact minus 5°);
  - **learned limits** taught by jog, stored in NVS 5° inside the position shown. In force: J1 −97.48/+106.09, J2 −94.49/+94.58, J3 −121.56/+117.87.
- `bouge` and `flux` refuse targets outside the learned limits and stop if a joint goes more than 2° past them.
- Jog only respects the ceiling, because it is used to teach the limits.
- `limites <axe> <min> <max>` can only set values inside the ceiling with min < 0 < max.
- No command disables a check; scripts can only send targets.

**Follow-ups:**
- What happens to the limits if the zero is wrong? (They shift by the same amount physically: J2's zero was 25° off on 24 Nov.)
- How would you make limits robust to a wrong zero?

**Traps:** Saying the PC checks are the safety. They are extra layers; the firmware is the authority.

## Q-FW-21
- level: intermediate
- topic: current
- type: design-choice

**Question:** Why doesn't the firmware set the motor current? And what is `courant J1` then?

**Expected answer:**
- Project rule: current is a hardware-protection setting (motor rating, heating, board max), set in each board's menu by the person at the arm. A firmware bug or a script can't over-drive a motor, and the value survives reflashes.
- In SR_vFOC the current is self-adaptive up to the ceiling `Ma`; `Hold Ma` has no effect.
- Values: J1 1600 mA (factory), J2 raised to 5200 mA (board max), J3 3200 mA.
- `courant J1` (`main.cpp:293-311`) is a temporary experiment hook added on 24 Nov: `83H` with "don't save", bounded 800–3000 mA, J1 only, reverts at the next 24 V cycle. 3000 mA did not change the J1 oscillation.
- Acknowledge this as a deliberate, documented exception to the rule.

**Follow-ups:**
- What is the J1 NEMA17's rated current? (Not documented in the repo: read the label.)
- What does raising current trade off? (Heat, resonance, not stiffness of the belt.)

**Traps:** Claiming the firmware never touches current at all.

## Q-FW-22
- level: intermediate
- topic: microstepping
- type: concept

**Question:** What is microstepping, and does it matter when you command a closed-loop driver in encoder counts?

**Expected answer:**
- Open loop: sin/cos phase currents subdivide each 1.8° full step (16 microsteps = 3200 per turn). It smooths motion but loses steps if the load torque exceeds pull-out torque.
- With `F4H`/`F5H` the unit is encoder counts (16384 per turn), independent of microstep. But the **speed field is calibrated at 16 microsteps**, hence `vitesseEnvoyee()` scaling by subdivision/16 (never validated).
- **(M)** 64 microsteps made J3 lag 5°. Sending `84H` made J1–J3 drift 2–3°, so the arm must be supported. Back at 16.
- `subdivisionDe[]` is not read back at boot: after an ESP32 reset with a board at 64, the firmware would assume 16.

**Follow-ups:**
- Why did a microstep change make the arm drift?
- How would you read the current subdivision from the board?

**Traps:** Saying more microsteps means more precision in this setup; positions are set by the 14-bit encoder.

## Q-FW-23
- level: intermediate
- topic: stream protocol
- type: concept

**Question:** Describe stream mode end to end: what the PC sends, what the board does with it, and what comes back.

**Expected answer:**
- `flux` enters, after the same checks as `bouge` plus: joint still, inside limits, first setpoint within 2°.
- PC sends `c <t_ms> <j1> <j2> <j3>` every 20 ms, even at rest.
- Board side:
  - 24-entry ring buffer;
  - clock offset by min-filter;
  - plays 100 ms late with linear interpolation;
  - each 20 ms cycle reads `31H` and the encoders, computes speed and target, sends `F5H` with acc 236.
- Board sends `T;` at 25 Hz (angles, buffer margin, max cycle time) and `D;` every cycle (diagnostic).
- Exit: `stop`, or any anomaly. Moving axes get `F7H`; everything stays held; a final `REP` line gives the reason and counters.

**Follow-ups:**
- Why must the PC send setpoints even when the arm is still? (The 400 ms silence watchdog.)
- What happens to a duplicate timestamp? (Ignored.)

**Traps:** Saying the board executes each setpoint immediately. It deliberately plays them 100 ms late.

## Q-FW-24
- level: deep
- topic: clock synchronisation
- type: whiteboard

**Question:** How do you align the PC clock with the ESP32 clock without a sync protocol? Why the minimum?

**Expected answer:**
- For each setpoint: `ecart = local_ms − pc_ms` = true offset + one-way delay (≥ 0, variable).
- The smallest value seen is the best offset estimate: the fastest message had the least delay.
- Code: `decalage = min(decalage + 0.002, ecart)` (`flux.cpp:159`). The +0.002 ms per message (≈ 0.1 ms/s at 50 Hz ≈ 100 ppm) lets the estimate follow crystal drift upward. A sudden rise in delay is ignored; a faster message lowers it immediately.
- Playback time `t = now − decalage − 100 ms`; the 100 ms covers delay jitter, like a jitter buffer.
- Measured: PC period 20.0 ms, p99 20.6 ms; 80/100/120 ms delays gave the same line quality; 80 ms gave a few late setpoints.

**Follow-ups:**
- What if the drift went the other way (the ESP32 clock faster)? (The `min` handles it; offsets decrease freely.)
- How would you detect the buffer running dry? (`retards` counter, `T;` buffer margin.)

**Traps:** Averaging the offsets: the average includes the jitter and biases late.

## Q-FW-25
- level: deep
- topic: tracking law
- type: whiteboard

**Question:** Derive the stream-mode control law. Why aim 60 ms ahead instead of at the current setpoint?

**Expected answer:**
- `F5H` runs a trapezoid to a target and stops there. Sending each new point as the target gives accelerate–brake–wait: stop-and-go.
- So the target is r(t + 60 ms) + δ, always ahead, and the **speed** is controlled:
  - v = (r(t+20) − r(t))/0.02 + K_s (r(t) + δ − θ_mot), with K_s = 6 /s;
  - δ = entry offset + c, with c += K_c (r − θ_enc) Δt, K_c = 2 /s, 0.1° dead band, cap 12°.
- Conversion: rpm = |v| × R / 6.
- Slew limit ±3 rpm per cycle (150 rpm/s), cap 60 rpm.
- Board ramp acc 236 (1000 rpm/s): smoothness comes from the setpoints.
- If the target is behind the motor, v = 0.
- If the setpoint is still and the motor within 20 counts, no order is sent.
- Example: J1 at 5°/s with 0.05° motor lag gives 5.3°/s = 32 rpm.

**Follow-ups:**
- What does the integral on the encoder compensate? (Backlash and ratio error.) Why the dead band? (0.088° quantisation, to avoid hunting.)
- What is the closed-loop time constant of the middle loop? (1/K_s ≈ 167 ms.)

**Traps:** Calling it a "PID on the encoder". The fast part runs on the motor counter; the encoder only drives a slow integral.

## Q-FW-26
- level: deep
- topic: J1 oscillation
- type: debugging

**Question:** In stream mode J1 visibly hesitates when the arm is stretched out. Walk me through your investigation.

**Expected answer:**
- **(M)** 6.5–7 Hz, present at 3–6.5°/s, fading by 7.5°/s. The frequency does not depend on speed; the amplitude is proportional to it. Absent with the arm vertical. The same in every firmware version that day.
- Instrumentation: a per-cycle `D;` line at 50 Hz (motor counts, encoder, remaining distance, speed sent, correction, failures, read time). The motor oscillates too, at about half the joint amplitude (0.033–0.065° vs 0.062–0.125°).
- Ruled out: PC cadence (20.0 ms, p99 20.6), board cycle (11 ms), playback delay, rpm rounding, current 1600 → 3000 mA (no change). Belt, pulleys and friction checked by hand.
- Interpretation: arm inertia on drivetrain compliance, f = (1/2π)√(k/J). The ESP32 loop (≈ 1 Hz) is not the oscillator, but it reacts (speed sent oscillates 15–21 rpm).
- Next, one change per flash, two runs each, differences under 15 % ignored:
  - J1 gain to 0 or 3, correction gain to 0;
  - `FLUX_ACCELERATION` to 0;
  - 42D internal gains via `96H`;
  - last resort: avoid or filter the band.

**Follow-ups:**
- How would you confirm resonance rather than stick-slip?
- Why might the gearbox be where the 1.7° of backlash is?

**Traps:** "I'd just lower the gains" without data. Claiming it is fixed.

## Q-FW-27
- level: deep
- topic: J2 at 150 rpm
- type: debugging

**Question:** J2 drops during a 45° step at 150 rpm in a loaded pose, but small steps at 60 rpm are fine. What could cause it and what did you do?

**Expected answer:**
- **(M)** Seen 18 Nov after Claude added a faster jog speed for steps over 5°; small steps at 60 rpm passed. Response: everything capped at 60 rpm, which is why J2 is the slowest axis (≈ 4°/s). Cause not established.
- Hypotheses to check:
  - available torque falls with speed (back-EMF at 24 V limits current rise), while the gravity torque plus acceleration torque is highest in that pose;
  - the board saturates at its 5200 mA ceiling;
  - stall or deviation protection releasing the shaft (state not documented);
  - a board brown-out or reset (the unexplained ≈ 46° counter jumps, ≈ one 45° step of motor turns, also happened that day).
- How to test: arm lightly loaded, read the board current and position error (`39H`), log `EVT` board reappearances, step up in speed.

**Follow-ups:**
- Why can't closed loop "lose steps" in the open-loop sense, and what does it do instead?
- What does 46° of joint correspond to in motor turns on J2? (≈ 11.2 turns.)

**Traps:** Asserting one cause as fact. Proposing to raise the speed without a test plan.

## Q-FW-28
- level: deep
- topic: J2 slip
- type: debugging

**Question:** During the encoder sweep J2 dropped 9.6° between two steps, with the motor counter unchanged. Why didn't the firmware flag it, and what would you change?

**Expected answer:**
- Motor counter unchanged ⇒ slip between motor and joint (belt tooth, pulley on its shaft, gearbox).
- Not flagged because:
  - the at-rest coherence check runs only every 500 ms when no command is running, and its reference is **retaken after every command**;
  - `bouge`'s arrival correction would silently pull the joint back if the error is below 5° + 10 % of the travel.
- What changed: the sweep script now stops on such an event; Jibs inspected belt and pulleys (nothing found); it is treated as a one-off unless it recurs.
- Improvements:
  - flag any arrival correction larger than backlash + encoder error as an event;
  - run coherence during moves (compare motor vs encoder deltas over a window);
  - log the correction size.

**Follow-ups:**
- What threshold would you pick and why? (It must exceed J2's ≈ 3° gravity step.)
- How would you tell slip from encoder error?

**Traps:** "The closed-loop driver prevents slip." It only controls the motor shaft.

## Q-FW-29
- level: deep
- topic: absolute vs relative
- type: debugging

**Question:** After you released J1–J3, moved the arm by hand and re-held, `bouge` worked but stream mode drifted J2 by −12°. Explain.

**Expected answer:**
- **(M)** Six stream attempts drifted J2, each stopped by the board's safeties ("diverge 12°", "5° error"). The motor held perfectly between attempts; `bouge` over ±84° worked just before.
- Hypothesis (unproven): stream mode is the only mode using absolute `F5H`; jog and `bouge` use relative `F4H`. After a hand move with the motor disabled, the board's internal absolute reference may not match the `31H` counter the firmware reads, so `F5H` targets are offset by the hand move.
- Workaround: cycle the 24 V (arm supported) before stream mode.
- Possible fix: re-reference at `tiens`. Test safely on J1 (no gravity).

**Follow-ups:**
- Why did the safeties catch it, and which one would have caught it first?
- How would you design the experiment to prove the hypothesis?

**Traps:** Saying "F5 is broken". The point is two internal references in a black-box driver.

## Q-FW-30
- level: deep
- topic: reset behaviour
- type: debugging

**Question:** A flash under power moved J2 from −15.6° to +2.7°, even though the firmware never sends a motor order at boot. How can that happen?

**Expected answer:**
- The firmware sends nothing at boot, but the hardware does something during reset: GPIO4 (CAN TX) is pulled low. The SN65HVD230 has no dominant timeout, so the bus is held **dominant** continuously. The boards see continuous errors; how they react is unknown (they could disable or re-init).
- DTR/RTS toggling on port open also resets the board, which is why opening the port is itself an event.
- Mitigations:
  - rule: flash with 24 V and 12 V off, arm laid down or supported (exception only on Jibs's explicit request, per flash);
  - R9 = 10 kΩ pull-up on CAN TX on the carrier board;
  - test: hold EN and measure CANH − CANL.
- `microstep` (`84H`) also moved the arm by 2–3°.

**Follow-ups:**
- Which ESP32 pins are unsafe for a CAN TX line at boot?
- Why is flashing with power off safe, and what new risk does it create? (The arm falls, so it must be supported.)

**Traps:** "It's impossible, my code doesn't send anything." The physical layer acts before your code runs.

## Q-FW-31
- level: deep
- topic: no brake
- type: concept

**Question:** Why do J2 and J3 fall when power is cut, and what does the firmware do on an e-stop?

**Expected answer:**
- Planetary gearboxes (10:1, 50:1) plus belts are backdrivable: the gravity torque reflected through the drivetrain exceeds the unpowered motor's detent torque. No brake and no worm gear.
- On e-stop the firmware sees boards disappear:
  - event, `diagOk = false`;
  - CAN TX queue purged (`msgs_to_tx > 2`);
  - bus-off recovered.
- When power returns the boards lock wherever the arm fell, the `31H` counters restart, the coherence reference is invalidated, and the self-test reruns once all three are present.
- **(I)** Never tested deliberately.

**Follow-ups:**
- What hardware would you add? (Spring-applied brake on J2, or a worm gear; counterbalance spring.)
- What could the firmware do before a planned power-off? (A rest pose; not implemented.)

**Traps:** Claiming the firmware "catches" the arm.

## Q-FW-32
- level: deep
- topic: I2C robustness
- type: design-choice

**Question:** The encoder cables are up to 1.5 m. How did you make I2C reliable, and what's missing?

**Expected answer:**
- 100 kHz instead of 400 kHz.
- 2.2–2.7 kΩ pull-ups per channel on the mux side.
- SDA twisted with GND, SCL twisted with 3.3 V.
- Wire timeout 50 ms.
- Failure counters; 3 retries per read in moves; stream mode rejects reading jumps over 3°.
- **(M)** 0 failures in 324 + 134 + 2160 reads.
- Missing: I2C bus-clear (9 SCL pulses), mux reset (RESET not wired to a GPIO), AS5600 CONF tuning (filters/hysteresis left at defaults). A 50 ms timeout would blow a 20 ms stream cycle.
- Each read does mux write + STATUS + RAW + AGC: about 15 bytes, ≈ 1.5–2 ms at 100 kHz.

**Follow-ups:**
- How would you halve the I2C time per cycle?
- Why are long I2C lines a problem at all? (Bus capacitance slows rising edges; I2C is meant for on-board use.)

**Traps:** Proposing 1 MHz on 1.5 m cables.

## Q-FW-33
- level: deep
- topic: telemetry cost
- type: numbers

**Question:** You print a 115-byte diagnostic line every 20 ms at 115200 baud. Is that free?

**Expected answer:**
- 115200 baud 8N1 ≈ 11.5 kB/s, so 115 B ≈ 10 ms of wire time. Per 40 ms: 2 × 115 + ≈ 45 B ≈ 24 ms, about 60 % of the uplink.
- Arduino-ESP32 2.0.17 has **no TX ring buffer by default** (128-byte hardware FIFO only), so `println` blocks once the FIFO is full.
- `cycleMax` is computed *before* printing (`flux.cpp:264`), so the reported 11 ms understates the loop time.
- Fixes: `Serial.setTxBufferSize()`, a higher baud rate, binary telemetry, or `FLUX_DIAGNOSTIC = false` (on the to-do list).

**Follow-ups:**
- How would you measure the true loop time?
- How would you check whether the PC's setpoints ever wait because of this?

**Traps:** Assuming `Serial.print` is non-blocking.

## Q-FW-34
- level: deep
- topic: CAN error handling
- type: concept

**Question:** What do TEC and REC mean, and why is the warning threshold 95?

**Expected answer:**
- Transmit and receive error counters. Each error raises them; good frames lower them.
- States: error-active below 128; error-passive from 128 (passive error flags); bus-off when TEC exceeds 255 (the node disconnects until 128 × 11 recessive bits are seen).
- 96 is the "error warning" level. `DIAG_ERREURS_CAN_MAX = 95` warns just below it (`autodiag.cpp:137-138`).
- Firmware: `canEntretenir()` recovers from bus-off, restarts a stopped controller, and purges the TX queue when nobody ACKs (drivers unpowered).
- Typical cause here: boards unpowered recently (no ACK, TEC rises).

**Follow-ups:**
- Why purge old frames before power returns?
- What would continuous bit errors from a stuck-dominant bus do to every node?

**Traps:** Saying bus-off is permanent, or that the receive counter can cause bus-off.

## Q-FW-35
- level: deep
- topic: arrival correction tolerance
- type: design-choice

**Question:** Why does the arrival correction tolerate 5° plus 10 % of the travel? Isn't that huge?

**Expected answer:**
- History: on 18 Nov a 95° move of J3 left 7.12° between motor and encoder and the demo stopped. Cause: J3's ratio was set to the measured 37.8 instead of the design 36, plus encoder error.
- 10 % of travel was added so long moves wouldn't stop on a systematic ratio or encoder error. With the design ratios, corrections fell to 1.2–2.6°.
- Trade-off: a generous tolerance hides moderate slips (see the 9.6° J2 slip). The right value is backlash + measured encoder error + margin, e.g. J1 1.7 + 0.7 + margin.
- After the planned encoder correction table this can be tightened.

**Follow-ups:**
- What would you set it to now, per axis?
- How would you distinguish "ratio error" from "slip" automatically?

**Traps:** Defending it as optimal. It was a pragmatic fix, to be revisited.

## Q-FW-36
- level: deep
- topic: bring-up order
- type: behavioral

**Question:** How did you bring the electronics up for the first time? Why in that order?

**Expected answer:**
- 01 CAN **read-only**: bus alive, IDs, version 1.0.9, calibrated, mode, current; found the duplicate-ID saturation and that `40H` replies with 7 bytes.
- 02 one motor, one turn, 30 rpm: `F4H` works; boards lock at 24 V; J3's reading is inverted.
- 03 encoders read-only, 24 V off: mux 0x70, channels 5/6/7, all "too far", 0 failures in 324.
- 04 motor + encoder per axis: ID ↔ axis ↔ channel mapping, first ratios, encoder signs, physical directions.
- 05 absolute `F5H`: same scale as orders; only J3's reading inverted.
- Principle: read before write, one bus at a time, one motor at a time, relative before absolute, so each step proves one assumption with minimal risk. Then the self-test was the first module of the real firmware.
- Along the way: CAN first wired on "D0/D1" (rejected), then on RX0/TX0 (the USB pins); a first ESP32 whose USB dropped after 5 s.

**Follow-ups:**
- Which result surprised you most?
- What would you do differently?

**Traps:** "I wrote the full firmware and debugged it on the arm."

## Q-FW-37
- level: deep
- topic: ratios
- type: behavioral

**Question:** Tell me about a time a measurement misled you.

**Expected answer:**
- Gear ratios were first measured with the AS5600 over small moves: 37.2 / 87.2 / 37.8 (one count ≈ 1–3 % over 28°, magnets too far).
- With J3 = 37.8, the demo stopped on a 95° move: 7.12° disagreement. The encoder saw 102° for 95° commanded; the apparent ratio was 34.8–35.6 over large moves vs 37.8 near zero.
- The design ratio from tooth counts, 10 × 72/20 = 36 (assembly guide, Jibs's memory), cut the error to 2.4°.
- The 24 Nov sweep confirmed 36.06 (J3) and 36.22 (J1).
- Lesson: prefer exact-by-construction values; characterise a sensor before using it to measure something else; measure over a long baseline.
- Same story for J2's pulley: the assembly guide said 42 teeth (ratio 70), the arm has 53 (88.33).

**Follow-ups:**
- How would you design the ratio measurement now?
- Why didn't the encoder error average out?

**Traps:** Blaming only the sensor; the method (short baseline) was the issue.

## Q-FW-38
- level: deep
- topic: architecture evolution
- type: design-choice

**Question:** If you had to merge both boards onto one ESP32 and go to 200 Hz, what would you change in this firmware?

**Expected answer:**
- Move to ESP-IDF (or keep Arduino but create tasks):
  - a control task pinned to a core, triggered by `esp_timer` or `vTaskDelayUntil`;
  - separate CAN, I2C and servo-UART tasks feeding a shared snapshot;
  - a safety task above them; a task watchdog.
- Pipeline CAN: send `31H` to all three IDs back to back, or use the MKS periodic report (`01H`); drop ack waits.
- I2C: read only RAW ANGLE each cycle, check STATUS/AGC at a lower rate, 400 kHz if the cables allow, add bus recovery.
- Serial: binary framing (COBS + CRC) at 921600, as the research note suggested; TX buffer.
- Keep: the config table, the holding rule, limits on the board, the same command semantics.
- Pin the PlatformIO platform version.

**Follow-ups:**
- What is the budget at 200 Hz (5 ms) for three CAN round trips?
- How do you keep "any character aborts a move" with a binary protocol? (An explicit STOP frame plus a heartbeat timeout.)

**Traps:** Rewriting everything; the safety semantics should be preserved, not redesigned.

## Q-FW-39
- level: deep
- topic: what is not verified
- type: behavioral

**Question:** What would you not claim about this firmware yet?

**Expected answer:**
- No absolute accuracy: encoders have 0.7–0.9° residual error, J1/J2 magnets are too close, the correction table is not done, and the kinematics have never been checked externally.
- J1 oscillation not fixed. J2's 150 rpm drop, 9.6° slip and 46° counter jumps unexplained.
- E-stop behaviour, the response to a deliberate power cut, and the stall-protection state of the boards: untested or undocumented.
- The at-rest coherence check has never been tested on a real slip.
- Microstep speed scaling never validated; stream-after-manual-move only worked around.
- Way to say it: what's measured, how, and the next test for each.

**Follow-ups:**
- Which of these would you fix first, and why?
- How would you test the e-stop safely?

**Traps:** Overselling ("it's accurate to 0.1°" quotes arrival error against its own encoder, not true position).

---

# Questions — Wrist: ST3215 serial bus servos and the servo board firmware (J4–J6)

## Q-SRV-01
- level: basic
- topic: bus servo basics
- type: concept

**Question:** What is a "smart" serial bus servo, and how is it different from a hobby RC servo?

**Expected answer:**
- Motor + gearbox + driver + **12-bit magnetic encoder on the output** (4096 steps/turn) + a microcontroller running a **position PID loop** and a speed/acceleration profile.
- Commanded over an **addressed half-duplex serial bus** (one data wire, daisy-chained), by reading and writing a **register table**; it **reports back** position, speed, load, voltage, temperature, error flags.
- A hobby servo takes a 1–2 ms pulse at 50 Hz, uses a potentiometer, covers ~180°, gives no feedback, and needs one signal wire per servo.

**Follow-ups:**
- What does the master gain from the feedback in your firmware? (stall detection, friction correction, `diag`, stream-mode tracking)
- What does it *not* tell you? (backlash of the printed parts after the output shaft)

**Traps:** saying the ST3215 is "a stepper" or that it is commanded by PWM; claiming the encoder sees the joint itself.

## Q-SRV-02
- level: basic
- topic: IDs and mapping
- type: numbers

**Question:** Which servo ID drives which joint, and why are they not in order?

**Expected answer:**
- J4 = ID 4 (forearm roll), **J5 = ID 6** (wrist pitch), **J6 = ID 5** (tool roll) (`firmware_servos/include/config.h:30-34`).
- The IDs were already assigned (4, 5, 6) when first scanned; who set them is not documented. Rather than rewrite IDs in EEPROM, a table maps axis → ID.
- The first table had 5 and 6 swapped; Jibs found it by jogging on 18 Nov and the config was corrected.

**Follow-ups:**
- How would you re-ID a servo safely on a shared bus? (one servo connected at a time, unlock reg 55, write reg 5, relock, PING the new ID)
- What else had to be redone after the swap was found? (zeros/limits taught under the wrong name)

**Traps:** inventing a reason like "ID 5 was broken"; not knowing that mapping must be verified physically.

## Q-SRV-03
- level: basic
- topic: resolution
- type: numbers

**Question:** What is the angular resolution of the wrist servos, and how many steps is one degree?

**Expected answer:**
- 12-bit absolute magnetic encoder: 4096 steps per turn → **0.0879° per step**, **11.378 steps per degree**.
- Present position masked to 12 bits (`sts.cpp:98`).
- Telemetry quantisation at the PC: 0.088° at 25 readings/s, which is why a frozen reading at low speed is not a stop.

**Follow-ups:**
- Resolution vs accuracy: what accuracy does the ST3215 have? (not documented)
- At 1°/s, how long does one step take? (≈ 88 ms)

**Traps:** confusing resolution with accuracy or repeatability; quoting 360/4095 without comment.

## Q-SRV-04
- level: basic
- topic: physical layer
- type: concept

**Question:** Describe the physical link between the Waveshare board's ESP32 and the servos.

**Expected answer:**
- UART2 on **GPIO18 = RX, GPIO19 = TX**, **1 000 000 baud 8N1** (`config.h:8-10`) → 10 µs per byte.
- The board merges TX/RX onto **one half-duplex data wire**; the firmware has **no direction GPIO**, so switching is automatic in hardware; bring-up observed **no echo** of the requests.
- 3-wire daisy chain (12 V, GND, DATA): board → J4 → J5 → J6.

**Follow-ups:**
- Why does the driver still filter an echo? (robustness: identical frame skipped, `sts.cpp:56-57`)
- Why `bus.flush()` after writing? (wait until the request has left before listening)

**Traps:** describing it as RS-485 or as full duplex; claiming to know the exact direction circuit (it is not documented in the repo).

## Q-SRV-05
- level: basic
- topic: holding rule
- type: design-choice

**Question:** What happens to the wrist when the servo board boots?

**Expected answer:**
- ST3215s **start free** (torque off). The firmware holds them at boot (`TENIR_AU_DEMARRAGE`, `config.h:42`), then runs `diag`, then waits: nothing moves without an order.
- `tenir()`: read position → write goal = current position at slow speed (200 steps/s, acc 20) → torque on → wait 300 ms → accept if torque on and moved ≤ 12 steps (≈ 1°) (`mouvement.cpp:10-32`).
- Tested on all three and after a reboot: none moved a step.

**Follow-ups:**
- Why write the goal before enabling torque? (a stale RAM goal could make it jump)
- Why does the main board not need this? (Makerbase drivers lock by themselves at power-up)

**Traps:** "the servos hold because the firmware sends torque on" without the goal-first detail.

## Q-SRV-06
- level: basic
- topic: command set
- type: concept

**Question:** What commands does the servo board accept, and which ones exist only on this board?

**Expected answer:**
- Shared with the main board: `qui`, `diag`, `etat`, `tiens [axe]`, `libre <axe>`, `zeros`, `zero [axe [val]]`, `limites [axe min max]`, `jog`/`pas`/`va`/`limite min|max`/`fin`, `bouge a b c [t=S]`, `duree a b c`, `flux` / `c t a b c` / `stop`.
- Servo-only: `centre <axe>` (recentre) and `kp` / `kp <axe> <0..254>`.
- Replies are parsable: `DIAG;…`, `ETAT;…`, and one final `REP;ok;…` / `REP;refus;…` per motion.

**Follow-ups:**
- Why keep the same command set on both boards? (the PC tools choose the board by axis and treat both alike; the same module was meant to move to the main ESP32)
- What stops a `bouge` in progress? (any character on the serial port)

**Traps:** listing `courant` or `microstep` (main board only).

## Q-SRV-07
- level: basic
- topic: actuator choice
- type: design-choice

**Question:** Why servos at the wrist and steppers at the shoulder, elbow and base?

**Expected answer:**
- Mass at the end of the arm costs torque everywhere upstream: 1 kg at ~0.44 m from J2 (L1 200 + L2 236.5 mm) = ~4.3 N·m at the shoulder.
- ST3215: ~55 g, motor + gearbox + driver + absolute encoder, one daisy-chained cable, 26 CHF; 2.9 N·m stall is enough for a light tool at 100.7 mm (0.5 kg → 0.49 N·m). Continuous wrist payload ~0.5–0.8 kg (design notes).
- J1–J3 need tens of N·m: steppers with 10:1 / 50:1 gearboxes and belts (36.25 / 88.33 / 36), salvaged hardware, closed-loop MKS drivers.

**Follow-ups:**
- Upgrade path for more payload? (STS3250 drop-in on J5, or a 2:1 stage)
- What do you lose with servos? (tunable only through registers, one-turn range with a seam, limited torque)

**Traps:** "servos are more precise than steppers" without nuance.

## Q-SRV-08
- level: intermediate
- topic: packet format
- type: whiteboard

**Question:** Write the packet format of the Feetech STS protocol and derive the checksum. Compute the frame that moves servo ID 6 to raw 2048 at 400 steps/s with acceleration 20, as your firmware sends it.

**Expected answer:**
- `FF FF ID LEN INSTR P1..Pn CHK`, `LEN = n + 2`, `CHK = ~(ID + LEN + INSTR + ΣP) & 0xFF`, little-endian.
- Firmware writes 7 bytes at reg 41: acc, posL, posH, timeL, timeH, speedL, speedH.
- Params `29 14 00 08 00 00 90 01`; LEN 0x0A; INSTR 03; sum = 0xE9; CHK = 0x16.
- Frame `FF FF 06 0A 03 29 14 00 08 00 00 90 01 16`, 14 bytes = 140 µs at 1 Mbit/s.

**Follow-ups:**
- What does the reply look like? (`FF FF 06 02 ERR CHK`, 6 bytes)
- What errors does this checksum miss? (compensating errors in the sum; it is not a CRC)

**Traps:** including `FF FF` in the sum; big-endian position; forgetting the two goal-time bytes.

## Q-SRV-09
- level: intermediate
- topic: control table
- type: concept

**Question:** Explain the EEPROM / RAM split of the servo's register table, with the registers your firmware uses.

**Expected answer:**
- EEPROM (persistent, behind lock reg 55): ID 5, baud 6, return delay 7, response level 8, angle limits 9–12, Kp/Kd/Ki 21/22/23, offset 31, mode 33.
- RAM (volatile): torque 40, acceleration 41, goal position 42–43, goal time 44–45, goal speed 46–47, lock 55, feedback 56–66 (position, speed, load, voltage, temperature, moving).
- Used: 21 (`kp`), 31 (read after `centre`), 33 (diag), 40 (0/1/128), 41–47 (one write), 55, 56–66 (reads).

**Follow-ups:**
- Why must the hot path only touch RAM? (EEPROM wear)
- Which EEPROM writes does your firmware ever do? (`kp`, `centre` only, both re-read)

**Traps:** saying zeros are stored in the servo (they are in ESP32 NVS; only the centring offset is in the servo).

## Q-SRV-10
- level: intermediate
- topic: own driver
- type: design-choice

**Question:** Why did you write your own 180-line driver (`sts.cpp`) instead of using the Feetech/Waveshare library?

**Expected answer:**
- The repo does not state it explicitly; visible reasons: a **provably read-only** bring-up program, full control of **timeouts, retries and echo handling** on an undocumented half-duplex circuit, no dependency, small enough to audit, meant to move unchanged to the main ESP32.
- It reuses the SDK's register layout (`WritePosEx` = 7 bytes at 41), so behaviour matches the reference.
- Cost: quirks found by hand (load sign bit 10).

**Follow-ups:**
- What would you take from the library if you had to? (SYNC READ/WRITE helpers)
- How did you test the driver without risk? (bring-up 06: PING + READ only)

**Traps:** claiming the library "didn't work" or inventing a measured reason.

## Q-SRV-11
- level: intermediate
- topic: sign conventions in registers
- type: debugging

**Question:** During bring-up the load register read 1088 on a servo that was barely loaded. What was going on?

**Expected answer:**
- Load is **sign-magnitude with the sign in bit 10**, magnitude 0…1000 (0.1 % of max torque). 1088 = 1024 + 64 → **−6.4 %**.
- The bring-up code decoded it with bit 15 (`bringup/06_servos_lecture/src/main.cpp:132`); fixed in `sts.cpp:100-103`.
- Other fields differ: speed bit 15, offset bit 11.

**Follow-ups:**
- How would you have caught it earlier? (push the horn by hand in both directions and watch the raw value)
- Why sign-magnitude rather than two's complement? (vendor choice; you must read the table)

**Traps:** "a sensor glitch"; assuming two's complement for all registers.

## Q-SRV-12
- level: intermediate
- topic: angle mapping
- type: whiteboard

**Question:** Write the conversion between joint angle and raw servo position used by the firmware, and compute the raw goal for J5 = +30°.

**Expected answer:**
- θ = s · (raw − zero) · 360/4096; raw = zero + round(s · θ · 4096/360) (`memoire.cpp:44-56`).
- Refused if raw ∉ [20, 4075]; no wrap-around.
- J5: zero 2048, s = +1 → 2048 + 341 = **2389**.

**Follow-ups:**
- What range does zero 2048 give? (±178.2°)
- Where is the zero stored? (ESP32 NVS, namespace `servos6dof`)

**Traps:** adding modulo-4096 wrap (the servo does not cross the seam in position mode).

## Q-SRV-13
- level: intermediate
- topic: seam and recentring
- type: debugging

**Question:** The wrist pitch could only bend about 30° in one direction, though nothing touched mechanically. Why, and what did you do?

**Expected answer:**
- In position mode the ST3215 does not cross 4095 → 0. J5's zero was raw **360**: reachable negative range = (360 − 20) × 0.0879 = **29.9°**.
- Fix: `centre J5` writes 128 to reg 40; the servo computes an offset (reg 31) so the current position reads 2048; the seam moves half a turn away → ±178°.
- Done 24 Nov on J5 (servo released first, wrist held by hand), then J6, J4; offsets −1333 / −1602 / +1695; survives a 12 V cut.

**Follow-ups:**
- Why was this blocked on 18 Nov? (permanent write into the servo, stopped twice by the permission system)
- What must be redone after `centre`? (zero; `centre` stores a provisional zero automatically)

**Traps:** blaming the mechanics or the limits; saying `zero J5 2048` alone restores it.

## Q-SRV-14
- level: intermediate
- topic: transaction timing
- type: numbers

**Question:** How long does one stream-mode cycle take on the servo bus, and does the bus limit your 50 Hz rate?

**Expected answer:**
- Per axis: READ 8 B + reply 12 B + WRITE 14 B + ack 6 B = 40 B = **400 µs** + turn-arounds.
- Three axes: 120 B ≈ **1.2 ms**; measured board cycle **2 ms** for a 20 ms period → not the bottleneck.
- The hidden cost is the timeout: 8 ms × 2 tries per failed read.

**Follow-ups:**
- What dominates on the PC side? (115200 baud: setpoint ~2.6 ms; diagnostic lines ~115 B/cycle ≈ 10 ms)
- What would SYNC WRITE + SYNC READ save? (roughly 1.2 → 0.8 ms and fewer turn-arounds)

**Traps:** forgetting the ack packets; computing with 8 bits per byte instead of 10.

## Q-SRV-15
- level: intermediate
- topic: SYNC WRITE
- type: design-choice

**Question:** Why don't you use SYNC WRITE to command the three servos at once?

**Expected answer:**
- SYNC WRITE (0x83, broadcast) gets **no reply**, so no per-servo acknowledgement; the firmware's safety counts failed writes (5 in a row = stop, `config.h:129`).
- At 50 Hz, three individual writes ~400 µs apart are negligible versus 20 ms; bus load is 2 ms out of 20.
- SYNC READ support on these servos was an open question in the design.

**Follow-ups:**
- When would you switch? (higher rate, or on the merged ESP32 where cycle time is shared)
- How would you keep fault detection with SYNC WRITE? (check each servo's position reply every cycle)

**Traps:** saying the servos don't support SYNC WRITE (they do per the protocol).

## Q-SRV-16
- level: intermediate
- topic: move timing
- type: whiteboard

**Question:** Derive the duration of a point-to-point move with the servo's trapezoidal profile, and the cruise speed that makes it last a given time T.

**Expected answer:**
- Distance p, cruise v, acceleration a: if p < v²/a (triangle) T = 2√(p/a), else T = p/v + v/a (`mouvement.cpp:254-259`).
- Inverse: v² − aT·v + a·p = 0 → v = (a/2)(T − √(T² − 4p/a)), smaller root; fallback √(pa) if T too short; clamp 20…400 (`mouvement.cpp:262-267`).
- Example: 30° = 341 steps, a = 2000, v = 400 → 0.853 + 0.2 = **1.05 s**; to last 4.4 s: v ≈ **79 steps/s**.

**Follow-ups:**
- Where does a = 2000 steps/s² come from? (acc code 20 × ~100 steps/s² per unit, third-party table, not confirmed)
- How do both boards arrive together? (dry run `duree`, common `t=`; measured skew 0.05–0.25 s)

**Traps:** taking the larger root; claiming the acceleration unit was measured.

## Q-SRV-17
- level: intermediate
- topic: friction at arrival
- type: debugging

**Question:** In the jog, J4 kept reporting "the axis forced" (blocked) on small steps, but nothing was in the way. What was it and how did you fix it?

**Expected answer:**
- Friction: the servo stops **7–10 steps (0.6–0.9°) short** with 6–9 % load; the old rule "arrived within 8 steps" called it a stall.
- New logic: finished = stopped (±3 steps for 400 ms); if residual > 3 steps, shift goal by the residual (max 3 passes); stall only if > 34 steps (≈ 3°) (`mouvement.cpp:117-141`, `config.h:79-90`).
- After: ±1 to ±45° steps on J4 all accepted, measured to 0.1°.

**Follow-ups:**
- Why does a P-controlled servo stop short? (torque ∝ error falls below static friction; dead zone)
- What alternative inside the servo? (Ki register 23, or higher Kp)

**Traps:** "the encoder is inaccurate"; raising the tolerance until the error disappears.

## Q-SRV-18
- level: intermediate
- topic: zeros storage
- type: design-choice

**Question:** Where do the wrist zeros and limits live, and why there?

**Expected answer:**
- ESP32 NVS via `Preferences`, namespace `servos6dof`, keys `zeroJx` (raw uint16), `minJx`/`maxJx` (float degrees relative to the zero) (`memoire.cpp:11-25`). Survive power-off and normal flashing.
- Keeps calibration in the firmware's control, readable/settable by command, backed up in the guide; avoids servo EEPROM writes per re-zero.
- Hybrid: the servo offset (reg 31) is used once by `centre` to move the seam; so zero 2048 depends on that offset.

**Follow-ups:**
- What breaks if a servo is replaced? (offset and Kp missing; zero 2048 would be wrong)
- Could you also use the servo's angle limits 9–12? (yes, as defence in depth; the October design planned it)

**Traps:** saying the zero is in the servo; saying NVS is erased by every upload.

## Q-SRV-19
- level: intermediate
- topic: EEPROM wear
- type: concept

**Question:** What is the EEPROM wear risk with these servos, and how does the firmware avoid it?

**Expected answer:**
- EEPROM/flash cells endure a finite number of writes (order 10⁴–10⁶; the ST3215 figure is not documented). Writing one at 50 Hz would wear it out quickly.
- All hot-path registers (goal, speed, acc, torque) are in RAM. EEPROM writes happen only on explicit `kp` and `centre`, with unlock/relock (reg 55) and a re-read.
- ESP32 side uses NVS, which wear-levels.

**Follow-ups:**
- What is the lock register for? (prevents accidental EEPROM writes)
- Does the relock result get checked? (no, `sts.cpp:178`; the caller re-reads Kp)

**Traps:** claiming the zero is rewritten in the servo on each `zero` command.

## Q-SRV-20
- level: intermediate
- topic: limits
- type: concept

**Question:** How many layers of angle limits protect the wrist, and what are their values?

**Expected answer:**
- Raw range guard 20…4075 (`config.h:60-61`).
- Ceilings (*plafonds*) in `config.h`: J4 180°, **J5 93°** (CAD first contact −99/+98 minus 5°), J6 180°.
- Learned limits in NVS, taught 5° back from the shown position; enforced by `bouge`/`flux`; during motion, > 2° beyond a limit stops all axes. In force: J4 ±180, J5 −90.36/+91.86, J6 ±180 (real reach ±178°).

**Follow-ups:**
- Why does the jog only know the ceilings? (it is used to teach the limits)
- Are the J5 limits trustworthy today? (learned on 18 Nov with zero 1216; zero re-taken since, limits not re-checked)

**Traps:** saying J5's ceiling is still 170; forgetting the 2° tolerance in motion.

## Q-SRV-21
- level: intermediate
- topic: signs
- type: behavioral

**Question:** Tell me about the J4 direction confusion on 24 November.

**Expected answer:**
- Two sign layers: firmware sign in `config.h` (physical direction) and model sign `SIGNES` in `tools/cinematique.py` (3D view, IK).
- J4's sign went back and forth three times (firmware −1 in `cd026ea`, back to +1 in `283461b`, model to −1); changing one or the other "fixed" different symptoms.
- Final: firmware +1, model −1, confirmed by Jibs on 25 Nov with `j4_plus45` / `j4_moins45`. Lesson: one documented convention, one motion test, then freeze. A comment in `cinematique.py` is still stale.

**Follow-ups:**
- How do you define "positive" for a roll joint unambiguously? (right-hand rule about an axis pointing towards the tool, with a picture)
- What about J6? (−1 on trial)

**Traps:** blaming someone else; pretending it was all clear from the start.

## Q-SRV-22
- level: intermediate
- topic: stream mode protocol
- type: concept

**Question:** Describe stream mode (*mode flux*) as seen by the servo board.

**Expected answer:**
- `flux` → checks (diag OK, no jog, zero/limits defined, servos held, inside limits) → `REP;ok;…`.
- PC sends `c <t_ms> <j4> <j5> <j6>` every 20 ms with its own timestamps; board buffers 24 setpoints, replays with **100 ms delay**, interpolates linearly; sends `T;…` every 2 cycles and `D;…` diagnostics each cycle.
- Per setpoint checks: limits, raw range, first setpoint within 2° of position, speed < 1.25·vmax + 0.5 (≈ 44°/s).
- Stops: error > 5°, outside limits + 2°, 400 ms silence, 5 failures, any other line. Exit = freeze, servos held.

**Follow-ups:**
- Why timestamp with the planned cycle time on the PC? (a late PC cycle would make two setpoints look too fast)
- Why 100 ms? (80 ms: 6–7 late out of 6100; 100 ms: 0)

**Traps:** saying the servo board computes the trajectory.

## Q-SRV-23
- level: intermediate
- topic: half-duplex debugging
- type: debugging

**Question:** At bring-up of the merged version, no servo answers the main ESP32 through the Bus Servo Adapter (A). What do you check, in order?

**Expected answer:**
- 12 V present on the adapter VIN and the servos (diag error text: "12 V, câble du bus, ID").
- Jumper on **A** (UART), not B (USB).
- **TX→TX, RX→RX** per Waveshare naming; if nothing answers, swap them first (`WIRING.md:388-389`).
- Firmware pins: `config.h` still says GPIO18/19; the carrier board uses **GPIO17 TX / 16 RX** (`A_FAIRE.md:39`); baud 1 Mbit/s; common GND.
- Scan IDs 0–20 with a read-only PING program (like bringup 06); check for echo.

**Follow-ups:**
- What if you see your own frames echoed? (the driver ignores identical frames; check direction circuit)
- Why are GPIO16/17 OK here? (WROOM DevKit; on WROVER they are PSRAM)

**Traps:** jumping to "the servos are dead"; crossing TX/RX by reflex.

## Q-SRV-24
- level: intermediate
- topic: timeouts
- type: debugging

**Question:** In stream mode one servo stops answering. What happens, cycle by cycle?

**Expected answer:**
- `stsLireMouvement` fails: `lire()` tries twice with 8 ms timeouts → ~16 ms lost; the axis is skipped (no write; the servo continues towards its last nearby goal).
- `echecs` increments per failure; reset only by a complete cycle; at 5 → stop "servo muet", freeze the others, `REP;refus;…;ARRET`.
- Cycles may overrun 20 ms; the scheduler resyncs if more than 4 periods late (`flux.cpp:150`).

**Follow-ups:**
- Why would that be a problem on the merged board? (shared cycle with 11 ms of CAN/I2C; shorten the timeout, no retry in-cycle)
- What does the silent servo itself do? (holds its last goal if still powered)

**Traps:** "the firmware releases the servo" (never; holding rule).

## Q-SRV-25
- level: intermediate
- topic: E-stop behaviour
- type: debugging

**Question:** Someone presses the E-stop and releases it. What state is the wrist in afterwards?

**Expected answer:**
- The E-stop cuts the servos' 12 V (switched rail); in the target wiring the ESP32 stays powered. Today the Waveshare board's own supply arrangement is not documented in detail.
- When 12 V returns, ST3215s come back **free** (torque off). The firmware only holds at boot or on `tiens`; it does not detect the power return. `diag` shows "LIBRE" as a warning; `bouge`/`flux` refuse "servo libre", but the wrist hangs limp.
- Never tested on purpose (`GUIDE_UTILISATION.md:343`). Improvement: detect torque off on a responding servo and re-apply the holding rule.

**Follow-ups:**
- Is a limp wrist dangerous? (low mass, but a tool could drop or swing; J2/J3 drop is the bigger risk)
- What about a stream in progress? (tracking error > 5° or silence → stop)

**Traps:** claiming the servos keep torque without power, or that the firmware re-holds automatically.

## Q-SRV-26
- level: intermediate
- topic: error byte
- type: concept

**Question:** What protection does the ST3215 have, and does your firmware see it?

**Expected answer:**
- Overload (> ~80 % stall for 2 s), over-current, over/under-voltage, over-temperature (70 °C) → torque cut or limited; reported in the status byte of every reply.
- Firmware: checked in `diag` (error byte ≠ 0 = error; voltage outside 10–12.8 V; ≥ 65 °C error, ≥ 55 °C warning).
- Not checked in stream mode (`stsLireMouvement` discards it): a trip shows up as tracking error > 5°.

**Follow-ups:**
- How would you add it cheaply? (return the error byte from the same 6-byte read and stop on it)
- Exact bit map? (not documented in the repo)

**Traps:** inventing bit definitions as facts.

## Q-SRV-27
- level: intermediate
- topic: two-board architecture
- type: design-choice

**Question:** Why does the arm have two microcontroller boards today, and what does it cost you?

**Expected answer:**
- The Bus Servo Adapter (A) for the main ESP32 had not arrived; the Waveshare "Servo Driver with ESP32" was available, so the wrist got its own board (factory firmware backed up first).
- Costs: two USB ports (by-id names, `qui` check), two clocks, synchronisation through the PC (dry run + common duration; arrival skew 0.05–0.25 s; in stream, shared PC timestamps), stops relayed by the PC, duplicated `flux.cpp`/`config.h` + simulator.
- Benefit: bring-up was not blocked; the servo code was written to move across unchanged.

**Follow-ups:**
- Which failure mode worried you most? (one board stopping while the other continues until the PC relays `stop`)
- Is the PC a single point of failure? (each board stops after 400 ms of silence and holds)

**Traps:** presenting two boards as the intended final design.

## Q-SRV-28
- level: intermediate
- topic: arrival accuracy
- type: numbers

**Question:** How accurately do the wrist joints reach a target in point-to-point moves?

**Expected answer:**
- 18 Nov first test, on servo 6 (today's J5; it was called "J6" before the ID swap was found): asked +5 / −5 / +1 / −1°, measured 4.92 / −4.92 / 0.79 / −0.97°; about 0.2° (dead zone) before the arrival correction (`FIRMWARE_PLAN.md:478`).
- After correction on J4: steps ±1 to ±45° measured to 0.1°.
- Six-axis series: largest final error 0.17–0.26° (servo encoder reading).
- Caveat: measured by the servo's own encoder, not by an external reference; printed coupling backlash after the output is invisible.

**Follow-ups:**
- How would you measure true joint accuracy? (external: dial gauge, camera, IMU on the tool)
- How do you get tool accuracy from that? (kinematic model, not verified on the arm yet)

**Traps:** quoting these as tool-tip accuracy.
## Q-SRV-29
- level: deep
- topic: clock alignment
- type: whiteboard

**Question:** How does the board align its clock with the PC's timestamps? Why a minimum?

**Expected answer:**
- For each setpoint: ecart = local arrival time − PC stamp. decalage = min(decalage + 0.002, ecart) (`flux.cpp:136-137`).
- Transport delay is always ≥ its minimum, so the minimum of (offset + delay) is the best estimate of offset + minimum latency; jittered late arrivals do not pull it.
- +0.002 ms per setpoint = 0.1 ms/s upward creep to follow clock drift (and recover if a too-small value was seen).
- Playback time t = now − decalage − 100 ms.

**Follow-ups:**
- What is the inter-board skew? (difference of the two boards' estimates; a few ms, not measured)
- What if the ESP32 crystal drifts faster than 0.1 ms/s? (the estimate lags; buffer margin absorbs it)

**Traps:** averaging the offsets (jitter biases the mean); claiming NTP-like round-trip measurement.

## Q-SRV-30
- level: deep
- topic: tracking law
- type: whiteboard

**Question:** Write the tracking law the servo board runs each 20 ms cycle in stream mode and explain each term.

**Expected answer:**
- v = (r(t+20ms) − r(t))/dt + 6·(r + c − θ) [deg/s]: feedforward + P on velocity.
- Goal sent = r(t+60 ms) + c ("carrot" ahead, so the servo cruises instead of braking on each point); speed = |v|·11.378 steps/s, slew-limited ±40 steps/s per cycle, clamp 0…400, floor 20; acceleration 0 (max).
- c: slow integral at rest only (2/s, band 0.15°, clamp ±3°) to beat friction.
- At rest within 1 step: send nothing (no chatter). Target behind the joint: speed to the minimum.

**Follow-ups:**
- Why acceleration 0 here but 20 in `bouge`? (smoothness comes from the setpoints; a ramp would brake before every intermediate goal)
- Is anything odd about c? (not reset when motion resumes; bounded by 3°)

**Traps:** describing it as "send the setpoint as the goal position".

## Q-SRV-31
- level: deep
- topic: stick-slip theory
- type: whiteboard

**Question:** Model why a P-controlled position servo moves in jerks at low speed, and predict the effect of doubling Kp.

**Expected answer:**
- Torque Kp·e vs static friction τs; setpoint moving at ω: stuck until Kp·e = τs → e_break = τs/Kp, t_stick = τs/(Kp·ω); then kinetic friction < static → overshoot → stick again: limit cycle, worst at low ω.
- Doubling Kp halves jump size and stick time.
- Order of magnitude here: friction stop ≈ 8 steps ≈ 0.7° (J4) → at 3°/s ≈ 0.23 s, matching the observed 0.2–0.4° jerks every 0.1–0.4 s.
- Upper bound: too much Kp → hunting at rest (quantisation, backlash, delay).

**Follow-ups:**
- Why not just add Ki? (integral windup through stick phases; also hunting)
- Where would D help? (damping the overshoot after break-away)

**Traps:** calling it "backlash"; claiming J5/J6 friction was measured.

## Q-SRV-32
- level: deep
- topic: Kp tuning
- type: behavioral

**Question:** Walk me through how you fixed the stop-and-go of the wrist servos.

**Expected answer:**
- Symptom: Jibs saw hesitation; telemetry showed J5/J6 advancing by 0.2–0.4° jerks at 1–5°/s.
- First: an outer-loop anti stick-slip (target pushed 0.44°, then 0.88°): RMS error /3, but with the corrected metric, stops went **8 → 36 → 49–69** on J5. Neutralised.
- Metric fix: "real stop" = frozen ≥ 80 ms while setpoint > 3°/s (the old one counted the 0.088° quantisation).
- Kp sweep via new `kp` command: 16 worse; 32→48→64→96 stops J5 14/5/6/4, J6 26/10/3/0; 96 buzzed J5 at rest → **J5 64, J6 96**, J4 32. Result 0–6 / 0–3 stops, no 80 ms stop in 5826 cycles.
- Rules: one change per flash, two passes per setting, < 15 % = noise.

**Follow-ups:**
- Why is the Kp not in the repo, and why is that a risk? (stored in the servo; a replacement servo comes back at 32)
- What would you do differently? (fix the metric first; look at the actuator's own loop before adding an outer patch)

**Traps:** presenting the anti stick-slip as a success; hiding the wrong metric.

## Q-SRV-33
- level: deep
- topic: metric design
- type: debugging

**Question:** Your stop counter says J2 and J3 stop dozens of times per pass at half speed. Do you believe it?

**Expected answer:**
- Check the sensor resolution vs speed: at low speed a reading stays the same for several samples just because the joint has not crossed one LSB. 0.088° at 25 Hz on servos: at 1°/s one step takes 88 ms.
- Only count a stop when frozen ≥ 80 ms **and** setpoint speed > 3°/s (≥ 2–3 steps missed).
- This exact error invalidated an evening of conclusions on J2/J3 on 24 Nov; they turned out to be at the noise floor.

**Follow-ups:**
- How would you choose the threshold for the AS5600-equipped joints? (same reasoning with their LSB at the joint and the sample rate)
- How do you validate a metric? (compare with what the operator sees; recompute old runs)

**Traps:** trusting the number because it is computed by a script.

## Q-SRV-34
- level: deep
- topic: merged design
- type: design-choice

**Question:** Design the merged firmware with the servos on the main ESP32.

**Expected answer:**
- Hardware: adapter (A), jumper A, GPIO17→TX / GPIO16→RX (not crossed), 12 V switched + 1000 µF, GND to star, terminal X3 on the carrier board.
- Firmware: reuse `sts.cpp` with new pins; one 6-axis table (type CAN stepper / STS servo); one `c t j1..j6`, one clock offset, one buffer, one stop decision for 6 axes.
- Budget: CAN + I2C ~11 ms + servos ~1–2 ms in a 20 ms cycle; bound the servo timeout (~2 ms, no in-cycle retry) or make the UART non-blocking / a separate FreeRTOS task; optionally SYNC WRITE.
- Add: re-hold servos after a 12 V return; per-servo settings (Kp, offset) checked against config at `diag`.

**Follow-ups:**
- Which core for what? (control on one core, serial parsing and telemetry on the other)
- How do you migrate safely? (bring-up read-only first, then one axis jog, then `bouge`, then stream; keep the old board as fallback)

**Traps:** keeping the 8 ms × 2 blocking reads in a shared loop without comment.

## Q-SRV-35
- level: deep
- topic: persistence contradiction
- type: behavioral

**Question:** Your sources disagreed on whether the servo's recentring survives a power cut. How did you resolve it?

**Expected answer:**
- Research note (translated datasheet): "not saved at power-off"; `sts.h` comment: offset written in reg 31; guide: "unknown".
- Treated as unknown and risky: first use on one servo (J5) with torque released and the wrist held by hand, readback of position and offset; then J6 and J4.
- Then tested: cut the 12 V, servos still read 0° wrist straight → survives (`A_FAIRE.md:79`). Some docs still say "unknown" (to clean up).

**Follow-ups:**
- What would you do if it had not survived? (re-centre at each boot, or store the zero with wrap-safe logic in the ESP32 and choose servo mounting so the seam is out of range)
- Why was the command blocked on 18 Nov? (permanent write to a device; permission system)

**Traps:** claiming the datasheet was right or that it was known from the start.

## Q-SRV-36
- level: deep
- topic: acceleration unit
- type: debugging

**Question:** The board's predicted duration for a servo move doesn't match the stopwatch. What could be wrong?

**Expected answer:**
- The acceleration unit (≈ 100 steps/s² per unit) is from a third-party table, **not measured**; the internal profile shape and whether speed is a hard cap are unconfirmed.
- The arrival correction passes and the "stopped for 400 ms" criterion add time not in the model.
- Measure: command steps of known size at several acc codes, log position vs time (the `D;` line gives speed read from the servo), fit a and v.

**Follow-ups:**
- Why does it barely matter today? (the main board's slower axes set the common duration)
- How does it matter in stream mode? (it doesn't: acceleration 0 there)

**Traps:** stating 8.7°/s² per unit as a verified spec.

---

# Questions — PC software: tools, web app, stream mode and testing

## Q-SW-01
- level: basic
- topic: architecture
- type: concept

**Question:** Draw the software architecture of your arm. What runs where, and how do the parts talk?

**Expected answer:**
- Browser (React + TypeScript + three.js via react-three-fiber) talks JSON over a WebSocket `/ws` to a Python server (FastAPI + uvicorn) on `127.0.0.1:8770`.
- The server's `Pilote` thread owns two USB serial links at 115200 baud: ESP32 main board (`firmware/`, J1-J3 over CAN, AS5600 encoders over I2C) and Waveshare servo board (`firmware_servos/`, J4-J6 ST3215 on the servo bus).
- In simulation the same pilot talks to `faux_bras.py`, which speaks the same serial protocol.
- Command-line tools (`tools/bras.py`, `jog.py`, `commande.py`) use the same ports and protocol in blocking mode.
- Cascade: PC plans and streams setpoints at 50 Hz; boards buffer, interpolate and run the tracking law; motor drivers run their own position/current loops.

**Follow-ups:**
- Why is the browser only a client? (all checks on server and boards; UI can reload without affecting motion)
- Where would you put the boundary if you merged the two boards?

**Traps:** Saying the browser sends motor commands, or that the PC closes the position loop. The PC is open-loop on the plan; the loops are on the boards.

## Q-SW-02
- level: basic
- topic: coordination
- type: design-choice

**Question:** Why is the PC the coordinator rather than one of the microcontrollers?

**Expected answer:**
- Two independent controllers with no link between them; the PC is the only device connected to both (two USB ports: CH340 for the main ESP32, CP2102 for the Waveshare).
- The PC must synchronise them, stop one when the other fails, and hold the kinematic model and CAD meshes the ESP32s don't have.
- Planned future: servos on the main ESP32 via a "Bus Servo Adapter (A)" (`LLM_HANDOFF_firmware/CLAUDE.md:45`), one port.
- Stream mode timestamps make the two-board design acceptable: both boards replay the same PC timestamps with the same delay.

**Follow-ups:**
- What do you lose by having the PC in the chain? (soft real time, USB latency, a second failure point)
- What stays on the boards no matter what? (limits, stops, holding rule)

**Traps:** Claiming the PC is needed because the ESP32 is too slow for 50 Hz: the boards run their own 50 Hz loop with CAN and I2C.

## Q-SW-03
- level: basic
- topic: serial protocol
- type: concept

**Question:** Describe the serial protocol between the PC and the boards.

**Expected answer:**
- ASCII, one line per message, 115200 baud. Replies tagged `QUI;`, `DIAG;`, `ETAT;`, `LIMITE;`, `REP;ok|refus;angles;detail`, `EVT;`; multi-line replies end with `...;fin`.
- Blocking commands: `bouge a b c t=S`, `duree a b c` (check only), `jog`, `pas`, `etat`, `diag`, `limites`, `zero`...; any character during a motion stops it.
- Stream: `flux` -> `REP;ok;...;flux actif, retard 100 ms`; then `c <t_ms> a1 a2 a3` every 20 ms; board sends `T;t;m1;m2;m3;tampon_ms;cycle_ms` every 40 ms and optionally `D;...` per cycle; `stop` ends it; any other line also ends it (`firmware/include/flux.h:4-18`).

**Follow-ups:**
- Why text and not binary? (readable in a terminal and in logs; 32 bytes x 50 Hz = 14 % of the link)
- What happens to a `c` line received outside stream mode? (ignored, `firmware/src/main.cpp:357-358`)

**Traps:** Forgetting that a stray character is itself a stop command; that matters for the "one program per port" rule.

## Q-SW-04
- level: basic
- topic: tools
- type: concept

**Question:** What do `bras.py`, `jog.py` and `commande.py` each do?

**Expected answer:**
- `bras.py`: six-axis blocking moves (`bouge`), saved poses (`poses/poses.json`), sequences (`joue FICHIER [--verifie]`), self-test, logging to `logs/bras_*.log`.
- `jog.py`: one axis with the arrow keys; step sizes 0.2/1/5/15/45°; `m`/`M` set limits, `z` sets the zero (confirmation), `q` quits with the axis held, `L` releases one axis (confirmation).
- `commande.py`: sends one raw line to `principal` or `servos` and prints the reply; no check, the firmware decides.

**Follow-ups:**
- Why does `jog.py` read keys with `os.read` instead of `input()`? (arrow = 3-byte escape sequence; buffered stdin hid bytes; bug found at bring-up)
- Why must `jog.py` be closed before running `bras.py`?

**Traps:** Saying `jog.py` enforces limits: it only respects the firmware ceilings because it is the tool used to learn limits.

## Q-SW-05
- level: basic
- topic: web stack
- type: concept

**Question:** Which front-end stack did you use, and how is the 3D arm built?

**Expected answer:**
- React 18, TypeScript 5.6 strict, Vite 5, three.js 0.170, @react-three/fiber 8, @react-three/drei 9 (`webapp/interface/package.json`).
- Seven STL meshes exported from Fusion (`webapp/modele/maillages/`), declared in `apparence.json`, loaded with `STLLoader`.
- The kinematic chain (origins, axes, signs) comes from the server (`/api/modele`), built from `tools/cinematique.py`; each joint is a nested `<group>` rotated about its axis (`Scene.tsx:69-81`).
- Server units mm with Z up; three.js metres with Y up: group rotated −π/2 about X and scaled 0.001 (`Scene.tsx:287`).
- White arm = measured, blue ghost = target, orange = travelled path, dashed blue = planned path.

**Follow-ups:**
- Why is the same chain used for drawing, kinematics and collisions? ("what is checked is what is drawn")
- Is `dist/` committed? Why? (yes, so a user without Node can run the app)

**Traps:** Inventing a URDF or ROS; there is none.

## Q-SW-06
- level: basic
- topic: simulator
- type: concept

**Question:** What does `faux_bras.py` simulate, and why is it important?

**Expected answer:**
- Each board behind the same serial protocol (`qui`, `diag`, `etat`, `limites`, `flux`, `c`, `stop`), same interface as the real link (`ecrire`, `lire`, `fermer`).
- Motor with speed cap, trapezoidal ramp and speed quantisation; optional backlash, encoder error, noise, 12-bit quantisation.
- The stream-mode tracking law, same names and constants as the firmware (`faux_bras.py:95-209`); time advanced in 2 ms sub-steps.
- Uses: run the app without hardware (default mode), develop the tracking law before flashing it, run every integration test.

**Follow-ups:**
- Name a bug the simulator caught before hardware. (wall-clock timestamps turned a 12 ms PC hiccup into an "overspeed" stop)
- What can it not reproduce? (inertia, compliance, friction curves: the J1 oscillation)

**Traps:** Calling it a physics simulation. It is a kinematic/protocol simulator with a simple motor model.

## Q-SW-07
- level: basic
- topic: ports
- type: concept

**Question:** Why the rule "one program per serial port", and how do you check it?

**Expected answer:**
- Linux does not lock ttys: pyserial without `exclusive=True` lets a second process open the port; both then steal each other's bytes.
- The firmware treats stray input as an order: any character stops a `bouge`; any non-`c` line ends a stream.
- Happened on 2026-11-24: `libre J4` via `commande.py` while the web app streamed ended the servo board's stream; web app lost its link; nothing moved.
- Check with `fuser /dev/ttyUSB0 /dev/ttyUSB1` (lists PIDs holding them); click "Déconnecter" in the web app first.

**Follow-ups:**
- How would you enforce it in code? (`serial.Serial(..., exclusive=True)` or a lock file)
- Why `/dev/serial/by-id/...` names? (ttyUSB0/1 swap with plug order; plus `qui` identity check)

**Traps:** Saying the OS refuses the second open; the error message in `bras.py` suggests so, but on Linux it does not.

## Q-SW-08
- level: basic
- topic: stream mode
- type: numbers

**Question:** Give the key timing numbers of stream mode.

**Expected answer:**
- PC setpoint period 20 ms (50 Hz), even at rest (heartbeat).
- Board playback delay 100 ms (120 originally; 80 tried, a few late setpoints; 80/100/120 gave the same line quality).
- Motor target look-ahead 60 ms; board cycle 20 ms; `T;` lines every 40 ms (25 Hz).
- PC silence stop 400 ms; tracking-error stop 5°; overspeed refusal 1.25 x vmax; integral cap 12°.
- Measured: PC period p50 20.0 ms, p99 20.3-20.6 ms; board cycle 11 ms (main), 2 ms (servos).

**Follow-ups:**
- What sets the 400 ms? (long enough to ignore PC hiccups, short enough that a dead PC stops the arm quickly)
- What does the UI's "tampon" number show?

**Traps:** Mixing the 25 Hz UI push and the 25 Hz `T;` line rate with the 50 Hz setpoint rate.

## Q-SW-09
- level: basic
- topic: safety
- type: concept

**Question:** Where are the safety limits enforced, and what does the PC add?

**Expected answer:**
- Firmware: learned joint limits on every target; in stream mode overspeed, 5° setpoint/encoder error, 12° motor/encoder divergence, encoder jumps > 3°, 5 failed reads, 400 ms PC silence, self-test required before `flux`; on exit motors stopped and held.
- PC (web app): tightest of board limit, model range and CAD ceiling (J2 ±95°, J3 ±130°, J5 −94/+93°); 60 mm minimum height of elbow, wrist, flange; mesh collision with 10 mm margin.
- `bras.py`: model-independent worst-case height bound (100 mm), limits checked by the boards through `duree`.
- No script can disable firmware limits; the operator with the e-stop stays in the loop.

**Follow-ups:**
- Why not trust the PC with limits? (generated code, OS, USB: too many ways to be wrong)
- Is the STOP button an emergency stop? (no: WebSocket -> thread pool -> lock -> USB)

**Traps:** Calling the collision check a safety guarantee: it ignores cables, tools, objects, and the model is unverified.

## Q-SW-10
- level: basic
- topic: sequences
- type: concept

**Question:** What does a `.seq` file look like, and how do the CLI and the web app play it differently?

**Expected answer:**
- One instruction per line, `#` comments: `pose NOM [t=S]`, `angles J1..J6 [t=S]` with `=` for unchanged, `attends S`, `allure F` (F times slower, 1..20), `repete N ... fin` (nestable); web app adds `ligne X Y Z [v=MM_S]` (straight tool line, orientation kept).
- `bras.py`: checks everything first (syntax, height, limits via the boards), then stops at every pose.
- Web app: steps blended without stopping, corners rounded; only `attends` stops on the point; preview before playing.
- Errors report the line number; every repo sequence is tested to plan within limits.

**Follow-ups:**
- Why does `demo_lignes.seq` not run in `bras.py`? (`ligne` unknown there)
- What's confusing about `allure`? (in `.seq` it slows down by F; in the web app it is a speed fraction 0.05-1)

**Traps:** Saying the CLI blends steps.

## Q-SW-11
- level: intermediate
- topic: bras.py synchronisation
- type: design-choice

**Question:** In `bras.py`, how do you make steppers and servos start and finish together without a shared clock?

**Expected answer:**
- Ask each board `duree a b c`: it checks the order without moving and returns its minimum duration from its own speed and ramp limits.
- PC takes the maximum (times the sequence `allure`, or `t=S` if longer) and sends `bouge ... t=D` to both (`bras.py:343-370`).
- If any board refuses the check, nothing moves.
- During the move, poll both for `REP;`; if one returns `REP;refus`, send a stop character to the other (`bras.py:378-381`).
- Ctrl+C stops both; axes stay held.

**Follow-ups:**
- What is the residual skew? (time between two writes + USB latency; profile shapes inside D differ per board)
- Why does it stop at every pose, and how does the web app avoid it?

**Traps:** Claiming the tool paths are synchronised: only start and end times are common, intermediate shapes are not.

## Q-SW-12
- level: intermediate
- topic: server concurrency
- type: concept

**Question:** Explain the threading/async model of the web server.

**Expected answer:**
- Main thread: uvicorn asyncio loop; one `ws()` coroutine per browser with a push task (25 Hz) and a receive loop (`app.py:164-206`).
- Each order runs in the thread pool via `asyncio.to_thread(traiter, m)` so planning (about 1-2 s) never blocks the event loop.
- `Pilote` is a daemon thread at 50 Hz with absolute scheduling (`prochain += DT`), re-anchoring after >5 periods late (`pilote.py:656-679`).
- One reader thread per real port feeding a `queue.Queue` (`liaison.py:29-45`); the simulator has no thread, it catches up lazily.
- One `RLock` protects all pilot state; re-entrant because locked methods call `note()` etc.

**Follow-ups:**
- Why is planning done outside the lock, and how is the race handled? (copy state, plan, then re-check `q_ref` unchanged: optimistic concurrency, `pilote.py:359`)
- What does the GIL do to your 50 Hz loop?

**Traps:** Saying asyncio runs the control loop; it does not, it is a plain thread.

## Q-SW-13
- level: intermediate
- topic: timestamps
- type: design-choice

**Question:** Your setpoints are timestamped. With which time, and why?

**Expected answer:**
- With the planned cycle time `t_cycle − t0` (multiples of 20 ms), not wall-clock time (`pilote.py:722-726`).
- If the PC is late then catches up, two lines leave 8 ms apart but stay stamped 20 ms apart, so the board sees a regular trajectory.
- With wall-clock stamps, the board would compute speed over 8 ms: 2.5x too fast -> overspeed refusal -> stop. Seen in simulation before the fix.
- General principle: carry the sample time in the message; the receiver reconstructs on its own clock; jitter only consumes buffer margin.

**Follow-ups:**
- What would happen if the PC skipped a cycle entirely? (gap of 40 ms between stamps; interpolation bridges it if within the buffer margin)
- How does this compare with RTP in audio streaming?

**Traps:** Saying timestamps are for logging only.

## Q-SW-14
- level: intermediate
- topic: clock sync
- type: whiteboard

**Question:** Derive the clock-offset estimator used by the boards and explain the +0.002 ms term.

**Expected answer:**
- Arrival: $t^{local}_{rx} = t^{PC}_k + \theta + d_k$, transit $d_k \ge d_{min}$.
- $t_{rx} - t_k = \theta + d_k$; its minimum over samples is $\theta + d_{min}$: least-delayed packet = best estimate (NTP-like minimum filter).
- Update: $\theta \leftarrow \min(\theta + 0.002, t_{rx} - t_k)$ (`firmware/src/flux.cpp:156-160`).
- The creep (+0.1 ms/s at 50 Hz = 100 ppm) lets the estimate follow a board clock running faster than the PC; slower drift is followed immediately by the min.
- Replay at `now − θ − 100 ms`: effective delay = 100 ms + $d_{min}$; slow packets eat margin instead of shifting playback.

**Follow-ups:**
- How are the two boards synchronised with each other? (same stamps, same delay; skew = difference of their $d_{min}$)
- What if one packet arrives abnormally early? (cannot be earlier than $d_{min}$ physically; a too-large creep would be the risk)

**Traps:** Using an average of $t_{rx} - t_k$: it would include jitter and drift with load.

## Q-SW-15
- level: intermediate
- topic: buffer margin
- type: whiteboard

**Question:** With a 100 ms playback delay and a 60 ms look-ahead, how late can a setpoint arrive before it affects motion?

**Expected answer:**
- At replay time $t$, the board needs setpoints up to $t + 60$ ms for `avance`; the setpoint stamped $t+60$ normally arrived $100 - 60 = 40$ ms earlier.
- Interpolation needs the setpoint after $t+60$, stamped up to 20 ms later: stalls below about 20 ms are invisible.
- 20-40 ms: the look-ahead target briefly holds (`reference()` returns the last value, `flux.cpp:30-43`).
- About 80 ms: the reference itself holds; counted as "en retard" (`flux.cpp:181`).
- 400 ms: stream stops.
- Real arm: p99 20.3 ms, worst 96.6 ms, 0-2 cycles >30 ms per 2-minute pass, all at trajectory start.

**Follow-ups:**
- Why did 80 ms give "quelques consignes en retard"?
- Why does the 100 ms not hurt stability? (no feedback loop goes through the buffer; plan is open-loop)

**Traps:** Saying any stall under 100 ms is harmless; the look-ahead consumes part of the margin.

## Q-SW-16
- level: intermediate
- topic: latency
- type: numbers

**Question:** Estimate the latency from moving a slider to the motor moving.

**Expected answer:**
- Slider throttle 0-70 ms; WebSocket local < 1 ms.
- Next PC cycle 0-20 ms.
- Pursuit profile + 10-sample moving average: group delay $(N-1)/2 \times 20 = 90$ ms.
- Serial: 32 bytes at 11.5 kB/s = 2.8 ms + USB.
- Board playback 100 ms + $d_{min}$.
- Total about 200-300 ms before motion; measurement back to screen about 100-150 ms (`T;` every 40 ms, 25 Hz push, 50 ms display filter).
- Not measured end to end: computed from the code.

**Follow-ups:**
- Which term would you cut first for a teleoperation use case? (the playback delay, then the moving average)
- Why doesn't latency matter for sequences? (path known in advance)

**Traps:** Quoting a measured number; there is none in the repo.

## Q-SW-17
- level: intermediate
- topic: bandwidth
- type: whiteboard

**Question:** Is 115200 baud enough for stream mode? Compute it.

**Expected answer:**
- 8N1 = 10 bits/byte -> 11 520 bytes/s.
- PC -> board: 50 x ~32 bytes = 1.6 kB/s (14 %).
- Board -> PC: `T;` 25 x ~45 bytes = 1.1 kB/s (10 %); `D;` diagnostic 50 x ~115 bytes = 5.75 kB/s (50 %).
- With diagnostics on, ~60 % of the return direction: fine but not free; hence "set `FLUX_DIAGNOSTIC` back to false" in `A_FAIRE.md`.
- A 120-byte line takes ~10 ms on the wire: a blocking print could also lengthen the board cycle.

**Follow-ups:**
- What would you change for 6 axes on one board at 100 Hz? (higher baud or binary frames)
- Does the USB-UART chip limit this? (the UART rate does; USB is much faster)

**Traps:** Forgetting start/stop bits (dividing by 8).

## Q-SW-18
- level: intermediate
- topic: pilot state machine
- type: concept

**Question:** Walk through the states of the pilot, from connect to active.

**Expected answer:**
- `deconnecte` -> `connexion`: `qui` every 1 s until identities match, then `limites` + `etat`; board limits narrowed by model range and CAD ceilings; 10 s timeout.
- `repos`: boards hold the arm; PC polls `etat` every 0.5 s.
- `activer` -> `activation`: `flux` to both; wait for both `REP;ok` with current angles, which become the first setpoint; 4 s timeout or refusal -> back to `repos`.
- `actif`: setpoint every 20 ms; motion modes `tenue`, `poursuite`, `jog`, `trajectoire`.
- Exits: `desactiver` (only when still), `arret_immediat`, a board leaving the stream, an internal error, a lost link.

**Follow-ups:**
- Why can't entering stream mode cause a jump? (first setpoint = measured position; firmware refuses >2° difference)
- What does the firmware require before accepting `flux`? (self-test OK, zeros and limits, motors held, joint still, `flux.cpp:66-100`)

**Traps:** Forgetting that "Diagnostic" may be needed before "Activer" if the board's self-test flag is not set.

## Q-SW-19
- level: intermediate
- topic: override
- type: whiteboard

**Question:** The speed override can change mid-trajectory. Show it can't violate acceleration limits.

**Expected answer:**
- Path $q(\tau)$, played with $\dot\tau = s$.
- $\dot q = q' s$, $\ddot q = q'' s^2 + q' \dot s$.
- Constant $s \le 1$: velocity scales by $s$, acceleration by $s^2$ -> safe if the plan is safe at $s=1$.
- Ramps: $s$ moves in 0.9 s (`RAMPE_TAUX_S`), so $\dot s \le 1.11$/s; extra term $\le v_{max} \cdot 1.11$: J2 $3.85 \times 1.11 = 4.3$°/s² < 5°/s².
- 0.12 s first-order filter on $s$ keeps $\dot s$ continuous (bounded jerk). Pause/soft stop = ramp $s$ to 0: stops on the path (`pilote.py:780-793`).

**Follow-ups:**
- What about J1 and J3? ($9.4 \times 1.11 = 10.4 < 12$; $9.5 \times 1.11 = 10.6 < 12$)
- Why not just stop each joint independently?

**Traps:** Saying acceleration scales linearly with the override.

## Q-SW-20
- level: intermediate
- topic: smoothing
- type: whiteboard

**Question:** Your planner smooths with two moving averages. Relate $T_1 = 0.8$ s to the acceleration limits, and estimate the corner cut.

**Expected answer:**
- A box filter of length $T_1$ on a constant-speed path makes a linear velocity ramp over $T_1$: $a = v/T_1$.
- J2: 3.85/0.8 = 4.8 < 5°/s²; J1: 9.4/0.8 = 11.75 < 12; J3: 9.5/0.8 = 11.9 < 12 (`reglages.py:42-48`). Consistent by design.
- Second box $T_2 = 0.24$ s makes acceleration ramp: jerk ~ $v/(T_1 T_2)$.
- 90° corner at speed $v$: smoothed point at $vT_1(e_2 - e_1)/8$, magnitude $\approx 0.18\, v T_1$; at 20 mm/s: about 2.8 mm (first-order, joint-space smoothing).
- Where acceleration would still be exceeded, the planner slows the raw path locally and re-smooths (up to 12 iterations).

**Follow-ups:**
- What does smoothing in joint space do to a straight tool line? (small deviation; tests require < 0.2 mm)
- Why is the moving average non-causal not a problem here? (offline plan, padded ends)

**Traps:** Confusing these with the pilot's real-time 10-sample average used for sliders and jogs.

## Q-SW-21
- level: intermediate
- topic: dead-man
- type: design-choice

**Question:** How does hold-to-jog stay safe if the network or the browser fails?

**Expected answer:**
- Browser repeats `jog_art`/`jog_cart` every 100 ms while held, sends release on pointer up/cancel/lost capture (`App.tsx:10-32`).
- Server: no repeat for 0.3 s (`JOG_DELAI_S`) -> brake to the stopping point (`pilote.py:764-769`).
- Release target = $p + v|v|/(2 \cdot 0.8 \cdot a_{max})$: decelerate, never jump.
- Collision test on the braking point of the next cycle so the arm stops before the 10 mm margin.
- Fire-and-forget messages without `id`: no reply queue to back up.

**Follow-ups:**
- Does a closed tab stop a planned sequence? (no; motion continues; defensible but should be stated)
- What would you change for a teach pendant?

**Traps:** Saying the browser sends a single "start" and "stop" message.

## Q-SW-22
- level: intermediate
- topic: testing
- type: concept

**Question:** How do you test this without hardware? What do the tests actually prove?

**Expected answer:**
- 46 tests in `tools/` (parser, height guard, pose file, reply parsing, kinematics round trips, sweep on a simulated arm) and 41 in `webapp/tests/` (planner, sequences, cadence stats, pilot in real time on the simulator, serial link through a pty, collisions vs an independent CAD map). All pass (3.5 s and 57 s, run 2026-12-05).
- Every `.seq` file in the repo must plan within speed and acceleration limits (`test_planif.py:146-154`).
- `test_liaison.py` puts the fake boards behind `pty.openpty()` and connects in "reel" mode: real `PortSerie`, reader thread, line framing.
- They prove internal and CAD consistency, not that the model matches the arm (README says so).

**Follow-ups:**
- What isn't tested? (firmware C++, front end, CLI hardware paths, failure injection, physics)
- How would you make the real-time tests deterministic? (inject a clock into the pilot too; `FauxBras` already accepts one)

**Traps:** Claiming the tests validate the tracking law on the real arm.

## Q-SW-23
- level: intermediate
- topic: logging
- type: concept

**Question:** What does the web app log, and how did you keep it usable?

**Expected answer:**
- `webapp_*.log` (events, serial lines, cadence summaries), `telemetrie_*.csv` (per 20 ms: setpoint, measurement, error of 6 axes), `cycles_*.csv` (period, lock wait, compute, writes, board buffer and cycle), `diag_<carte>_*.csv` (`D;` lines per board cycle).
- Error `ecart` compares the measurement with the setpoint of the *same replay time* (T lines carry it), so the 100 ms delay is not counted as error (`pilote.py:580-584`).
- Over 100 MB per day: reduced by scripts to a few numbers, never read whole.
- `BRAS_JOURNAUX` moves logs off the Drive (sync created `.conflict` copies); tests write to a temp dir (`webapp/tests/__init__.py`).

**Follow-ups:**
- What went wrong once with test logs? (simulation lines in the real telemetry file, 15:37-15:46 on the 24th)
- Why no flush per `D;` line?

**Traps:** Saying the error includes the buffer delay.

## Q-SW-24
- level: intermediate
- topic: debugging
- type: debugging

**Question:** The web app says "Liaison perdue avec la carte servos". What do you check?

**Expected answer:**
- Was another program writing to that port? (`fuser`; the 2026-11-24 incident with `commande.py`)
- Physical: USB cable, CP2102 port name under `/dev/serial/by-id/`, 12 V on the servo board.
- Logs: last lines of `webapp_*.log` before the loss; did the board send `REP;refus;...;ARRET : ...` first (a firmware stop) or did the read thread error (`liaison.py:33-38`)?
- Arm state: the other board received `stop` (`pilote.py:545-556`) and holds; the lost board stops after 400 ms of silence and holds.
- Before reconnecting: self-test, look at the arm, then reconnect and activate.

**Follow-ups:**
- What if the board had reset without dropping USB? (PC would not notice: no `T;` freshness watchdog)
- How would you add that watchdog?

**Traps:** Restarting the stream immediately without checking why it stopped.

## Q-SW-25
- level: intermediate
- topic: debugging
- type: debugging

**Question:** Activation fails with "Activation : pas de reponse des cartes" or "premiere consigne a 2.3 deg de la position". What do you check?

**Expected answer:**
- No answer in 4 s: firmware without the `flux` command (needs version 0.2; `qui` shows "(..., flux)"), board busy in a jog session, wrong port.
- Refusal reasons from `REP;refus`: self-test not OK ("autodiagnostic en erreur : envoyer diag"), zero or limits missing, motor free ("envoyer tiens"), encoder unreadable, joint moving during the 5 readings, outside limits.
- First setpoint > 2° from measurement: the PC's `q_ref` is not the board's current angle; normally impossible since the first setpoint comes from the `REP;ok` angles; check that nothing moved the arm between activation and first cycle (e.g. after `libre` and moving by hand, the 2026-11-24 drift).
- After a hand move of a released axis: power-cycle the 24 V (arm supported), then `diag`, then zero check by eye.

**Follow-ups:**
- Why does stream mode, unlike `bouge`, suffer from hand moves? (absolute F5 orders vs the driver's internal reference; hypothesis)
- Where is the 2° threshold? (`FLUX_ECART_DEPART_DEG`)

**Traps:** Raising the threshold to make the error go away.

## Q-SW-26
- level: intermediate
- topic: metrics
- type: whiteboard

**Question:** Define a "real stop" of a wrist servo and derive the speed threshold.

**Expected answer:**
- Servo position resolution 0.088° (4096 steps per turn), readings at 25 Hz.
- A perfect axis at speed $v$ changes reading every $0.088/v$ s; it is "frozen" for 80 ms by construction if $v < 0.088/0.08 \approx 1.1$°/s.
- Definition: frozen ≥ 80 ms **while the setpoint moves faster than 3°/s** (margin ~3 over 1.1).
- Without the threshold, the metric counted sensor quantisation; an evening of conclusions on J2/J3 was wrong and retracted.
- Ripple floor from quantisation: 0.025-0.030°.

**Follow-ups:**
- What is the quantisation noise RMS of a uniform quantiser? ($\Delta/\sqrt{12}$ = 0.025° for 0.088°, which matches the floor)
- How would you measure stops on J1-J3?

**Traps:** Defining a stop as "measurement unchanged between two samples".

## Q-SW-27
- level: intermediate
- topic: jerk investigation
- type: debugging

**Question:** "The arm hesitates along straight lines." How did you find the cause?

**Expected answer:**
- Instrument layer by layer: PC cycle timing (`cycles_*.csv`, cadence summaries), setpoint vs measurement (`telemetrie_*.csv`), board internals (`D;` lines: motor vs encoder per cycle).
- Repeatable trial (`demo_lignes` at 0.5) driven by scripts through the WebSocket; one change per flash, two passes per setting, <15 % = noise.
- Ruled out: PC (20.0 ms, p99 20.6), board cycle (11/2 ms), playback delay, 1 rpm rounding, J2/J3.
- Found: J1 6.5-7 Hz oscillation at 3-6.5°/s only arm stretched, motor at half the joint amplitude, current cap irrelevant; wrists stop-and-go from servo Kp.
- Ask the operator what he saw before showing numbers.

**Follow-ups:**
- Why was a 50 Hz diagnostic needed? (25 Hz telemetry gives Nyquist 12.5 Hz, under 4 samples per 6.75 Hz period; diag doubles it and shows the motor side)
- What's still open?

**Traps:** Claiming it is fixed. J1 is open.

## Q-SW-28
- level: intermediate
- topic: wrists
- type: concept

**Question:** Why did raising the servos' Kp remove the stop-and-go, and why not raise it further?

**Expected answer:**
- ST3215 internal position P loop with Coulomb friction: no motion until $K_p e > F_c$ -> dead band $e_{db} = F_c/K_p$.
- Slow setpoint: wait for error to reach the dead band, jump, stop.
- Kp 32 (factory) -> 64 on J5, 96 on J6: real stops per pass 8-14 -> 0-6 (J5), 25-30 -> 0-3 (J6); 5826 cycles without an 80 ms stop or failed read.
- Kp 16 worse (bigger jumps); Kp 96 on J5 quivers one step at rest (limit cycle with 0.088° quantisation): J5 stays 64.
- Written into the servo EEPROM (register 21) with the new `kp` command; not stored in the repo.

**Follow-ups:**
- Why is "stored in the servo, not in the repo" a risk? (a replaced servo silently returns to 32)
- What about Kd (register 22)?

**Traps:** Saying the PC's tracking gain was changed: the change was inside the servo.

## Q-SW-29
- level: intermediate
- topic: mistakes
- type: behavioral

**Question:** Tell me about a fix that looked good on paper but made the robot worse.

**Expected answer:**
- The servo "anti stick-slip" firmware change: push the target ahead by a friction offset, refuse small reversals, minimum speed 6 steps/s.
- It reduced the mean tracking error, but J5 real stops per pass went from 8 to 36, then 57 with a doubled push (`firmware_servos/include/config.h:122`).
- Jibs saw it by eye before the numbers showed it; the fix was neutralised through its constants.
- Lessons: pick the metric that matches the complaint (stops, not mean error); ask the operator what he saw; one change per flash, two passes per setting; <15 % difference = noise.
- The actual fix was simpler: raise the servo Kp (64 / 96).

**Follow-ups:**
- Why does a mean-error metric hide stick-slip?
- Why leave the code in, neutralised, rather than delete it? (decision still open in `A_FAIRE.md`)

**Traps:** Presenting only successes.

## Q-SW-30
- level: intermediate
- topic: mistakes
- type: behavioral

**Question:** Give an example where your measurement, not the robot, was wrong. How did you handle it?

**Expected answer:**
- The first "stop" count included frozen readings caused by sensor resolution (0.088° at 25 Hz) at low speed.
- All conclusions on J2 and J3 before midnight on 2026-11-24 were wrong because of it.
- Redefined the metric (frozen ≥ 80 ms while setpoint > 3°/s), recomputed the earlier runs, wrote the retraction in the journal.
- Process change: written definitions in the `essai-flux` procedure; compute what a perfect system scores before trusting a metric; ask for the numbers, not interpretations, when delegating analysis.

**Follow-ups:**
- How do you now validate a new metric? (run it on an ideal/simulated signal first)
- What else did the journal record as a mistake? (64 microsteps, J4 sign back and forth, flash under power moved J2)

**Traps:** Minimising it; the honest retraction is the strong answer.

## Q-SW-31
- level: intermediate
- topic: ownership
- type: behavioral

**Question:** Much of this code was written with an AI coding agent. What exactly is yours, and how did you keep it under control?

**Expected answer:**
- Mine: requirements, architecture decisions, the safety rules (limits in firmware, always hold, power off before flash, one axis released at a time, no motion without explicit order), every test on the arm, every physical verdict (zeros, directions, "it hesitates").
- Controls: written rules loaded every session (`LLM_HANDOFF_firmware/CLAUDE.md`), simulator + 87 offline tests before hardware, verified vs assumed tracked in every doc, dated journals including the agent's mistakes, procedures (`.claude/skills/`) written after incidents.
- Examples where I overruled: the 25° wrong J2 zero seen by eye; the anti stick-slip regression seen by eye; the J2 "slipping transmission" diagnosis I did not believe and the test proved me right.
- I can explain every file: be ready to walk through `pilote.py` and the stream protocol.

**Follow-ups:**
- Pick one function and explain why it is written that way.
- What would you do differently next time?

**Traps:** Either hiding the AI use (the README states it) or claiming no understanding of the code.

## Q-SW-32
- level: deep
- topic: J1 oscillation
- type: whiteboard

**Question:** J1's oscillation has a fixed frequency and an amplitude proportional to speed. Give a model and check it with numbers.

**Expected answer:**
- Stick-slip on a compliant drive: motor -> belt/gearbox (stiffness $k$) -> load inertia $J$ with static > sliding friction. Spring winds up, load slips, sticks: frequency ~ $\sqrt{k/J}$, independent of speed; disappears above a critical speed (fades towards 7.5°/s).
- If joint speed swings 0..2v sinusoidally at $\omega$: position amplitude $v/\omega$, RMS $v/(\omega\sqrt2)$.
- $v$ = 3°/s, $\omega = 2\pi \cdot 6.75 = 42.4$ rad/s -> amplitude 0.071°, RMS 0.050°; measured encoder ripple 0.062° at the low end; doubles at 6°/s as observed.
- Stretched arm = larger $J$ about J1 -> mode lowered into the excited range; vertical arm: absent.
- Motor also oscillates (half amplitude): the driver yields too; 1.73° backlash probably in the 10:1 gearbox.
- Consistency check, not proof: $k$, $J$, friction never identified.

**Follow-ups:**
- What experiment would distinguish stick-slip from a control-loop oscillation? (zero the PC-side P gain; change driver damping; change inertia with a mass; check if frequency moves as $1/\sqrt{J}$)
- Why didn't more current help?

**Traps:** Calling it "USB jitter" or "the PC"; both were measured and ruled out.

## Q-SW-33
- level: deep
- topic: control theory
- type: concept

**Question:** Explain feed-forward plus feedback in your stream-mode law, and why there is no derivative term.

**Expected answer:**
- Speed sent = setpoint velocity (feed-forward) + $K_p$ x motor position error ($K_p$ = 6 /s); target = setpoint 60 ms ahead so the driver never decelerates between orders.
- Slow integral on the joint encoder ($K_i$ = 2 /s, dead band 0.10°, cap 12°) corrects backlash and belt stretch.
- Pure P on a ramp leaves $e_{ss} = v/K_p$ (9.4/6 = 1.6° on J1); feed-forward removes it: measured error < 1° on all axes on `carre_3_cotes`.
- P loop around an integrator: time constant $1/K_p$ = 0.17 s, crossover ≈ 1 Hz, far below 6.75 Hz.
- No D: damping is in the drivers' loops; differentiating noisy AS5600 readings at 50 Hz amplifies noise; feed-forward is a "D on the setpoint" without differentiating the measurement (`NOTES_RAPPORT.md`).

**Follow-ups:**
- Were the gains tuned by a method? (no identification, no margins computed: chosen then tried; say so)
- What's the phase lag of the 20 ms ZOH at 6.75 Hz? ($\omega T/2$ = 0.42 rad = 24°)

**Traps:** Calling it a PID; it is FF + P + slow I with anti-windup.

## Q-SW-34
- level: deep
- topic: performance
- type: debugging

**Question:** Your logs show a 97 ms PC cycle at the start of every sequence. Diagnose it.

**Expected answer:**
- `webapp_2026-11-24.log` 00:35: 97 ms cycle in `tenue` with 0 ms lock wait during planning, then 97 ms with 71.7 ms lock wait right after "depart".
- First: planning (~1-2 s of Python/NumPy) in the thread pool starves the pilot thread through the GIL (lock wait 0, compute small).
- Second: `executer()` holds the RLock while computing `trace_outil()` (16.5 ms for `demo_lignes` offline) and setting up the trajectory.
- Harmless: arm at rest or starting from 0 speed; buffer absorbs it.
- Fix: compute `trace_outil()` before taking the lock; plan in a process instead of a thread, or yield; already in `A_FAIRE.md` as low priority.

**Follow-ups:**
- How did you instrument lock wait vs compute vs writes? (`_noter_cadence`, `pilote.py:448-469`)
- Why also log GC pauses? (to rule out the collector: max 1.7 ms)

**Traps:** Blaming the garbage collector without evidence.

## Q-SW-35
- level: deep
- topic: robustness
- type: design-choice

**Question:** What failure modes are not handled by the PC software today?

**Expected answer:**
- No watchdog on `T;` freshness: a board resetting without USB loss would ignore `c` lines (`main.cpp:357-358`) while the PC keeps streaming and displaying stale angles.
- Closing the browser does not stop a planned trajectory or a mouse target.
- Software STOP waits for the pilot lock (e.g. during the 7-step bisection in `viser_outil` or `executer`).
- `bras.py`/`commande.py` open ports with default DTR/RTS, whereas `jog.py` and `liaison.py` avoid toggling them; their own comments say opening can reset the board.
- No exclusive port lock.
- Mitigation: firmware limits and 400 ms silence stop, e-stop on both rails (never tested on purpose).

**Follow-ups:**
- Which one would you fix first and how?
- How would you test failure injection? (pty bridge that drops or resets the fake board)

**Traps:** Claiming the system is fail-safe in all cases.

## Q-SW-36
- level: deep
- topic: Cartesian jog
- type: concept

**Question:** How does Cartesian jog work near singularities, and how do you keep the tool on its line?

**Expected answer:**
- Ramped tool twist (160 mm/s², 90°/s²), optional tool frame.
- Desired displacement = twist·DT + recall term $K(p_{ideal} - p)$ ($K$ = 4 /s, `JOG_GAIN_RAPPEL`) so drift is pulled back to the ideal line.
- Damped least squares via SVD on the weighted Jacobian (rotations weighted by 150 mm): damping only when smallest singular value < 0.9 (`pilote.py:883-887`).
- All joints scaled together to respect speed limits: the gesture slows uniformly (`pilote.py:889-891`).
- Limits, height and collision checked every cycle; stop with a reason.
- Test: Cartesian jog up stays within 0.5 mm off-axis (`test_pilote.py`).

**Follow-ups:**
- Why weight rotations by a length? (mix mm and rad in one least-squares problem)
- Why is the zero pose bad for jogging? (singular: arm vertical)

**Traps:** Saying the pseudo-inverse is used without damping.

## Q-SW-37
- level: deep
- topic: simulator fidelity
- type: design-choice

**Question:** The tracking law exists twice, in C++ and in Python. How do you keep them identical, and what are the risks?

**Expected answer:**
- Same names and constants, comments in both files say "if you change one, change the other" (`faux_bras.py:11-13`, `flux.cpp:8-9`).
- Nothing automatic checks equivalence; small existing divergence: buffer 32 vs `FLUX_TAMPON` 24; simulator "realistic" J1 backlash 0.2° vs 1.73° measured.
- Risk: a firmware tuning (e.g. Kp change, `FLUX_ACCELERATION`) not mirrored -> simulation no longer predicts the arm.
- Fix: shared test vectors (inputs/outputs recorded from the firmware's `D;` lines replayed through `Suivi`), or compile the C++ law natively and call it from Python.

**Follow-ups:**
- Could you replay real `diag_*.csv` logs through the Python law? What would that validate?
- Why not just run the firmware in an emulator?

**Traps:** Claiming the simulator validated the law on the real arm.

## Q-SW-38
- level: deep
- topic: web app vs desktop
- type: design-choice

**Question:** Why a web app with a Python server instead of a desktop GUI or ROS?

**Expected answer:**
- Browser gives a GPU 3D view (three.js) of the real CAD meshes, runs anywhere, no install for the viewer.
- Clean split: the server owns the hardware and the 50 Hz loop; the UI can crash, reload or be opened twice without affecting motion.
- The WebSocket is scriptable: diagnostic scripts drive the app exactly like the browser (`pilote_essai.py` with `wsproto`).
- Python reuses `tools/cinematique.py` and `bras.py`, NumPy/SciPy for kinematics and KD-trees.
- ROS would add a large framework for 2 serial ports and one user; MoveIt planning is overkill for a 6-axis desktop arm with custom firmware. Costs of the web choice: Node toolchain to modify the UI, extra layer before STOP.

**Follow-ups:**
- When would ROS 2 become worth it? (multiple robots, perception, standard tools like RViz/MoveIt, team)
- Security? (bound to 127.0.0.1 only)

**Traps:** Dismissing ROS without trade-offs.

## Q-SW-39
- level: deep
- topic: code quality
- type: design-choice

**Question:** If you had a week to improve the PC code, what would you do?

**Expected answer:**
- Telemetry-freshness watchdog (stop if no `T;` for ~200 ms while active).
- Exclusive serial open and consistent DTR/RTS handling in every tool.
- One source for port names and geometry (`HAUTEUR_EPAULE` exists in `bras.py` and `cinematique.py`); one sequence parser; rename the two meanings of *allure*.
- Move `trace_outil()` and other heavy work out of the lock; split `pilote.py` (942 lines) by motion mode.
- `pyproject.toml` with dependencies; FastAPI lifespan instead of `on_event`; remove dead settings (`ECART_AVERT_DEG`, `JOG_AMORTI`).
- Deterministic tests with an injected clock; failure-injection tests through the pty bridge; equivalence test firmware vs simulator.
- Fix stale docs (stream mode "never tried", test counts, "120 ms" buffer).

**Follow-ups:**
- Which of these affects safety? (watchdog, exclusive open, DTR/RTS)
- How do you prioritise against the J1 oscillation?

**Traps:** Proposing a rewrite.

## Q-SW-40
- level: deep
- topic: collisions in the loop
- type: concept

**Question:** Collision checking takes 1.6 ms median and 8 ms worst per pose. How do you fit it in a 20 ms loop, and what is checked when?

**Expected answer:**
- Point clouds sampled every 4 mm on each mesh, KD-trees (`scipy.spatial.cKDTree`), bounding-sphere pre-filter; 10 mm margin; my offline timing ~1.7 ms per pose.
- Manual modes: one check per cycle, on the braking point (`pilote.py:818-834`) so the arm stops before the margin; jog checks the next pose with "may move away if already inside" (`collisions.py:221-244`).
- Planned trajectories: checked at planning time on every 5th sample (100 ms) of the smoothed path (`planif.py:246-247`), not re-checked during execution.
- Without SciPy or meshes the detection is inactive and the log says so.
- Limits: neighbours not checked (axis ceilings instead), no cables/tools/objects, model unverified on the arm.

**Follow-ups:**
- Could a collision hide between two checked samples? (at most ~1° of J1 per 100 ms; small vs 10 mm at these reaches, but not zero)
- How was the detector validated? (1485-cell J2 x J3 map from python-fcl, same result)

**Traps:** Saying the trajectory is checked every cycle during execution.

---

# Questions — Electronics: power, buses, wiring and the carrier board

## Q-ELEC-01
- level: basic
- topic: system overview
- type: concept

**Question:** Walk me through the electronics of the arm, from the wall socket to the actuators and sensors.

**Expected answer:**
- 230 V AC to two Mean Well supplies: RSP-320-24 (24 V, 13.4 A) for the three MKS stepper drivers, LRS-150-12 (12 V, 12.5 A) for the servo board and a 12→5 V LM2596 buck (`WIRING.md:17-39`).
- E-stop with two NC poles, one per actuator rail; buck tapped upstream so the ESP32 stays powered.
- Main ESP32 DevKit (30 pins): CAN at 500 kbit/s via SN65HVD230 to MKS SERVO42D (J1, ID1) and two SERVO57D (J2, J3); I²C at 100 kHz via TCA9548A (0x70) to three AS5600 (0x36) on channels 5, 6, 7.
- Servos J4–J6 (ST3215) today on a separate Waveshare "Servo Driver with ESP32" board; the PC coordinates both boards over USB. Target: one ESP32 + Bus Servo Adapter (A).
- Star ground joining both supply commons and the logic.

**Follow-ups:**
- Why two ESP32s today, and what does that cost you?
- Which signals cross between the 24 V and 12 V domains?

**Traps:** Saying the servos are on the main ESP32 today (they are not); saying fuses protect the rails (designed, not fitted).

## Q-ELEC-02
- level: basic
- topic: power rails
- type: design-choice

**Question:** Why two power supplies instead of one?

**Expected answer:**
- Different voltages: ST3215 accepts 6–12.6 V only; MKS drivers take 12–24 V and give more torque at speed at 24 V (more voltage to push current against back-EMF).
- One 24 V supply would need a 12 V converter sized for 8.1 A servo stall; two off-the-shelf supplies are cheaper and simpler.
- Separate rails also separate the noise of the two actuator families and let the E-stop break each independently.

**Follow-ups:**
- Why does a stepper give more torque at speed with a higher supply voltage?
- What must the two supplies share, and why?

**Traps:** Claiming the steppers "need" 24 V (they accept 12 V); forgetting the common ground requirement.

## Q-ELEC-03
- level: basic
- topic: E-stop
- type: concept

**Question:** What exactly does your emergency stop cut, and what happens to the arm when you press it?

**Expected answer:**
- DECA A20 mushroom, 2 NC contacts: pole 11-12 breaks +24 V to the three Makerbase drivers, pole 21-22 breaks +12 V to the servo board (`WIRING.md:198-200`).
- The buck feeding the ESP32 is tapped before the stop: controller stays alive, keeps zeros and state, sees the drivers vanish from CAN.
- No brake: J2 (shoulder) and J3 (elbow) fall under gravity because steppers only hold while energised and the gearboxes are back-drivable. Hence: support the arm before cutting power.
- It is a Category 0 stop; never tested deliberately (`GUIDE_UTILISATION.md:343`).

**Follow-ups:**
- Is this stop "safe"? What would you change?
- What does the firmware see on the CAN bus when the 24 V disappears?

**Traps:** Saying the motors hold position on E-stop; claiming it has been validated.

## Q-ELEC-04
- level: basic
- topic: CAN termination
- type: numbers

**Question:** Where are your CAN termination resistors, and what do you measure between CAN_H and CAN_L with the power off?

**Expected answer:**
- Two terminations, one at each end: the 120 Ω on the SN65HVD230 module, and R_T clamped in J3's terminal block; on-board terminations of the drivers disabled (57D DIP SW1-1 OFF, 42D no jumper) (`WIRING.md:122-128`).
- Expected 60 Ω (two 120 Ω in parallel); 120 Ω = one missing, 40 Ω = one too many.
- Measured 54.3 Ω (`WIRING.md:127-128`), slightly low; e.g. a 100 Ω R_T would give 54.5 Ω; still within what drivers tolerate.

**Follow-ups:**
- Why terminate at all on a 2 m bus at 500 kbit/s?
- What would 40 Ω do to the dominant level?

**Traps:** "One 120 Ω resistor is enough"; putting the terminations on every node.

## Q-ELEC-05
- level: basic
- topic: I²C multiplexer
- type: design-choice

**Question:** Why do you need a TCA9548A at all?

**Expected answer:**
- The AS5600 has a fixed address 0x36 and no address pin; three on one bus would collide (`config.h:21`).
- The TCA9548A (0x70, A0–A2 grounded) connects one of 8 downstream segments per control byte `1 << canal` (`encodeurs.cpp:33-34`).
- Bonus: each long encoder cable is its own segment, so capacitance does not add up across encoders.
- Alternatives: AS5600L (programmable address), two hardware I²C controllers (only two on ESP32), analog/PWM output (lose diagnostics, ESP32 ADC is poor).

**Follow-ups:**
- Why are the encoders on channels 5, 6, 7 and not 0, 1, 2?
- What happens if two channels are enabled at once?

**Traps:** Saying the mux "changes the address".

## Q-ELEC-06
- level: basic
- topic: ESP32 pins
- type: numbers

**Question:** Which GPIOs do you use for CAN and I²C, and which pins did you avoid?

**Expected answer:**
- TWAI TX = GPIO4, RX = GPIO5; I²C SDA = GPIO21, SCL = GPIO22 (`config.h:10-13`); servo UART2 target GPIO17 TX / GPIO16 RX.
- Avoid GPIO1/3 (USB serial), 0, 2, 12, 15 (strapping), 6–11 (internal flash), 34–39 (input only) (`FIRMWARE_PLAN.md:21-23`).
- GPIO5 is a strapping pin but is fine as CAN RX because the transceiver idles high.
- The validated wiring is the inverse of the original plan (GPIO5 TX / GPIO4 RX).

**Follow-ups:**
- What does GPIO12 do at boot, and what happens if a peripheral pulls it high?
- Can TWAI be on any pin?

**Traps:** Claiming CAN must be on specific fixed pins (GPIO matrix allows any output-capable pin).

## Q-ELEC-07
- level: basic
- topic: servo UART wiring
- type: concept

**Question:** You wired the servo adapter TX to TX and RX to RX. Isn't that a mistake?

**Expected answer:**
- Waveshare's docs for the Bus Servo Adapter (A) say "RX-RX, TX-TX": the pads are named after the MCU pin they connect to, so no crossover (`WIRING.md:149-152`).
- The first drawing revision had the usual crossover and was corrected after reading the docs (`WIRING.md:233-235`).
- Plan B at bring-up: if no servo answers, swap the two wires first.
- The carrier board's X3 is labelled accordingly (TX, RX, GND, NC).

**Follow-ups:**
- How does a single-wire half-duplex bus work with separate TX/RX on the MCU?

**Traps:** Insisting TX always goes to RX without checking the vendor convention.

## Q-ELEC-08
- level: basic
- topic: carrier board
- type: concept

**Question:** What is the carrier board, and what is on it?

**Expected answer:**
- Two-layer 85.09 × 64.77 mm board replacing the perfboard and jumpers: female headers for the ESP32 DevKit 30 pins and the TCA9548A module, R1–R8 2.2 kΩ I²C pull-ups, R9 10 kΩ CAN TX pull-up, D1 1N5819 in series with 5 V, terminals X1 (5 V), X2 (CAN module), X3 (servo adapter), X4–X6 (encoders), 4 M3 holes (`PCB_HANDOFF:111`).
- Off the board: CAN transceiver module, buck, all 12 V and 24 V; max voltage on the board is 5 V; no motor power passes through it.
- v0.5 ordered at PCBWay on 2026-11-25, not yet assembled.

**Follow-ups:**
- Why not put the CAN transceiver chip directly on the board?
- Why through-hole only?

**Traps:** Saying it is built and tested; saying it distributes motor power.

## Q-ELEC-09
- level: basic
- topic: flashing rule
- type: concept

**Question:** Why do you cut the 24 V and 12 V before flashing a board?

**Expected answer:**
- Flashing resets the ESP32; the USB chip's DTR/RTS lines drive EN/GPIO0 (auto-reset), so even opening a port can reboot it.
- During reset GPIO4 (CAN TX) is pulled down, probably holding the bus dominant; the first flash under power on 2026-11-24 moved J2 from −15.6° to +2.7° (`JOURNAL_2026-11-24_25.md:56`).
- Early firmware released motors at boot: J2 fell when `jog.py` opened the port.
- Avoids two 5 V sources (USB + buck) fighting on clones without a USB diode.
- Consequence: no brake, so the arm must be laid down or supported before every flash.

**Follow-ups:**
- How did you stop the PC tools from resetting the board? (`s.dtr = False; s.rts = False` before `open()`, `tools/jog.py:57-69`)
- How would you make flashing under power safe?

**Traps:** "Because the ESP32 could be damaged by flashing under power" (that is not the reason).

## Q-ELEC-10
- level: intermediate
- topic: CAN transceivers
- type: concept

**Question:** Your ESP32 side uses a 3.3 V SN65HVD230 and the drivers use 5 V TJA1051T. Is that compatible?

**Expected answer:**
- Yes: CAN levels are defined differentially. Recessive ≈ 2.5 V on both lines (V_diff ≈ 0, read as recessive below 0.5 V); dominant V_diff ≈ 1.5–3 V (read as dominant above 0.9 V).
- A 3.3 V transceiver still meets the ≥ 1.5 V dominant differential into 60 Ω.
- What must match is the logic side: SN65HVD230 at 3.3 V for the ESP32, no level shifter needed (`WIRING.md:217-219,276-277`).

**Follow-ups:**
- What is the common-mode range of the SN65HVD230 and why does it matter?
- What would you look at with a scope to confirm?

**Traps:** "You need a level shifter on the CAN bus."

## Q-ELEC-11
- level: intermediate
- topic: CAN ID collision
- type: debugging

**Question:** At bring-up the CAN bus was saturated with traffic as soon as all three drivers were connected. What was going on?

**Expected answer:**
- All MKS boards ship with ID 1; the Makerbase protocol replies with the same identifier as the request, so each board took the others' replies as commands and answered back endlessly (`FIRMWARE_PLAN.md:219`).
- Fix: set IDs 1, 2, 3 one board at a time via each board's menu before linking them.
- Code side: replies are matched by identifier + first data byte + checksum (`mks_can.cpp:58-83`).

**Follow-ups:**
- Why doesn't CAN arbitration prevent this?
- How would you detect it from the error counters?

**Traps:** Blaming termination or bitrate.

## Q-ELEC-12
- level: intermediate
- topic: pull-up sizing
- type: whiteboard

**Question:** Derive the acceptable range of I²C pull-up resistance for your J3 encoder on 1.5 m of cable.

**Expected answer:**
- Lower bound: $R_{min} = (V_{DD} - V_{OL})/I_{OL} = (3.3 - 0.4)/3\text{ mA} \approx 967\ \Omega$.
- Rise time 30→70 %: $t_r = RC\ln(7/3) \approx 0.847RC \le 1000$ ns (standard mode).
- Cable 1.5 m at 50–100 pF/m + pins ≈ 200 pF (assumption, not measured): $R_{max} \approx 1000/(0.847 \times 200\text{ pF}) \approx 5.9$ kΩ.
- 2.2 kΩ gives ≈ 373 ns; in parallel with a probable 10 kΩ on the AS5600 board, 1.8 kΩ, 305 ns, sink 1.83 mA < 3 mA. 10 kΩ alone would give ≈ 1.7 µs: fails.

**Follow-ups:**
- What changes at 400 kHz?
- Why do you also need pull-ups on the master side of the mux?

**Traps:** Using $t_r = RC$ or $2.2RC$ without saying which thresholds; forgetting module pull-ups in parallel.

## Q-ELEC-13
- level: intermediate
- topic: master-side pull-ups
- type: concept

**Question:** You have pull-ups on every encoder channel. Why did you add two more on the ESP32 side?

**Expected answer:**
- The TCA9548A is a switch that isolates downstream channels from the upstream bus when not selected, and is a pass-gate even when selected; the master segment must have its own defined pull-up (found in review, `WIRING.md:230-232`).
- Total eight 2.2 kΩ: 2 master + 2 per used channel.
- If the mux clone already carries 10 kΩ on its master side, either omit R1/R2 or use 4.7 kΩ (`A_FAIRE.md:31`); still to measure.

**Follow-ups:**
- What happens on the bus between transactions when no channel is selected?

**Traps:** "Channel pull-ups pull the whole bus up."

## Q-ELEC-14
- level: intermediate
- topic: I²C cabling
- type: design-choice

**Question:** How did you cable the encoders, and why that way?

**Expected answer:**
- Four wires per encoder (3V3, GND, SDA, SCL); SDA twisted with GND, SCL twisted with 3V3; lengths 0.35, 1.2, 1.5 m; soldered into the boards (`FIRMWARE_PLAN.md:40-42`).
- Twisting each signal with a supply conductor gives it a close return path and separates SDA from SCL, reducing SDA/SCL crosstalk (false START/STOP) — standard NXP recommendation.
- Strong pull-ups and 100 kHz for margin; AS5600 DIR pin bridged to GND (it floated).

**Follow-ups:**
- Why not twist SDA with SCL?
- When would you switch to a differential I²C extender (e.g. P82B96, PCA9615)?

**Traps:** Twisting SDA with SCL "like a differential pair".

## Q-ELEC-15
- level: intermediate
- topic: current budget
- type: whiteboard

**Question:** Your J2 driver is set to 5.2 A. Does the 24 V supply deliver 5.2 A to it?

**Expected answer:**
- No: 5.2 A is winding (phase) current; the chopper driver acts like a buck converter.
- At hold, power ≈ copper loss: with sine/cosine microstepping $P = R I_p^2(\sin^2 + \cos^2) = RI_p^2$; with ≈ 0.9 Ω measured per winding (`FIRMWARE_PLAN.md:47`), $0.9 \times 5.2^2 \approx 24$ W → ≈ 1 A from 24 V plus driver losses.
- Mechanical power at 60 rpm motor speed is small (2 N·m × 6.28 rad/s ≈ 12.6 W).
- So the 24 V draw is a few amps; never measured (be honest), and whether "Ma" is peak or RMS is undocumented.

**Follow-ups:**
- When does supply current approach phase current?
- How would you measure it?

**Traps:** Adding phase currents (1.6 + 5.2 + 3.2 = 10 A) and calling that the supply load.

## Q-ELEC-16
- level: intermediate
- topic: servo stall budget
- type: numbers

**Question:** Size the 12 V rail and its fuse for the wrist.

**Expected answer:**
- ST3215: 180 mA idle to 2.7 A stall each; three = 8.1 A, plus ≈ 0.3 A for the ESP32 branch (`WIRING.md:331-336`).
- LRS-150-12, 12.5 A: margin OK. 7.5 A fuse F2 (designed) would survive short stalls but blow on a sustained multi-servo stall and take the ESP32 down (buck is downstream of F2).
- Options: 10 A fuse with ≥ 1.5 mm² wire, or a separate small fuse for the logic branch.
- C1 1000 µF / 35 V at the board absorbs current pulses.

**Follow-ups:**
- Why is the logic tapped after F2 a problem?
- What happens if you add the gripper servo?

**Traps:** Forgetting that F2 is not actually fitted today.

## Q-ELEC-17
- level: intermediate
- topic: fuses and wire gauge
- type: debugging

**Question:** A short circuit happens in the 24 V wiring to J3. What limits the current today, and what should?

**Expected answer:**
- As built, only the RSP-320-24's overload protection (above its 13.4 A rating): fuses F1/F2 are designed and bought but not fitted (`WIRING.md:398`).
- A fuse protects the conductor: it should be at the source and rated below the ampacity of the thinnest downstream wire (10 A with 1.5 mm²).
- Wire gauge is inconsistent in docs (1.5 mm² vs 0.5–0.75 mm²) and not documented as built; 0.5 mm² with > 13 A available is under-protected.
- Note README says fuses are present: wrong.

**Follow-ups:**
- Why "protect the wiring, not the supply"?
- What is the voltage drop on 1 m of 0.75 mm² at 3 A? (≈ 0.14 V round trip)

**Traps:** Claiming the fuses are installed.

## Q-ELEC-18
- level: intermediate
- topic: grounding
- type: design-choice

**Question:** Explain your grounding scheme.

**Expected answer:**
- Star point (WAGO 221-415) with exactly five conductors: 24 V COM, 12 V COM, buck GND, ESP32 GND, Waveshare GND (`WIRING.md:92-102`).
- Logic peripherals (SN65, TCA, AS5600) ground at the ESP32 header, keeping signal loops small.
- Reason: motor and servo return currents each have their own wire back to the reference, so they don't shift the logic ground (8 A × 20 mΩ shared = 160 mV).
- Common ground between rails is required for CAN common mode and UART.
- DC side floats relative to PE; bonding the star to PE is an open decision; PCB holes have copper keep-outs because the plate is earthed.

**Follow-ups:**
- Where is the ground loop in your system? (two USB cables to the same PC)
- What does X3's GND terminal do to the servo return path?

**Traps:** "All grounds connected anywhere is fine."

## Q-ELEC-19
- level: intermediate
- topic: ground loop through USB
- type: debugging

**Question:** With both boards on USB and the carrier board's servo GND terminal connected, what can go wrong if the Waveshare's heavy ground wire to the star loosens?

**Expected answer:**
- X3's GND puts the adapter's ground in parallel with its power return to the star (`A_FAIRE.md:38`); with a loose heavy wire, servo return current (up to 8 A at stall) flows through the carrier board's GND, the ESP32's ground pins and/or the two USB cable shields through the PC.
- Symptoms: ground bounce, I²C errors, CAN errors, USB disconnects, potentially a burnt trace or USB port.
- Mitigation: tighten the star wire, USB isolator or powered hub (`FIRMWARE_PLAN.md:184`), single-ESP32 architecture removes one USB link.

**Follow-ups:**
- How would you detect this with a multimeter?

**Traps:** Saying USB grounds are isolated by default.

## Q-ELEC-20
- level: intermediate
- topic: E-stop rating
- type: design-choice

**Question:** Your E-stop contacts break the rails directly. Any concern?

**Expected answer:**
- DECA A20 contacts: 8 A resistive / 4 A inductive at 24 V DC (`WIRING.md:319-321`); breaking a multi-axis stall into motor drivers is inductive and can exceed that; DC arcs don't self-extinguish.
- Risk: contact wear or welding (a welded E-stop no longer stops).
- Recommended fix: button drops the coil of a DC-rated relay/contactor that breaks +24V_SW/+12V_SW, with a flyback diode on the coil; also the standard route to a rated stop category.

**Follow-ups:**
- Why is DC harder to break than AC?
- Where would you put the flyback diode and what does it do to the drop-out time?

**Traps:** "It's an E-stop, it is rated for that."

## Q-ELEC-21
- level: intermediate
- topic: strapping pin GPIO5
- type: concept

**Question:** GPIO5 is a strapping pin. Why is it acceptable as your CAN RX?

**Expected answer:**
- GPIO5 is sampled at reset (SDIO slave timing) and must be high (internal pull-up).
- It is driven by the SN65HVD230's R output, which is high while the bus is recessive, i.e. at power-up and reset (`WIRING.md:339-341`).
- Don't add an external pull-down.
- Residual risk: a bus held dominant at boot would read low; on ESP32 that only changes SDIO timing, boot still succeeds.

**Follow-ups:**
- Which strapping pin would be dangerous to use, and why? (GPIO12: flash voltage)

**Traps:** "Strapping pins can never be used."

## Q-ELEC-22
- level: intermediate
- topic: 30 vs 38 pins
- type: behavioral

**Question:** Tell me about a documentation error that could have cost you a PCB.

**Expected answer:**
- Docs said "ESP32 DevKit 38 pins" for a week; Jibs counted 2 × 15 = 30 pins on 2026-11-25; commit `9d54063` fixed six documents and the drawing in one go, leaving the historical journal untouched.
- No firmware impact: GPIO 4, 5, 16, 17, 21, 22 exist on both variants (why it went unnoticed).
- PCB impact avoided: a 38-pin DevKitC footprint has 2 × 19 pins and a different order; and 30-pin boards come in 22.86 or 25.4 mm widths, so the footprint's right row is drawn at 22.86/25.4/27.94 mm, all connected, then checked on a 1:1 print.
- Lesson: physical facts get measured, not inherited from earlier docs.

**Follow-ups:**
- What else on the board depended on a dimension you weren't sure of? (TCA9548A 17.78 vs 20.32 mm)

**Traps:** Blaming the tool or minimising the error.

## Q-ELEC-23
- level: intermediate
- topic: D1 Schottky
- type: design-choice

**Question:** Why is there a Schottky diode in series with the 5 V input of the carrier board, and what does it cost?

**Expected answer:**
- 1N5819 D1 protects against swapping the X1 wires (otherwise 3V3 domain goes negative) and stops USB from back-feeding ≈ 4.7 V into the buck's output when 12 V is off (`PCB_HANDOFF:121`).
- Cost: ≈ 0.3–0.4 V drop → ≈ 4.65 V at VIN; the DevKit's ~1 V-dropout LDO then has little margin → set the buck to 5.0–5.2 V at X1 before plugging the ESP32 (`A_FAIRE.md:37`).
- Schottky instead of silicon for lower drop; ideal-diode MOSFET would be better but not through-hole friendly.

**Follow-ups:**
- What happens to the 3.3 V rail if the buck is set to 4.8 V?
- How do you check whether your DevKit has its own USB diode? (USB only, VIN 4.6–4.75 V = yes)

**Traps:** Saying the diode has no drawback.

## Q-ELEC-24
- level: intermediate
- topic: track width
- type: whiteboard

**Question:** Justify your 0.5 mm and 0.8 mm track widths.

**Expected answer:**
- IPC-2221 external: $I = 0.048\,\Delta T^{0.44} A^{0.725}$ (A in mil²). 1 oz = 1.37 mil.
- 0.8 mm = 31.5 mil → 43 mil² → ≈ 2.0 A at ΔT = 10 °C; 0.5 mm → 27 mil² → ≈ 1.4 A.
- Actual: < 0.5 A on 5 V, < 0.2 A on 3V3, mA on signals: tenfold margin; widths chosen for robustness and low drop (10 cm of 0.8 mm ≈ 61 mΩ).
- Copper weight not specified in the order docs: assumed 1 oz PCBWay default.

**Follow-ups:**
- What would change for a board carrying the 24 V motor current?
- Why do internal layers need wider tracks for the same current?

**Traps:** Quoting a width rule without the temperature rise and copper thickness.

## Q-ELEC-25
- level: intermediate
- topic: scripted PCB
- type: design-choice

**Question:** Why did you generate the KiCad project with Python scripts instead of drawing it?

**Expected answer:**
- Single source of pinouts (`generer_schema.py:35-49`, imported by the footprint generator).
- Deterministic UUIDs via `uuid5` → regenerating an unchanged design gives identical files; git diffs show only real changes.
- Cheap, safe iterations: five versions in a day (rows, R9, X3 poles) each followed by full re-check.
- Fits an AI-assisted workflow where code is reviewed and re-run.
- Trade-offs: scripts overwrite outputs (no hand edits then regeneration), primitive router, only sensible for small boards.

**Follow-ups:**
- What would you do if you needed a manual tweak?
- How do you know the generated board matches the intended wiring?

**Traps:** Claiming it is better than KiCad's GUI in general.

## Q-ELEC-26
- level: intermediate
- topic: board checks
- type: concept

**Question:** DRC passed with zero errors. Why did you write another connectivity checker?

**Expected answer:**
- DRC and schematic parity trust KiCad's net names: if the schematic is wrong, board and schematic agree and both checks pass.
- `controle_liaisons.py` rebuilds connectivity from geometry (pads, tracks, vias as segments with radii; union-find on overlaps; sampling against filled pour polygons) and compares with a hand-typed list from `WIRING.md`, not from the schematic.
- Also checks min clearance (0.47 mm), plane contacts, duplicated pads linked, keep-outs empty; validated on faulty copies (cut track, short).
- Third layer: 1:1 paper print with the real parts.
- The export script also refuses if the parity check silently didn't run.

**Follow-ups:**
- What class of error can none of the three checks catch?
- Complexity of the pairwise overlap test, and how would you speed it up?

**Traps:** "DRC = correct board."

## Q-ELEC-27
- level: intermediate
- topic: E-stop and CAN errors
- type: debugging

**Question:** You press the E-stop. What happens on the CAN bus, and what does your firmware do?

**Expected answer:**
- Drivers lose power and vanish; the ESP32 still transmits, gets no ACK.
- Fault confinement: each TX error +8 on TEC; ≥ 96 warning, ≥ 128 error-passive; an ACK error while error-passive does not increment TEC, so a lone node typically stays error-passive, not bus-off.
- Firmware (`mks_can.cpp:39-47`): bus-off → `twai_initiate_recovery()`, stopped → `twai_start()`, > 2 queued frames → flush; warning threshold 95 errors (`config.h:65`); motion refused if a board is silent; never releases.
- Behaviour on power return never tested (`GUIDE_UTILISATION.md:343`).

**Follow-ups:**
- When power comes back, what state are the drivers in and what is lost? (multi-turn counter; joint angle recovered from AS5600)

**Traps:** Claiming you tested it.

## Q-ELEC-28
- level: deep
- topic: R9 / reset behaviour
- type: debugging

**Question:** When you flashed the main ESP32 with the 24 V on, J2 moved by about 18°. How do you investigate?

**Expected answer:**
- Facts: J2 went −15.6° → +2.7° on the first powered flash (`JOURNAL_2026-11-24_25.md:56`); later flashes with the arm supported didn't move it.
- Hypothesis: during reset GPIO4 (TWAI TX) has its internal pull-down → SN65HVD230 D low = dominant; this transceiver has no TXD dominant time-out → bus held dominant for the boot → error frames; driver reaction unknown.
- Test (`A_FAIRE.md:40`): hold EN, measure CANH − CANL; 1.5–3 V = held dominant. Scope the bus during a reset; check driver error/menu state.
- Fix on PCB: R9 10 kΩ pull-up → divider with ≈ 45 kΩ internal pull-down ≈ 2.7 V (`PCB_HANDOFF:107`). Alternatives: transceiver with dominant time-out (TJA1051), silent/standby pin driven by a pin with pull-up.
- Also rule out: firmware sending commands at boot (holding rule says none), USB auto-reset, `microstep` command.

**Follow-ups:**
- Why not just never flash under power? (the rule exists; the fix is defence in depth)
- What other ESP32 pins have reset pulls you should know?

**Traps:** Presenting the hypothesis as proven.

## Q-ELEC-29
- level: deep
- topic: bitrate vs length
- type: whiteboard

**Question:** Derive why CAN at 500 kbit/s is limited to roughly 100 m, and show your bus has margin.

**Expected answer:**
- All nodes must see the same bit before the sample point: round trip (2 × length × ≈ 5 ns/m) + 2 × transceiver loop delay (≈ 150–250 ns each) + controller delays < propagation segment.
- ESP-IDF 500 k timing: 80 MHz/8 = 100 ns tq, 20 tq/bit = 2 µs, sample point 16/20 = 80 % → ≈ 1.6 µs available, minus sync and phase segments; rule of thumb ≈ 100 m at 500 k, 40 m at 1 M.
- Bus here ≈ 2 m: round trip ≈ 20 ns; enormous margin; even 1 Mbit/s would work.
- Bus load: ≈ 0.26 ms per 8-byte frame; ≈ 12 frames per 20 ms cycle ≈ 15 %.

**Follow-ups:**
- What limits your loop rate then? (waiting for replies, `FLUX_ATTENTE_CAN_MS`, measured 11 ms cycle)

**Traps:** Saying the limit is resistive attenuation.

## Q-ELEC-30
- level: deep
- topic: back-driven steppers
- type: concept

**Question:** The shoulder falls after an E-stop. What happens electrically inside the stepper driver, and is it a risk?

**Expected answer:**
- The PM stepper becomes a generator: $e = K_e\omega$; through a 50:1 gearbox a 1 rad/s joint fall means 50 rad/s at the motor; with an illustrative Ke ≈ 0.4 V·s/rad, ≈ 20 V peak.
- Driver MOSFET body diodes rectify it onto the driver's V+ capacitor; the rail is disconnected so the cap charges; could exceed rating if faster.
- During powered overhauling moves, energy flows back into the 24 V rail; a switch-mode supply cannot sink it → voltage pump-up.
- No TVS or braking resistor in the design; low speeds (60 rpm cap) keep it small; not observed or measured.
- Mitigations: TVS at the drivers, shunt/braking circuit, mechanical counterbalance or brake.

**Follow-ups:**
- Would shorting the windings help? (dynamic braking; but closed-loop drivers sit in between)

**Traps:** "Steppers can't generate."

## Q-ELEC-31
- level: deep
- topic: stop categories
- type: design-choice

**Question:** Design a better stop for this arm.

**Expected answer:**
- Current: Category 0 (immediate power removal) on unbraked gravity axes → arm falls.
- Options: fail-safe spring-applied brakes on J2/J3 (or a self-locking stage); Category 1: firmware commands stop-and-hold, a timed safety relay removes power after the arm is stopped; DC-rated contactor instead of breaking rails in the button; E-stop status input to the MCU; counterbalance spring on J2 so a power loss is benign.
- Keep the controller alive (already done) and add tested recovery behaviour.
- Then actually test it, which hasn't been done.

**Follow-ups:**
- Which standards would you look at? (IEC 60204-1, ISO 13850, ISO 10218 for robots)

**Traps:** Proposing a software-only E-stop.

## Q-ELEC-32
- level: deep
- topic: router
- type: whiteboard

**Question:** Sketch how your PCB auto-router works.

**Expected answer:**
- Grid 1.27 mm, two layers; pads mark their cell and nearby cells "neighbour of net X"; cells near two nets blocked → clearance by construction (`generer_pcb.py:157-169`).
- Dijkstra over (layer, i, j, direction): step 1, turn +0.4, against layer direction +1.0 (top horizontal, bottom vertical), via 6, layer change on own through-hole pad 0.1 (`:197-230`).
- Multi-pin nets grow a tree from the existing routed set to the nearest remaining pad (Prim-like Steiner approximation) (`:177-195`).
- Fixed net order: duplicated header rows first, power, I²C, encoders, CAN, UART, GND last (pours cover it); no rip-up-and-reroute: failure stops the script.
- Collinear steps merged into segments.

**Follow-ups:**
- Why does the layer-direction rule help a sequential router, and what does it cost? (vias, fragmented ground pour: 15 islands)
- How would you add rip-up?

**Traps:** Calling it A* (no heuristic) or claiming optimality.

## Q-ELEC-33
- level: deep
- topic: I²C failure handling
- type: debugging

**Question:** An encoder read starts failing intermittently during fast moves. What do you check, in order?

**Expected answer:**
- Firmware evidence: failed-read counter, which channel, jump rejections (> 3°, `config.h:180`), five consecutive failures stop the flow (`:183`).
- Electrical: scope SDA/SCL at the encoder end — rise times (expect ~0.3–0.4 µs), glitches coinciding with motor PWM edges; cable routing next to motor cables; pull-ups fitted on that channel.
- Bus stuck low? Check for SDA held low after a timeout; implement 9-clock recovery (planned, not implemented; only a 50 ms `Wire.setTimeOut`).
- Mechanical: connector/solder joint flexing with the joint (wires soldered into boards), magnet status bits.
- Mitigations: slower clock, stronger pull-ups (≥ 1 kΩ), shielding, separate routing, differential extender.

**Follow-ups:**
- What is the I²C bus-recovery procedure exactly?

**Traps:** Jumping to "replace the encoder".

## Q-ELEC-34
- level: deep
- topic: GPIO reset states
- type: concept

**Question:** Why does a GPIO's state *during reset* matter in a motor system, and how do you design for it?

**Expected answer:**
- Firmware doesn't run during reset and boot (hundreds of ms); pins sit at their reset defaults (inputs with internal pulls, e.g. GPIO4 pull-down, GPIO5/0/15 pull-up) and strapping pins are sampled.
- Any actuator or bus input connected to such a pin sees that default: here, CAN TX low = dominant bus.
- Design: external pull-ups/pull-downs to put every safety-relevant line in its inactive state (R9), transceivers with dominant time-out or standby pins, enable lines that default to safe, and confirm with a scope during reset.
- Project: R9 on the board, flash with power off, PC tools don't toggle DTR/RTS.

**Follow-ups:**
- Why is "motor disabled" not the safe default for J2?

**Traps:** Assuming pins are high-impedance and harmless at reset.

## Q-ELEC-35
- level: deep
- topic: doc inconsistencies
- type: behavioral

**Question:** If I open your wiring drawing, will it match the arm?

**Expected answer:**
- No, and say so: `robot_schematic.svg` still shows the LRS-350-24 supply, CAN on GPIO5→CTX / GPIO4→CRX (original plan), encoders on mux channels 0–2, and fuses that are not fitted.
- The truth is `firmware/include/config.h` and `WIRING.md` (netlist + as-built notes); README's "fuses on both rails" is also wrong.
- Lesson: one source of truth per fact, generated artefacts regenerated after changes; that's exactly why the PCB is generated from scripts and checked against `WIRING.md`.

**Follow-ups:**
- How would you prevent drift between drawing and netlist? (generate the drawing from the same netlist, as the PCB does)

**Traps:** Defending the drawing as current.

## Q-ELEC-36
- level: deep
- topic: bring-up mistakes
- type: behavioral

**Question:** Tell me about the bring-up night. What went wrong electrically and what did you learn?

**Expected answer:**
- First ESP32 dropped off USB after 5 s, even bare: replaced (`JOURNAL_2026-11-17_18.md:19`).
- CAN module first on "D0/D1" (flash pins on a 38-pin board), then on RX0/TX0 (USB serial): caught before damage, moved to D4/D5.
- All drivers on ID 1 saturated the bus: IDs set one at a time.
- Encoders found on channels 5–7, not 0–2, by turning each joint by hand.
- Firmware released motors at boot + USB auto-reset → J2 fell → holding rule.
- Lessons: verify pin roles before power, add nodes one at a time, measure the bus (60 Ω check), map sensors physically, "released" is not safe.

**Follow-ups:**
- What would you do differently on the next robot's bring-up?

**Traps:** Presenting it as smooth; blaming others.

## Q-ELEC-37
- level: deep
- topic: level shifting and ESD
- type: concept

**Question:** Do you need level shifting or ESD protection anywhere?

**Expected answer:**
- Level shifting: no; every logic interface is 3.3 V (SN65HVD230, TCA9548A at 3.3 V, AS5600 3.3 V variant, servo adapter logic). The CAN bus itself is differential and voltage-agnostic between 3.3/5 V transceivers. AS5600 must never get 5 V (`FIRMWARE_PLAN.md:32`).
- ESD: no dedicated protection added; the 1.5 m encoder cables to the joints are exposed and touch-able; a future board could add TVS arrays on the encoder terminals and series resistors on SDA/SCL; CAN transceivers have built-in bus-pin ESD ratings.
- Honest: not considered in v0.5.

**Follow-ups:**
- Where would you place the TVS and why near the connector?

**Traps:** Claiming the ESP32 is 5 V tolerant.

---

# Questions — Mechanics and project overview

## Q-MECA-01
- level: basic
- topic: kinematic layout
- type: concept

**Question:** Describe the kinematic structure of your arm. Which axes are parallel, and what kind of wrist does it have?

**Expected answer:**
- 6R anthropomorphic arm: J1 vertical base rotation, J2 shoulder and J3 elbow with parallel horizontal axes, J4 forearm roll, J5 wrist pitch, J6 tool roll.
- Link lengths from the CAD: shoulder 246.68 mm above the base underside, L1 200 mm (J2 to J3), L2 236.5 mm (J3 to wrist centre), L3 100.7 mm (wrist centre to flange), reach 537 mm (`tools/cinematique.py:28-31`).
- Near-spherical wrist, but the J4/J6 axis is offset 12.81 mm sideways along the J2 axis (`DECALAGE_LATERAL`, `cinematique.py:32-37`), which the inverse kinematics accounts for.

**Follow-ups:**
- Why does a spherical wrist simplify inverse kinematics?
- How did you find the 12.81 mm offset, and what error did it cause before it was modelled?

**Traps:** Claiming a perfect spherical wrist; giving the October link lengths (200/200/100) instead of the CAD values.

## Q-MECA-02
- level: basic
- topic: actuators per joint
- type: numbers

**Question:** What drives each joint, and what are the reduction ratios?

**Expected answer:**
- J1: NEMA 17 + MG17 10:1 planetary + GT2 belt 40T to 145T: 10 × 145/40 = 36.25.
- J2: NEMA 23 56 mm + EG23 50:1 planetary + HTD3M 30T to 53T: 50 × 53/30 = 88.33.
- J3: NEMA 23 + 10:1 planetary + HTD3M 20T to 72T: 10 × 72/20 = 36.
- J4 to J6: Feetech ST3215 bus servos, direct on the horn (J5 is servo ID 6, J6 is ID 5).
- Values in `firmware/include/config.h:50-52`, with the derivation in the comments above.

**Follow-ups:**
- What joint speed does 60 rpm at the motor give on each axis? (9.9, 4.1, 10 °/s)
- Why is J2's ratio so much higher than J3's?

**Traps:** Quoting the old 42-tooth pulley (ratio 70) or the encoder-measured 37.8 for J3.

## Q-MECA-03
- level: basic
- topic: materials
- type: design-choice

**Question:** Why PETG for the printed parts and not PLA? Where is TPU used?

**Expected answer:**
- PETG: tougher (yields before cracking), better layer adhesion, glass transition around 80 °C versus 55 to 60 °C for PLA, so less creep near warm motors holding load.
- PLA was used for the October casings and was retired (`mechanics/3dprint/_ancien_2026-10/pla/`); the casings became one-piece PETG on 2026-11-10.
- Stiffness comes from 5 mm aluminium core plates, so PETG's lower modulus matters less.
- TPU: four Ø26 × 6 mm feet under the electronics plate (grip, damping).

**Follow-ups:**
- What would you use if PETG creep became a problem? (PETG-CF, PA-CF, metal inserts and spacers)
- Which printed parts are the most critical for creep in your arm?

**Traps:** Saying PETG is stiffer than PLA (it is not); ignoring temperature.

## Q-MECA-04
- level: basic
- topic: bearings
- type: design-choice

**Question:** Which bearings did you use and why those?

**Expected answer:**
- 6708-2RS thin-section (40 × 50 × 6) in pairs on J2, J3, J4, J5: large diameter for moment stiffness in little width, cheap, several given by a teacher (`BOM.md:28`).
- J1: two SKF 30213 tapered roller bearings, back to back, preloaded by 5 × M8: they take the arm weight and the overturning moment together; salvaged, oversized.
- Tensioners: 3 × 6804 in the J2 eccentric idler, 2 × 608 for the J3 idler.
- J6: 6708 per the assembly guide, 6906 per the reprint log of 2026-11-08: check on the arm.

**Follow-ups:**
- Why do the bearings come in pairs, and how is the preload set on J3?
- Why are tapered rollers mounted in opposition?

**Traps:** Not knowing the conflict on J6; claiming the bearings are sized by calculation (they were chosen and salvaged, not computed).

## Q-MECA-05
- level: basic
- topic: printing rules
- type: design-choice

**Question:** You have a rule "45° chamfers, never fillets, on bed-side edges". Why?

**Expected answer:**
- A fillet on a bottom edge starts tangent to the bed: its first layers overhang almost horizontally and cannot print without support; they curl or droop.
- A 45° chamfer respects the usual 45° overhang limit and prints clean; it also hides elephant's foot.
- Applied to the one-piece biceps and forearm casings and the TPU feet (`mechanics/REPRINT_LOG.md:15, 17, 25`); rule in `LLM_HANDOFF_firmware/CLAUDE.md:17`.
- Fillets stay fine on top-side edges.

**Follow-ups:**
- And why supports in counterbores that open towards the bed?
- How do you print a precise bearing pocket?

**Traps:** "Chamfers are stronger" as the only reason.

## Q-MECA-06
- level: basic
- topic: heat-set inserts
- type: concept

**Question:** How are printed parts screwed together? How do you choose a screw length?

**Expected answer:**
- Brass heat-set inserts everywhere: 147 M3 (hole Ø4.0 × 6.7) and 25 M4 (Ø5.6 × 9.1) (`ASSEMBLY_GUIDE.md:40-41`), set perpendicular before assembly and left to cool.
- Rule: the screw goes from the head seat to about 1 mm before the bottom of the insert hole (hole = insert length + 1 mm), with at least 3 mm (M3) or 4 mm (M4) engaged (`ASSEMBLY_GUIDE.md:17`).
- Inserts survive repeated assembly and spread the load better than threads in plastic.

**Follow-ups:**
- What happens to preload in a bolted joint through PETG over time?
- Example where the rule failed? (bearing holder: M3 × 30 engages 2.5 mm, M3 × 35 bottoms out, so cut to 33 mm)

**Traps:** Saying self-tapping screws into PETG would be equivalent.

## Q-MECA-07
- level: basic
- topic: laser-cut plates
- type: design-choice

**Question:** Why combine laser-cut aluminium plates with printed casings?

**Expected answer:**
- Aluminium (E ≈ 70 GPa) is about 35 times stiffer than PETG (≈ 2 GPa), does not creep, and holds bearing seats and gearbox flanges flat and aligned.
- Printed casings give shape and close the volume; 22 × M3 bolt the biceps casing to its plate.
- Laser cutting is cheap and accurate; the lab's machine stops at 5 mm, so the 10 mm base top plate becomes two 5 mm plates (`2026-11-23_03_...md`).
- Biceps and forearm plates are aluminium; some others were still MDF or wood at the time (photo shows a wooden base top).

**Follow-ups:**
- What would a fully printed link need to match the stiffness?
- Why is the electronics plate earthed?

**Traps:** Claiming all plates are aluminium today.

## Q-MECA-08
- level: intermediate
- topic: belt length
- type: whiteboard

**Question:** Compute the length of the J1 belt from the pulley tooth counts and the centre distance.

**Expected answer:**
- Pitch diameters: d = z p/π. GT2 (p = 2 mm): 40T → 25.46 mm, 145T → 92.31 mm.
- L ≈ 2C + (π/2)(D + d) + (D − d)²/(4C) with C = 153.8 mm: 307.6 + 185.0 + 7.3 = 499.9 mm, matching the 500 mm belt (`ASSEMBLY_GUIDE.md:33`).
- For J3 (HTD3M, 20T/72T, C = 115 mm): 373.4 mm without idler, the 375 mm belt leaves about 1.6 mm for the idler.

**Follow-ups:**
- Why does an idler on the slack side help?
- How many teeth are in mesh on the 40T pulley, and why does it matter?

**Traps:** Using outside diameter instead of pitch diameter; forgetting the (D − d)²/4C term.

## Q-MECA-09
- level: intermediate
- topic: ratio consequences
- type: numbers

**Question:** What does a 36.25 ratio buy you on J1, and what does it cost?

**Expected answer:**
- Torque × η R at the joint; speed ÷ R (60 rpm → 9.93 °/s); motor encoder resolution at the joint 360/(16384 × 36.25) = 0.0006°.
- Rotor inertia reflected as R² J_rotor; arm inertia seen by the motor divided by R².
- Gearbox backlash divided at the joint by the belt ratio (3.625), belt backlash not divided.
- Cost: low top speed, more stages (backlash, compliance), belt tension hardware.

**Follow-ups:**
- Where would you put the backlash-critical stage: first or last?
- What is the joint resolution of the AS5600 compared to the motor encoder?

**Traps:** Saying the high ratio removes backlash.

## Q-MECA-10
- level: intermediate
- topic: ratio verification
- type: behavioral

**Question:** Tell me about the J3 reduction ratio.

**Expected answer:**
- At bring-up the ratio was measured with the joint encoder over a short travel: 37.9, then 37.8 over 3 motor turns (`FIRMWARE_PLAN.md:266, 289`).
- With 37.8 the first demo stopped at move 15: 7.12° motor/encoder disagreement on a 95° move (`FIRMWARE_PLAN.md:535-536`).
- The design value 10 × 72/20 = 36 was in the assembly guide; Jibs remembered 72 teeth. Switching to 36 dropped corrections from 7-8° to 2.4-2.6° (`FIRMWARE_PLAN.md:550-551`); the full sweep found 36.06.
- Lesson: ratios are mechanical facts, take them from the design (CAD tooth counts); a short measurement with a far magnet is dominated by encoder error (1 count = 0.088°).

**Follow-ups:**
- Why does a measurement over a long sweep give a better ratio?
- How do you know the CAD ratios are right? (full sweep on 2026-11-24: J1 36.22 vs 36.25, J3 36.06 vs 36; J2 87-89 at bring-up vs 88.33; a wrong gearbox ratio would show as a percent-level slope error, none seen)

**Traps:** Blaming only the AI; claiming the ratio was "calibrated" at 37.8 correctly.

## Q-MECA-11
- level: intermediate
- topic: encoder magnets
- type: concept

**Question:** How are the AS5600 magnets mounted, and what went wrong with their distance?

**Expected answer:**
- Diametral Ø4 × 2 mm magnets in printed carriers that turn with the joint: J1 spacer, J2 cap on the shaft end, J3 in the bearing preload cap; sensor boards on fixed printed brackets; target gap ≈1.5 mm.
- History: AGC 128 (too far, J1 gap 8 mm) → holders +2 mm (J1 +5) → AGC 2 to 7 (too close, J2 almost touching) → shorter holders → J3 AGC 72; J1 and J2 still too close (`REPRINT_LOG.md:31-79`, `A_FAIRE.md:17`).
- Physics: field falls very steeply with distance (dipole ~1/d³), so a millimetre swings the AGC between extremes.
- Pockets had to grow from Ø4.0 to Ø4.25 because printed holes come out small.

**Follow-ups:**
- What does the AGC not tell you? (centring and tilt, which dominate accuracy)
- How would you design the mount next time? (adjustable: thread, slots, shims; Ø6 magnet)

**Traps:** "Low gain means too far" (it is the opposite); claiming gap is what sets accuracy.

## Q-MECA-12
- level: intermediate
- topic: tensioning
- type: design-choice

**Question:** How is each belt tensioned?

**Expected answer:**
- J1: motor on a slider in slots, pulled by two M4 × 40 rods from an anchor, then locked (`ASSEMBLY_GUIDE.md:175-176`).
- J2: eccentric cam idler, Ø36 roller on 3 × 6804, 5 mm eccentricity, path 338.6 to 345.8 mm, locked by one M4 × 45 (`ASSEMBLY_GUIDE.md:184-185`).
- J3: two stacked 608 bearings on an M8 axle in a slot.
- Note: HTD3M belts come in 3 mm steps; the BOM lists a 113T (339 mm) belt for J2.

**Follow-ups:**
- What does belt pre-tension do to joint stiffness?
- Pros and cons of an eccentric idler versus a sliding motor.

**Traps:** Saying tension does not affect stiffness.

## Q-MECA-13
- level: intermediate
- topic: gravity torque
- type: whiteboard

**Question:** Derive the gravity torque on J2 with the arm stretched horizontally and size the motor.

**Expected answer:**
- T_J2 = g [m1 L1/2 + m2 (L1 + L2/2) + mw (L1 + L2) + mp (L1 + L2 + L3)].
- Masses are not measured (CAD materials wrong, `geometrie_cad.json:1978`); with the October assumptions 1.5 / 1.0 / 0.8 kg (`REQUIREMENTS.md:36`): 1.47 + 3.12 + 3.43 ≈ 8.0 N·m; +0.5 kg payload ≈ 10.7 N·m.
- Motor side: T/(η R) = 8.0/(0.8 × 88.33) ≈ 0.11 N·m, against typical 1.0 to 1.3 N·m holding for a 56 mm NEMA 23: about 10× static margin (label not in the repo).
- Dynamic torque at the used ramp (5.3 °/s² at J2, J ≈ 0.27 kg·m²) ≈ 0.025 N·m: negligible.

**Follow-ups:**
- Same for J3 (≈3.0 N·m, 0.1 N·m at the motor).
- Where is the J3 motor mass, and how does it change T_J2?

**Traps:** Presenting assumed masses as measured; forgetting efficiency; forgetting the gearbox output rating.

## Q-MECA-14
- level: intermediate
- topic: torque-speed
- type: concept

**Question:** Why does a stepper lose torque at high speed?

**Expected answer:**
- Per phase v = R i + L di/dt + k_e ω sin(N_r θ); electrical frequency ω_e = 50 ω_m for a 1.8° motor.
- At speed, the impedance √(R² + (ω_e L)²) grows and the back-EMF k_e ω subtracts from the bus voltage, so the driver cannot force the rated current: I_max ≈ (V − k_e ω)/|Z|.
- Torque flat up to the corner speed, then falls roughly as 1/ω; higher bus voltage, lower inductance motors push the corner up.
- A closed-loop FOC driver is still bounded by the bus voltage.

**Follow-ups:**
- What motor data would you need to predict the corner speed of your J2? (current, R, L, holding torque)
- What is mid-band resonance in open-loop steppers?

**Traps:** "The driver limits the speed" without physics; confusing holding torque with pull-out torque.

## Q-MECA-15
- level: intermediate
- topic: no brake
- type: design-choice

**Question:** What happens when you cut the power, and why? What would you change?

**Expected answer:**
- J2 and J3 fall: no brake, planetary gearboxes at these ratios are back-drivable, no counterweight or spring (`GUIDE_UTILISATION.md` section 2).
- It shaped the safety rules: holding rule, support the arm before cutting 24 V or flashing.
- Options: spring or gas-spring counterbalance on J2, counterweight (move the J3 motor behind J2), spring-applied brake on J2, self-locking worm (efficiency, backlash), gravity feed-forward.
- The E-stop has never been tested on purpose.

**Follow-ups:**
- How does a zero-length spring balance a link at every angle?
- Which option fits a 2-week redesign?

**Traps:** Claiming the gearboxes are self-locking.

## Q-MECA-16
- level: intermediate
- topic: backlash measurement
- type: concept

**Question:** How did you measure backlash, and what are the numbers?

**Expected answer:**
- `tools/balayage_encodeurs.py`: each of J1 to J3 swept over its range in small steps, forward and backward, recording motor position and joint encoder; backlash = difference between directions, encoder accuracy = residual after a linear fit, ratio = slope.
- 2026-11-24: J1 1.73° (0.97 to 2.10), J3 0.22° (0.03 to 0.48), J2 about 3° seen as a step when the arm crosses vertical because gravity holds the backlash on one side (`README.md:188-192`).
- The average of both directions cancels backlash to first order and leaves encoder error.

**Follow-ups:**
- Why does J2 not show its backlash as a forward/backward difference?
- Where is J1's backlash likely located?

**Traps:** Confusing backlash and compliance; claiming J2's 3° is all gearbox.

## Q-MECA-17
- level: intermediate
- topic: tolerances
- type: numbers

**Question:** What fits did you use for bearings and magnets in printed parts, and why?

**Expected answer:**
- 6708: pocket Ø50.25 for a 50 mm outer ring, journal Ø39.8 for a 40 mm bore, inner-ring lip Ø42.75 (`ASSEMBLY_GUIDE.md:163`).
- Magnet pocket Ø4.0 → Ø4.25 because the magnet did not fit (`REPRINT_LOG.md:18-21`); M4 nut pocket 8.40 → 8.15 because nuts turned (`REPRINT_LOG.md:47`).
- Printed internal diameters come out 0.1 to 0.3 mm small (line width, facets, shrinkage); compensate in the CAD or ream.

**Follow-ups:**
- How would you make these fits repeatable across printers?
- Why does the lip bear only on the inner ring?

**Traps:** Giving ISO fit classes as if they applied to FDM.

## Q-MECA-18
- level: intermediate
- topic: J1 oscillation facts
- type: debugging

**Question:** The base wobbles when it turns slowly with the arm stretched. What do you check, in what order?

**Expected answer:**
- Characterise: 6.5 to 7 Hz, 3 to 6.5 °/s, frequency independent of speed, amplitude proportional to speed, absent arm vertical, motor moves about half as much as the joint (`JOURNAL_2026-11-24_25.md:29-35`).
- Rule out cheap software causes with data: PC cadence (20.0 ms), playback delay (80/100/120 ms same), velocity rounding.
- Rule out torque: current 1600 → 3000 mA, no change.
- Visible mechanics: belt tension, tooth jumping, friction, play by hand (done by Jibs, all fine).
- Then loop gains one at a time (J1 tracking gain to 0 and 3, slow correction to 0, driver damping), `FLUX_ACCELERATION = 0`, and only then avoid the band or filter the setpoint (`A_FAIRE.md:9-13`).

**Follow-ups:**
- Why one change per flash and two passes per setting?
- What does "mechanics ruled out" really cover?

**Traps:** Jumping to "tune the PID" without the vertical/stretched comparison.

## Q-MECA-19
- level: deep
- topic: resonance
- type: whiteboard

**Question:** Estimate the stiffness of the J1 drive train from the oscillation frequency.

**Expected answer:**
- Single-mode model: f = (1/2π)√(k/J), so k = J (2πf)².
- J about J1 with the arm stretched ≈ Σ m r² = 1.5 × 0.1² + 1.0 × 0.318² + 0.8 × 0.4365² ≈ 0.27 kg·m² (assumed masses).
- f = 6.75 Hz → k ≈ 0.27 × 42.4² ≈ 480 N·m/rad ≈ 8.4 N·m/°.
- Plausibility: belt and gearbox output see only the last-stage ratio squared (3.625² ≈ 13), giving a few hundred to a thousand N·m/rad; the motor's own stiffness reflected through 36.25² is far stiffer. So a 5 to 10 Hz mode is expected for this architecture.
- Folding the arm cuts J several-fold, raising f, consistent with "absent arm vertical".

**Follow-ups:**
- To double the frequency, by how much must k rise? (4×)
- Check: ripple amplitude if the joint nearly stops each cycle? (v/(2πf) = 0.071° at 3 °/s, measured 0.062 to 0.125°)

**Traps:** Presenting the stiffness as measured; forgetting that J scales with r².

## Q-MECA-20
- level: deep
- topic: mechanical vs control
- type: debugging

**Question:** Is the J1 oscillation a mechanical or a control problem? Defend your answer.

**Expected answer:**
- Both: the mechanism is a torsional resonance of the stretched arm on a compliant drive (pose-dependent frequency, both motor and joint move).
- Something sustains it: candidates are the ESP32 tracking loop (speed sent swings 15 to 21 rpm, `JOURNAL_2026-11-24_25.md:69`), the driver's internal loop (half the amplitude is at the motor), friction of the preloaded tapered bearings at low speed (fades above 7.5 °/s), and backlash in the J1 gearbox (1.73°) inside the loop.
- Not torque (current change did nothing), not PC timing.
- Fix space: stiffer belt/gearbox, less inertia, driver damping, notch filter, avoid the speed band.

**Follow-ups:**
- Why does classic stick-slip usually change frequency with speed, and what does a constant frequency suggest?
- How would you measure the open-loop frequency response of J1?

**Traps:** "Mechanics was checked, so it's control": the hand check excluded only visible defects.

## Q-MECA-21
- level: deep
- topic: J2 at 150 rpm
- type: debugging

**Question:** J2 dropped during fast 45° jog steps at 150 rpm in loaded poses, but held at 60 rpm. What are the candidate causes and how do you discriminate?

**Expected answer:**
- Static margin is large (≈0.11 N·m needed vs ≈1 N·m class motor) and dynamic torque is negligible, so not simply "too weak".
- Driver protection/reset: stall or position-error protection releasing the shaft; the J2 counter shifted twice by ≈46° (11.2 motor turns ≈ one 45° step of 11.04 turns) and came back within 1°, which fits a board losing its count, not a slip (`FIRMWARE_PLAN.md:378`). Check: read the "Protect" setting, log board restarts.
- Torque-speed collapse if the salvaged motor is high-inductance: read the label (I, R, L), compute the corner speed at 24 V.
- Mechanical slip downstream: witness marks.
- Mitigation in place: everything capped at 60 rpm (`config.h:82-91, 117-119`).

**Follow-ups:**
- Why was the current ceiling raised to 5200 mA and what is the thermal risk?
- What test would you run, safely, to find the speed limit?

**Traps:** Stating a cause as established; forgetting that the faster speed was added without a load test.

## Q-MECA-22
- level: deep
- topic: J2 slip
- type: debugging

**Question:** During a sweep, the shoulder dropped 9.6° in about a second while the motor counter did not move. Where can that happen, and how do you find it?

**Expected answer:**
- Between the motor encoder and the joint encoder: gearbox output, 30T pulley on its shaft, belt jump, 53T PETG pulley, clamp collar on the Ø20 shaft, shaft to biceps.
- One tooth on the 53T pulley is 360/53 = 6.79°; 9.6 ≈ 6.79 + ≈2.8° backlash, so one tooth jump is arithmetically possible, but a jump is sudden and this took a second.
- Friction clamp estimate T ≈ μ 2πF r: with μ 0.2, F 0.5 to 1 kN per screw (PETG-limited), r 10 mm → 6 to 13 N·m, same order as the ≈8 to 10 N·m gravity load: a creeping printed clamp on a smooth shaft is credible.
- Find it: paint-pen witness marks across every interface; then make the joint positive (flat, key, metal collar).
- Status: belt and pulleys checked, nothing found; treated as a one-off, stop and record if it recurs (`A_FAIRE.md:18`).

**Follow-ups:**
- Does the shaft have a flat or a key? (must know from the CAD)
- Why did the firmware not catch it? (rest monitor only, 500 ms; sweep now stops on slip)

**Traps:** Saying "belt checked, so not mechanical".

## Q-MECA-23
- level: deep
- topic: backlash location
- type: whiteboard

**Question:** J1 shows 1.73° of backlash at the joint. If it were all in the 10:1 gearbox, how much would that be at the gearbox output? What do you conclude?

**Expected answer:**
- Backlash of a stage is divided at the joint by the ratio of the stages after it: 1.73° × 145/40 = 6.3° at the gearbox output.
- A healthy budget planetary is usually well under 1° at the output, so either the salvaged gearbox is badly worn or much of the backlash is elsewhere (pulley on shaft, printed pulley on its hub).
- Same for J3: 0.22 × 3.6 = 0.8° (healthy); J2: ≈3 × 1.77 ≈ 5.3° (likely partly belt compliance under a load that flips at vertical).
- Test: lock the joint, rock the motor-side pulley with a dial indicator.

**Follow-ups:**
- Why does the motor encoder see gearbox backlash?
- How would compliance appear differently from backlash in the sweep?

**Traps:** Multiplying instead of dividing; treating all of J2's 3° as clearance.

## Q-MECA-24
- level: deep
- topic: belt compliance
- type: whiteboard

**Question:** Estimate how much the J2 belt stretches under the gravity load.

**Expected answer:**
- Tension difference ΔF = T/r with r = 53 × 3/(2π) = 25.3 mm: 8 N·m → 316 N.
- Span stretch Δx = ΔF ℓ/EA with ℓ ≈ 107 mm, EA assumed 30 to 60 kN for a 20 mm HTD3M (take the real specific stiffness from the datasheet).
- Δθ = Δx/r ≈ 0.6° to 2.6° depending on EA and on whether pre-tension lets both spans share the load.
- So belt compliance can explain a good part of J2's apparent backlash, and it grows with payload.

**Follow-ups:**
- How do pre-tension, belt width and span length change this?
- Would a steel-cord belt help?

**Traps:** Presenting the EA value as known.

## Q-MECA-25
- level: deep
- topic: creep and preload
- type: concept

**Question:** Where is PETG in a preload or friction path in your arm, and why does that matter?

**Expected answer:**
- J1: the 5 × M8 preload of the 30213 pair clamps through the printed 145T pulley.
- J2: printed clamp collar on the machined shaft transmits the shoulder torque by friction.
- Bearing preload caps on J3, J4, J5; every insert joint.
- PETG creeps under constant stress: preload relaxes, friction capacity drops, play appears.
- Mitigations: metal spacers in clamped stacks, washers, positive (shape) torque transmission, re-check preloads after some days.

**Follow-ups:**
- Which of these would you change first and how?
- How would you detect preload loss early?

**Traps:** "PETG doesn't creep at room temperature".

## Q-MECA-26
- level: deep
- topic: wrist sizing
- type: numbers

**Question:** Is the wrist strong enough? What payload can it carry?

**Expected answer:**
- ST3215 stall 30 kg·cm ≈ 2.94 N·m at 12 V, stall current 2.7 A (`software/research/st3215.md:142`); continuous use roughly a third of stall, ≈1 N·m (unverified assumption).
- J5 with the tool horizontal: 0.5 kg at 0.1 m = 0.49 N·m plus J6 servo and flange.
- October analysis: continuous wrist payload ≈0.5 to 0.8 kg unless J5 gets a reduction or an STS3250 (`OPEN_QUESTIONS.md:26`); payload never measured; no gripper yet.

**Follow-ups:**
- How would you add a 2:1 stage on J5 and what range would you lose?
- Why do the joints have their own bearings instead of loading the servo shaft?

**Traps:** Quoting stall torque as usable torque.

## Q-PROJ-01
- level: basic
- topic: elevator pitch
- type: behavioral

**Question:** Tell me about your project in two minutes.

**Expected answer:**
- What: six-axis arm built from scratch this semester (mechanics, electronics, two firmwares, planner, web app with 3D twin).
- Key choices: steppers + planetary + belt on J1 to J3 with closed-loop drivers on CAN, bus servos on the wrist, dual encoders on J1 to J3, safety in the firmware.
- One hard problem with data (jitter investigation, J1 oscillation, or the J2 fall and holding rule).
- Process: AI agent for code under written rules, simulation and tests first, journals.
- Honest status and next step.

**Follow-ups:**
- What part are you proudest of?
- What would you remove if you started again?

**Traps:** Listing features without a problem and a decision; overselling (e.g. claiming millimetre accuracy).

## Q-PROJ-02
- level: basic
- topic: specs
- type: numbers

**Question:** Give me the main specs: reach, speed, accuracy, payload.

**Expected answer:**
- Reach 537 mm from shoulder to flange, shoulder 246.68 mm high.
- Speeds capped deliberately: 9.4 / 3.85 / 9.5 °/s on J1 to J3 (60 rpm motor minus 5 %), 33 °/s wrist (`README.md:221`).
- Tracking error < 1° on every axis on the reference square sequence.
- Accuracy, repeatability and payload: **not measured** (no external measurement yet, `README.md:225-227`).

**Follow-ups:**
- How would you measure repeatability cheaply?
- What limits the speed today?

**Traps:** Converting joint errors into "accuracy" without an external reference.

## Q-PROJ-03
- level: basic
- topic: architecture
- type: whiteboard

**Question:** Draw the system architecture.

**Expected answer:**
- Browser (React, three.js) ↔ WebSocket ↔ PC server (FastAPI: planner, kinematics, collisions, 50 Hz setpoints) ↔ two USB serial links.
- ESP32 main: CAN to 3 MKS drivers (J1 to J3), I²C via TCA9548A to 3 AS5600.
- Waveshare ESP32 board: half-duplex 1 Mbit/s bus to 3 ST3215.
- Simulated arm with the same protocol; three control layers (PC plan, board tracking, driver loops).

**Follow-ups:**
- Why two boards? (servo adapter not arrived; single ESP32 is the target)
- Where are the safety checks?

**Traps:** Putting safety on the PC only.

## Q-PROJ-04
- level: basic
- topic: timeline
- type: numbers

**Question:** How long did it take, and what were the milestones?

**Expected answer:**
- October: CAD, BOM, software spec (later archived).
- Early to mid-November: printing, assembly, reprints, machined shoulder shaft.
- 17-18 Nov night: bring-up from zero code to six axes and a 20-move demo.
- 21 Nov web app in simulation; 24 Nov on the real arm; 24-25 Nov jitter investigation; 25 Nov PCB ordered, repo cleaned and pushed.

**Follow-ups:**
- What took longer than planned?
- What did you cut?

**Traps:** Implying the git history covers the whole project (it starts 2026-11-18).

## Q-PROJ-05
- level: intermediate
- topic: AI usage
- type: behavioral

**Question:** You used an AI agent. What exactly did it do, and what did you do?

**Expected answer:**
- Claude Code wrote most of the code (both firmwares, PC tools, web app, tests) and first drafts of docs, in conversation.
- A second agent session ("Cowork") audited docs, exported STL/DXF and meshes, and executed CAD edits in Fusion at Jibs' request, with backups (`REPRINT_LOG.md:79`).
- Jibs: concept, original CAD, sourcing, printing, assembly, wiring, every decision, every hardware test; zeros, limits and directions by hand and eye.
- Controls: written rules loaded every session, firmware-side safety, tests and simulator, journals including the agent's mistakes.

**Follow-ups:**
- Show me one piece of generated code you rejected or changed, and why.
- Would you trust it to tune a controller alone?

**Traps:** Hiding the CAD-side agent; or the opposite, being unable to explain the code.

## Q-PROJ-06
- level: intermediate
- topic: safety rules
- type: behavioral

**Question:** Tell me about the shoulder falling at bring-up and what you changed.

**Expected answer:**
- Opening the USB port resets the ESP32; the first firmware released all motors at start-up, so starting the jog tool dropped J2 (`JOURNAL_2026-11-17_18.md:41`).
- For a gravity-loaded axis, "free" is not a safe state. New holding rule: a powered motor is always held, the firmware never releases on its own, on error it stops and holds, release is an explicit per-axis order (`FIRMWARE_PLAN.md:335-365`).
- Written into the project rules and all docs; the servos are now locked at boot on their current position.

**Follow-ups:**
- When is "torque off" the right fault reaction?
- What remains unsafe? (power cut, E-stop: no brake)

**Traps:** Blaming the tool without stating the design lesson.

## Q-PROJ-07
- level: intermediate
- topic: human in the loop
- type: behavioral

**Question:** Give an example where you caught something the software missed.

**Expected answer:**
- 2026-11-24: the encoders reported a perfect zero; Jibs saw the arm was not straight. The J2 zero was 25° off; a sweep launched from there would have pushed the shoulder to about 119° real.
- Fix: zeros redone by hand; the sweep script gained a "go to zero and wait" mode; the procedure now requires a visual check of the zero before any sweep (`.claude/skills/zeros-et-limites/SKILL.md`).
- Second example: Jibs rejected the "transmission slipping" diagnosis for the 46° counter shift; the test proved him right.

**Follow-ups:**
- Why can a wrong zero not be seen in any reading?
- What could cause the zero to move by 25°?

**Traps:** Claiming the software would have caught it.

## Q-PROJ-08
- level: intermediate
- topic: documentation discipline
- type: design-choice

**Question:** How did you keep track of state across sessions and two machines?

**Expected answer:**
- Ranked sources of truth: `config.h` for settings, board memory for zeros/limits (guide as backup), Fusion for mechanics, `A_FAIRE.md` as the only to-do, dated journals for history.
- Handoff notes and Cowork update notes; reprint log with Fusion backup names; print tracking files.
- Seven skills that load procedures when a task comes up; written conflicts instead of silent fixes.

**Follow-ups:**
- What went wrong with the Drive as a git working copy? (`.conflict` copies)
- What would you do on a team?

**Traps:** "I kept it in my head."

## Q-PROJ-09
- level: intermediate
- topic: telemetry-driven debugging
- type: debugging

**Question:** The arm "trembles" on straight lines. Walk me through how you investigated.

**Expected answer:**
- Logged a line per 20 ms cycle on the PC (setpoint, measurement, error per axis) and a diagnostic line per firmware cycle (motor vs joint).
- Reduced logs with small scripts (`tools/diagnostic_flux/`) to ripple, real stops, lag, dominant frequency.
- Cleared: PC period (20.0 ms, p99 20.6), playback delay, J2 and J3.
- Fixed: wrist stop-and-go by raising servo Kp (J5 64, J6 96).
- Isolated: J1 at 6.5 to 7 Hz, arm stretched only.
- Rule: one change per flash, two passes, < 15 % differences are noise.

**Follow-ups:**
- What metric mistake was made and corrected? (stops counted sensor resolution)
- Why did the "anti stick-slip" fix get reverted?

**Traps:** Describing trial and error without measurements.

## Q-PROJ-10
- level: intermediate
- topic: retraction
- type: behavioral

**Question:** Tell me about a conclusion you had to retract.

**Expected answer:**
- The first "stop" metric counted a frozen reading as a stop even at low speed, where it is just sensor resolution (0.088°); a whole evening of conclusions on J2 and J3 was wrong.
- Redefined: frozen ≥ 80 ms while the setpoint moves > 3 °/s; earlier runs recomputed; retraction written in the journal (`JOURNAL_2026-11-24_25.md:38, 53`).
- Also: an anti stick-slip fix improved mean error but raised J5 real stops from 8 to 36; it was neutralised.

**Follow-ups:**
- How do you validate a metric before trusting it?
- What did that teach you about optimising an average?

**Traps:** Saying nothing was ever wrong.

## Q-PROJ-11
- level: intermediate
- topic: testing strategy
- type: design-choice

**Question:** How do you test software that drives hardware you cannot break?

**Expected answer:**
- A simulated arm that speaks the same serial protocol, used by the web app and tests; serial link tested through a pseudo-terminal.
- 46 tools tests and 41 web app tests: kinematics round trip on 2000 poses, planner limits, sequence parser, collision detector against an independent CAD map, sweep on a simulated arm with known backlash.
- They prove self-consistency, not that the model matches the arm; that is what bench checks are for (`README.md:236-238`).

**Follow-ups:**
- Which hardware behaviour does the simulator not capture?
- What bug did tests catch before hardware?

**Traps:** Claiming tests prove the arm is accurate.

## Q-PROJ-12
- level: intermediate
- topic: decision under uncertainty
- type: behavioral

**Question:** J2 slipped once and you could not find why. What did you decide and why?

**Expected answer:**
- Checked belt tension and pulleys: nothing abnormal.
- Decision (Jibs, 2026-11-25): treat it as a one-off and keep working on J2 (limits, sweep, calibration), but stop and record angle and load if it recurs (`A_FAIRE.md:18`).
- Safety net: the sweep script now stops on a slip; motor/encoder divergence is monitored; speeds capped.
- Next cheap step: witness marks on every interface.

**Follow-ups:**
- When would you stop using the arm instead?
- How would you make the next occurrence diagnose itself?

**Traps:** Either ignoring it or freezing all work on it.

## Q-PROJ-13
- level: deep
- topic: what you would do differently
- type: behavioral

**Question:** If you started again, what would you change?

**Expected answer:**
- Weigh parts and read motor/gearbox labels first; size torque and resonance in the design phase.
- Adjustable magnet mounts, Ø6 magnets.
- No friction joints through printed parts on loaded axes; metal spacers in preload stacks.
- Counterbalance or brake on J2.
- Stiffer J1 drive.
- One controller from the start.
- A written test ladder (hold test, E-stop test, speed ramp) before the first motion; external ground truth for accuracy.

**Follow-ups:**
- Which one would have saved the most time?
- Which would you still not do on a student budget?

**Traps:** Generic answers ("better planning") without a concrete incident behind them.

## Q-PROJ-14
- level: deep
- topic: open problems
- type: behavioral

**Question:** What does not work yet, and how do you present that?

**Expected answer:**
- J1 oscillation (characterised, causes narrowed, fix in progress); J1 and J2 magnets too close; J2 limits to re-check; J2 slip unexplained; no absolute accuracy or payload figure; E-stop never tested; carrier board not received.
- Framing: every claim is measured and traceable to a file; what is not measured is listed; each open point has a next experiment.

**Follow-ups:**
- Which open point worries you most from a safety point of view?
- What would you do in the first day back on the bench?

**Traps:** Hiding open points, or listing them without a plan.

## Q-PROJ-15
- level: deep
- topic: requirements vs reality
- type: design-choice

**Question:** Your October design specified one ESP32, a binary protocol and a daemon. You built something else. Why?

**Expected answer:**
- The October spec was written before any code; reality changed it: the servo adapter did not arrive, so two boards coordinated by the PC; Arduino and text commands at 115200 baud were faster to bring up and debug interactively; the stream mode came later when point-to-point moves were not smooth enough.
- The spec was archived with a warning so nobody codes from it (`software/LISEZ_MOI.md`), and its hardware facts were corrected.
- Some ideas survived: timestamped setpoint queue on the board, dual encoders, limits in three layers, hold on fault.

**Follow-ups:**
- What did you lose by not following the spec?
- What would you keep from it in a v2?

**Traps:** Saying the spec was useless, or that the build follows it.

## Q-PROJ-16
- level: deep
- topic: risk with AI agents on hardware
- type: behavioral

**Question:** What are the specific risks of letting an AI agent work on a physical robot, and how did you mitigate them?

**Expected answer:**
- The agent cannot see the arm: wrong zeros, wrong directions, wrong ratios look fine in the data. Mitigation: visual checks by Jibs written into procedures.
- It proposes untested changes confidently (150 rpm jog speed, release at boot). Mitigation: no motion without explicit request, first motion of each axis validated, one change per flash.
- It can act on hardware through the serial port (flash under power, reading the port during jogging). Mitigation: flashing rules, one program per port, permission prompts that blocked an untested servo write twice.
- Safety enforced in the firmware, independent of generated PC code.

**Follow-ups:**
- Would you let it flash firmware unattended? Under what conditions?
- How do you review generated firmware for safety?

**Traps:** "It was fine because I watched it" without structural safeguards.
