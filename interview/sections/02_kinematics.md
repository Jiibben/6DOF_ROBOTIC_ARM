# Kinematics, geometry, motion planning and collisions

This section covers everything between "six joint angles" and "where the tool is in space": the frames, the geometry of the arm, forward and inverse kinematics (*cinématique directe / inverse*), the Jacobian (*jacobienne*) and singularities, the joint limits and sign conventions, the trajectory planner (*planificateur*, `webapp/serveur/planif.py`) and the collision checker (`webapp/serveur/collisions.py`). The boards never do any kinematics: they only see joint angles. Everything here runs on the PC, in Python. How the 50 Hz setpoints are then followed by the motors is in the Firmware and Streaming sections. How the encoders are read and zeroed is in the Sensors section.

Before anything else, keep this status table in mind. An interviewer will push on it.

| Item | Status |
|---|---|
| Link lengths, offsets | (b) taken from the Fusion CAD, **never measured on the real arm** |
| Forward / inverse kinematics (`tools/cinematique.py`) | (b) implemented, self-consistent (tests), **not verified against an external measurement** |
| Sign of J5 | (a) observed by Jibs on 2026-11-24 |
| Sign of J4 | (a) confirmed by Jibs on 2026-11-25 |
| Sign of J6 | (b) "on trial" (*à l'essai*) since 2026-11-24 |
| Sign of the 12.81 mm lateral offset, direction of X | (b) assumption made from the CAD, to confirm |
| Straight lines, blending, collision checking | (b) implemented, tested in simulation, used on the real arm in stream mode (*mode flux*) on 2026-11-24, but the mm accuracy of the tool path is unknown |
| Theory (DH, Pieper, DLS, calibration) | (c) general background |

## 1. Where kinematics lives in the system

```text
 tools/cinematique.py   <-- single source of truth: lengths, signs, limits, FK, closed-form IK
        |  (imported by)
        +--> tools/bras.py          (only the height guard: its own copy of the lengths)
        +--> webapp/serveur/modele.py   chain of joint frames, FK with numpy, Jacobian,
        |                               rotation-vector helpers, appearance (meshes)
        |        +--> webapp/serveur/planif.py     joint moves, straight lines, smoothing, checks
        |        +--> webapp/serveur/collisions.py point clouds of the CAD meshes, KD-trees
        |        +--> webapp/serveur/pilote.py     50 Hz loop: trajectory playback, joint
        |                                          "pursuit", Cartesian jog (DLS), go-to-point
        +--> webapp/interface/src/Scene.tsx  (receives the same chain as JSON, draws it)
```

The design rule written at the top of `webapp/serveur/modele.py:3-4` is "lengths and signs come from `tools/cinematique.py` (only source)". `webapp/serveur/reglages.py:3-5` repeats it: speeds and accelerations are in `reglages.py`, geometry is not. The 3D view receives the chain from `modele.description()` (`modele.py:213-229`), so what is drawn, what is checked for collisions and what the IK computes all come from the same numbers: "ce qui est vérifié est ce qui est dessiné" (`collisions.py:4-5`).

::: why
**Why one source file without dependencies.** `tools/cinematique.py` uses only `math` (no numpy), so it runs anywhere with plain Python 3 and can be called from the command line (`python3 tools/cinematique.py directe 0 35 45 0 40 0`, `inverse 300 0 200`). The web server imports it rather than re-deriving the geometry. When the shoulder height changed by 4 mm on 2026-11-25, one constant changed and the IK, the 3D drawing, the height guard and the collision checker all followed (the only other copy is in `tools/bras.py:53`, kept in sync by hand, a small duplication risk).
:::

## 2. Frames and rotation representations

### 2.1 Homogeneous transforms (theory)

::: theory
**Background.** A rigid-body pose is a rotation $R \in SO(3)$ (orthonormal, $\det R = +1$) plus a translation $p \in \mathbb{R}^3$. Packing them as

$$T = \begin{pmatrix} R & p \\ 0\;0\;0 & 1 \end{pmatrix}$$

turns "rotate then translate" into one matrix product: a point $x$ expressed in frame $B$ is $x_A = R_{AB}\,x_B + p_{AB}$ in frame $A$, i.e. $\tilde{x}_A = T_{AB}\,\tilde{x}_B$ with homogeneous coordinates $\tilde{x} = (x, 1)$. Chains compose by multiplication, $T_{0n} = T_{01} T_{12} \cdots T_{n-1,n}$, and the inverse is cheap: $T^{-1} = \begin{pmatrix} R^T & -R^T p \\ 0 & 1\end{pmatrix}$. The columns of $R_{AB}$ are the unit axes of frame $B$ written in frame $A$. Post-multiplying by a rotation rotates about the *current* (body) axes; pre-multiplying rotates about the *fixed* (space) axes.
:::

The project does not use 4x4 matrices literally. It keeps $R$ and $p$ separately and accumulates them, which is the same thing written out: in `modele.reperes()` (`webapp/serveur/modele.py:54-64`) each joint does `p = p + R @ origin` then `R = R @ Rot(axis, angle)`. That is exactly $T_{i} = T_{i-1}\,\mathrm{Trans}(o_i)\,\mathrm{Rot}(a_i, \theta_i)$.

### 2.2 Rotation representations and which ones the code uses

| Representation | Where in the code | Why there |
|---|---|---|
| Rotation matrix 3x3 | everywhere: `rot_z`, `rot_y`, `produit`, `transposee` in `tools/cinematique.py:75-94`; numpy in `modele.py:47-51` | Composition is a product, inverse is a transpose, no singularity. The wrist IK needs $R_{03}^T R$, which is natural with matrices. |
| ZYZ Euler angles, named yaw / pitch / roll (*lacet, tangage, roulis*) | `orientation_outil()` `cinematique.py:121-129`; `angles_outil()` and `orientation_depuis_angles()` `modele.py:119-136` | The user gives a tool direction plus a roll about it. $R = R_z(\text{lacet})\,R_y(\text{tangage})\,R_z(\text{roulis})$ is exactly that: the first two place the tool axis, the third spins about it. It is also the structure of the wrist (J4 about z, J5 about y, J6 about z), so the wrist IK is literally a ZYZ extraction. |
| Rotation vector (axis x angle, the log map of SO(3)) and Rodrigues' formula (exp map) | `vecteur_rotation()` `modele.py:93-107`, `rotation_depuis_vecteur()` `modele.py:110-116` | The "difference" between two orientations for orientation error in the jog, and geodesic interpolation of orientation along a straight line: $R(s) = R_0 \exp(s\,\hat{w})$ with $w = \log(R_0^T R_1)$. This is SLERP without quaternions. |
| XYZ Euler (three.js order, $R = R_x R_y R_z$) | `collisions._rotation_xyz()` `collisions.py:99-105`; `rot` of a mesh in `apparence.json` | Only to place a mesh inside its segment frame, copying three.js's convention so the collision checker places meshes exactly as the browser does. |
| Quaternions | not used in the Python code (three.js uses them internally) | Not needed: no long integration of angular velocity, no filtering of orientations. Matrices plus rotation vectors cover composition, error and interpolation. |

::: pitfall
**Naming trap.** The code calls the three tool angles *lacet, tangage, roulis* (yaw, pitch, roll), but the convention is **ZYZ proper Euler**, not the aeronautical roll-pitch-yaw (ZYX). If an interviewer asks "what RPY convention?", say: it is ZYZ, chosen because it matches the wrist and because "direction + roll" is what a user means by a tool orientation. Its representation singularity is tangage = 0 or 180 degrees, i.e. tool vertical, which is exactly the most common tool pose ("outil vers le bas"). The code handles it: `angles_outil()` puts everything into roll when $\sin(\text{tangage}) < 10^{-6}$ (`modele.py:124-127`), and `orientation_outil([0,0,-1])` gets yaw = `atan2(0,0)` = 0, which is well defined.
:::

The rotation vector extraction (`modele.py:93-107`) is worth knowing: angle $= \arccos\frac{\mathrm{tr}(R)-1}{2}$, axis from the skew part $R - R^T$, divided by $2\sin\theta$. That division blows up near $\theta = \pi$, so the code has a special branch (`modele.py:100-106`) that takes the axis from the diagonal, $|k_i| = \sqrt{(R_{ii}+1)/2}$, and fixes the signs from the off-diagonal terms. Near $\theta = 0$ it returns $v/2$, the small-angle limit.

### 2.3 The project's frames

- **Base frame** (`cinematique.py:18-20`): origin on the J1 axis at the **underside of the base** (*dessous de la base*); Z up; X forward, defined as "the side the arm leans towards when J2 is positive and J1 = 0"; Y to the left; millimetres. Right-handed.
- **Fusion correspondence** (`webapp/modele/geometrie_cad.json:5`): $X = z_{\text{Fusion}} - 76.72$, $Y = x_{\text{Fusion}} - 135.22$, $Z = y_{\text{Fusion}}$. Fusion is Y-up. The mapping $(x,y,z)_F \to (z,x,y)$ is a cyclic permutation, so it preserves handedness. Which Fusion side is "forward" is an **assumption** (`geometrie_cad.json:6`): if the real arm leans the other way, every mesh gets `rot [0,0,180]` and `DECALAGE_LATERAL` becomes $-12.81$.
- **Table**: $Z = -69$ mm with the 20 mm shims fitted today, $-84$ with the 35 mm ones (`reglages.py:71`).
- **Segment frames**: segment 0 = base, segment $k$ = what rotates with joint $k$ (`collisions.py:174-176`). Each frame is placed at its joint origin, axes parallel to the base frame at the zero pose.
- **Browser**: three.js is Y-up and in metres, so `Scene.tsx:287` wraps the whole arm in a group rotated $-90°$ about X and scaled by 0.001. $R_x(-90°)$ sends model $+Z$ to three.js $+Y$.

## 3. Geometry and kinematic chain

### 3.1 The joints

Joint types are all revolute (*rotoïde*). Axis sequence: yaw, pitch, pitch, roll, pitch, roll, the classical "anthropomorphic arm + roll-pitch-roll wrist".

| Joint | Role | Axis at zero pose | Origin in previous segment frame (mm) | Drive (see Mechanics) |
|---|---|---|---|---|
| J1 | base yaw | Z | (0, 0, 0) | NEMA17, 10:1 + GT2 40->145, 36.25:1 |
| J2 | shoulder pitch | Y | (0, 0, 246.68) | NEMA23, 50:1 + HTD3M 30->53, 88.33:1 |
| J3 | elbow pitch | Y | (0, 0, 200.0) | NEMA23, 10:1 + 20->72, 36:1 |
| J4 | forearm roll | Z | (0, **12.81**, 99.33) | ST3215 servo, ID 4 |
| J5 | wrist pitch | Y | (0, 0, 137.17) | ST3215 servo, ID 6 |
| J6 | tool roll | Z | (0, 0, 45.32) | ST3215 servo, ID 5 |
| flange | | | (0, 0, 55.39) | |

Sources: `modele.chaine()` (`modele.py:32-44`) built from `cinematique.py:28-37`; the CAD survey in `geometrie_cad.json:13-85` (`chaine_mesuree`). The split of $L_2 = 236.5$ into 99.33 + 137.17 and of $L_3 = 100.7$ into 45.32 + 55.39 is **cosmetic** (`PART_J4 = 0.42`, `PART_J6 = 0.45`, `modele.py:21-27`): a translation along a roll axis commutes with the roll, so it only decides where the drawn cut between two meshes is.

::: numbers
**Key numbers.**

- Shoulder height `HAUTEUR_EPAULE` = 246.68 mm (242.68 until 2026-11-25; +4 mm from the lengthened J1 pulley, uncommitted change in `tools/cinematique.py:28`).
- $L_1$ = 200.0 mm (J2 to J3), $L_2$ = 236.5 mm (J3 to wrist centre, i.e. J5 axis), $L_3$ = 100.7 mm (wrist centre to flange face).
- Lateral offset `DECALAGE_LATERAL` = 12.81 mm along the J2 axis (sign to confirm).
- Flange at zero pose: (0, 12.81, 783.88) mm. Shoulder to flange stretched: 537.2 mm.
- Ignored: 1.27 mm offset of the J2 axis from the J1 axis along X (`geometrie_cad.json:89`).
:::

### 3.2 Drawing of the chain

```text
   side view (J1 = 0, arm in the X-Z plane)          top view of the offset
                                                     (J1 = 0)
        flange  o   z6 (J6 roll)                        Y (left)
                |   L3 = 100.7                          ^
   wrist centre (x) J5 pitch, axis along Y              |   forearm/wrist axis
                |                                       |  .....o..... x = r
                |   L2 = 236.5 (J4 roll about it)       |       |
         elbow (x) J3 pitch, axis along Y          12.81|       |
                |                                       |       |
                |   L1 = 200                      ------o-------+----------> X
       shoulder (x) J2 pitch, axis along Y             J1 axis   arm plane
                |                                               (J2, J3 move here)
                |   H = 246.68
   base  ======[J1]======  yaw about Z
   Z=0 is the underside of the base; table at Z = -69
```

The forearm axis (J4, and J6 when the wrist is straight) does not lie in the plane that contains the J1 axis: it is shifted by 12.81 mm along the J2 axis. This is the same kind of "shoulder offset" as the $d$ parameter of a PUMA 560. It was found in the CAD on 2026-11-23 and added to the model on 2026-11-24. Before that, the computed flange was 12.81 mm away from the real one, sideways.

### 3.3 How the code encodes the chain: not DH, URDF-style

`chaine()` gives, for each joint, an origin in the previous segment frame and an axis among `"x"`, `"y"`, `"z"` (`modele.py:32-44`). All joint frames are parallel to the base frame at the zero pose. That is the URDF convention (`<origin xyz>` with zero `rpy`, plus `<axis>`), and it is equivalent to the **product of exponentials** with screw axes read at the home pose.

::: why
**Why not DH.** The research note (`software/research/kinematics_motion.md`, section 1.4) recommended URDF-style joint frames as the source of truth, with DH only as a derived artefact. Reasons: the numbers come straight from the CAD (a point and an axis per joint), the zero pose of the model is the vertical arm so no angle offsets are needed, and the frames line up with the meshes, which are exported in exactly these segment frames (`geometrie_cad.json:95`). DH would force offsets of $\pm 90°$ on $\theta_2$ and $\theta_3$, and its parameters jump when two consecutive axes are almost parallel (J2 and J3), which matters for calibration (section 10).
:::

### 3.4 An equivalent standard DH table (derived for the interview)

This table is **not in the repo**. I derived it from the chain and checked it numerically against `cinematique.directe` on 1000 random poses: max difference $2.6 \times 10^{-13}$ mm. Here $\theta_i = s_i q_i$ is the model angle ($s_i$ from `SIGNES`, section 7), and the standard DH transform is $A_i = R_z(\theta_i)\,T_z(d_i)\,T_x(a_i)\,R_x(\alpha_i)$.

| $i$ | $\theta_i$ | $d_i$ (mm) | $a_i$ (mm) | $\alpha_i$ |
|---|---|---|---|---|
| 1 | $\theta_1$ | 246.68 | 0 | $-90°$ |
| 2 | $\theta_2 - 90°$ | 0 | 200 | 0 |
| 3 | $\theta_3 + 90°$ | 12.81 | 0 | $+90°$ |
| 4 | $\theta_4$ | 236.5 | 0 | $-90°$ |
| 5 | $\theta_5$ | 0 | 0 | $+90°$ |
| 6 | $\theta_6$ | 100.7 | 0 | 0 |

Reading it: frame 1 sits on the shoulder axis; $x_2$ points along the upper arm, which is vertical at $q_2 = 0$, hence the $-90°$ offset; the 12.81 mm lateral offset becomes $d_3$, along the elbow axis $z_2$; $L_2$ is $d_4$ along the forearm roll axis; $a_4 = a_5 = d_5 = 0$ is the spherical wrist; $L_3$ is $d_6$. With modified (Craig) DH, the same numbers move one row (the $a_{i-1}, \alpha_{i-1}$ of the previous link).

### 3.5 The same chain as a product of exponentials

Space-frame screw axes $S_i = (\omega_i, v_i)$ with $v_i = -\omega_i \times q_i$ ($q_i$ a point on the axis) at the zero pose, home configuration $M = (I, (0, 12.81, 783.88))$:

| Joint | $\omega_i$ | point $q_i$ (mm) | $v_i$ (mm) |
|---|---|---|---|
| J1 | (0,0,1) | (0,0,0) | (0,0,0) |
| J2 | (0,1,0) | (0,0,246.68) | (-246.68,0,0) |
| J3 | (0,1,0) | (0,0,446.68) | (-446.68,0,0) |
| J4 | (0,0,1) | (0,12.81,·) | (12.81,0,0) |
| J5 | (0,1,0) | (0,12.81,683.18) | (-683.18,0,0) |
| J6 | (0,0,1) | (0,12.81,·) | (12.81,0,0) |

$T(\theta) = e^{[S_1]\theta_1} \cdots e^{[S_6]\theta_6} M$. This is what `reperes()` computes link by link.

## 4. Forward kinematics

### 4.1 Derivation for this arm

With model angles $\theta_i = s_i q_i$ (`vers_modele`, `cinematique.py:97-98`), the orientations are

$$R_1 = R_z(\theta_1),\quad R_2 = R_1 R_y(\theta_2),\quad R_3 = R_2 R_y(\theta_3),\quad R_6 = R_3\,R_z(\theta_4)\,R_y(\theta_5)\,R_z(\theta_6)$$

and, because each link is a straight segment along the local $z$ of its frame, the flange position is a sum of scaled unit vectors (`cinematique.py:105-118`):

$$p = \begin{pmatrix}0\\0\\H\end{pmatrix} + L_1\,R_2\hat z + L_2\,R_3\hat z + L_3\,R_6\hat z + d\,R_1\hat y$$

The third column of $R_6$ is the tool direction (*direction de l'outil*, the approach vector). Since $R_y(a)\hat z = (\sin a, 0, \cos a)$, in the turret frame (J1 removed) the wrist centre is

$$c' = \big(L_1\sin\theta_2 + L_2\sin(\theta_2+\theta_3),\; d,\; H + L_1\cos\theta_2 + L_2\cos(\theta_2+\theta_3)\big)$$

and $c = R_z(\theta_1)\,c'$. Note the angles are measured **from the vertical**, which is why the formulas have sin for the horizontal part and cos for the vertical part, the opposite of the textbook 2R arm.

```python
def directe(angles_deg):                       # tools/cinematique.py:105-118
    q1, q2, q3, q4, q5, q6 = vers_modele(angles_deg)
    r1 = rot_z(q1)
    r2 = produit(r1, rot_y(q2))            # upper arm
    r3 = produit(r2, rot_y(q3))            # forearm
    r6 = produit(produit(produit(r3, rot_z(q4)), rot_y(q5)), rot_z(q6))
    bras, avant, outil = colonne(r2, 2), colonne(r3, 2), colonne(r6, 2)
    cote = colonne(r1, 1)                  # J2 axis
    position = [L1 * bras[i] + L2 * avant[i] + L3 * outil[i] + DECALAGE_LATERAL * cote[i]
                for i in range(3)]
    position[2] += HAUTEUR_EPAULE
    return position, r6
```

The web server has a second, generic implementation, `modele.reperes()` (`modele.py:54-64`), which walks the `chaine()` list. The test `test_meme_cinematique_que_tools` (`webapp/tests/test_planif.py:25-32`) checks on 100 random poses that both agree to $10^{-9}$. The generic one also returns every intermediate frame, which the Jacobian, the height guard (elbow, wrist centre, flange: `points_bras`, `modele.py:73-76`) and the collision checker need.

### 4.2 Worked example: the work pose

`POSE_TRAVAIL` = (0, 35, 75, 0, -70, 0) degrees (`reglages.py:94`), the pose the interface proposes: tool pointing down, away from singularities. Model angles: $\theta = (0, 35, 75, 0, +70, 0)$, because $s_5 = -1$.

1. Elbow: $(200\sin 35°,\ 0,\ 246.68 + 200\cos 35°) = (114.72,\ 0,\ 410.51)$.
2. Wrist centre: $\theta_2+\theta_3 = 110°$; $236.5 \sin 110° = 222.24$, $236.5\cos 110° = -80.89$; add the offset in Y: $c = (336.95,\ 12.81,\ 329.62)$.
3. Tool direction: total pitch $\theta_2+\theta_3+\theta_5 = 180°$ (with $\theta_4 = 0$ all pitches add), so the tool points straight down, $(0,0,-1)$.
4. Flange: $c + 100.7\,(0,0,-1) = (336.95,\ 12.81,\ 228.92)$.

The code gives exactly that (I ran it). `sequences/demo_lignes.seq` still says "X=337 Z=225" in a comment: that was computed with the old 242.68 shoulder height.

Zero pose: everything vertical, flange at $246.68 + 200 + 236.5 + 100.7 = 783.88$ mm, Y = 12.81 (test `test_pose_zero_bras_vertical`, `tools/test_cinematique.py:21-26`). FIRMWARE_PLAN section 33 still quotes 779.88 (old shoulder height).

## 5. Inverse kinematics

### 5.1 Pieper's condition and kinematic decoupling

::: theory
**Background.** A general 6R arm has up to 16 IK solutions and needs a degree-16 polynomial. Pieper (1968) showed that if **three consecutive axes intersect at a point**, the problem decouples and has a closed form. The usual case is a spherical wrist (*poignet à axes concourants*): J4, J5, J6 meet at the wrist centre $c$. Then the wrist centre position depends only on $q_1, q_2, q_3$, because moving J4 to J6 only rotates things around $c$. So: (1) compute $c$ from the target pose, (2) solve a 3-DOF position problem for J1 to J3, (3) compute the remaining rotation $R_{36} = R_{03}^T R$ and read J4 to J6 as Euler angles of the wrist's own axis sequence.
:::

For this arm: in the CAD chain the J5 origin sits on the J4 axis and J6 is on the J5 origin with no offset (`geometrie_cad.json:13-85`), so **in the model** J4, J5, J6 meet at one point. Whether they meet on the printed arm is one of the three hypotheses written at the top of the file: "les trois axes du poignet se coupent en un point" (`cinematique.py:14-15`). The 12.81 mm lateral offset does not break Pieper's condition: it is upstream of the wrist and only changes the position sub-problem.

### 5.2 Wrist centre

Given the flange position $p$ and orientation $R$ (tool axis $a = R\hat z$):

$$c = p - L_3\,a,\qquad c_z' = c_z - H$$

(`cinematique.py:142-144`). For the default "tool down" target, $a = (0,0,-1)$ so the wrist centre is simply 100.7 mm above the flange.

### 5.3 J1 with the lateral offset

In the turret frame the wrist centre must be at $(r, d, c_z')$, where $r$ is its signed distance from the J1 axis measured in the arm plane and $d = 12.81$ is fixed. Rotating by $\theta_1$ must give the target $(c_x, c_y)$. With $\rho = \sqrt{c_x^2 + c_y^2}$:

$$\rho^2 = r^2 + d^2 \;\Rightarrow\; r = \pm\sqrt{\rho^2 - d^2},\qquad \theta_1 = \operatorname{atan2}(c_y, c_x) - \operatorname{atan2}(d, r)$$

(`cinematique.py:148-156`). The sign of $r$ is the loop variable `devant` = +1 ("shoulder in front", reaching forward) or -1 ("shoulder behind", the arm leans backwards over the base, J1 turned roughly half a turn). If $\rho < |d|$ the wrist centre is inside a cylinder of radius 12.81 mm around the J1 axis and is unreachable: the function returns `[]` (`cinematique.py:149-150`).

::: pitfall
**Front and back solutions are not 180 degrees apart.** Without the offset they would be. With it, $\theta_1^{back} - \theta_1^{front} = 180° - 2\operatorname{atan2}(d, |r|)$. Example below: front $-2.45°$, back $-177.55°$, a difference of $175.1°$. An interviewer who knows the PUMA will expect this answer. The branch `if rayon < 1e-6` (`cinematique.py:152-153`, "J1 free, take 0") is only reachable if the offset is zero; with 12.81 mm the point is rejected earlier.
:::

### 5.4 J2 and J3: the planar 2R problem

Once J1 is known, J2 and J3 move the wrist centre in the arm plane, with coordinates $(r, c_z')$ measured from the shoulder. Angles are from the vertical:

$$r = L_1\sin\theta_2 + L_2\sin(\theta_2+\theta_3),\qquad c_z' = L_1\cos\theta_2 + L_2\cos(\theta_2+\theta_3)$$

Square and add: $r^2 + c_z'^2 = L_1^2 + L_2^2 + 2L_1L_2\cos\theta_3$ (law of cosines, *loi des cosinus*), so

$$D = \cos\theta_3 = \frac{r^2 + c_z'^2 - L_1^2 - L_2^2}{2L_1L_2},\qquad \theta_3 = \pm\arccos D$$

The two signs are elbow one way or the other (*coude*), the classical elbow-up / elbow-down. If $|D| > 1$ the point is out of reach (`cinematique.py:157-160`; $D$ is clamped to $[-1, 1]$ after a $10^{-9}$ tolerance to absorb rounding). Then

$$\theta_2 = \operatorname{atan2}(r, c_z') - \operatorname{atan2}(L_2\sin\theta_3,\ L_1 + L_2\cos\theta_3)$$

(`cinematique.py:162-163`): the angle of the shoulder-to-wrist line from the vertical, minus the interior angle between that line and the upper arm. `atan2(x, z)` instead of `atan2(y, x)` because angles are measured from Z.

::: why
**Why `atan2` and `acos` rather than `asin` / `atan`.** `atan2` gives the correct quadrant over the full circle and never divides by zero. `acos` of a clamped $D$ gives $\theta_3 \in [0, \pi]$ and the sign is then chosen explicitly, which enumerates both elbow branches cleanly. Using $\arcsin$ for $\theta_2$ would lose a quadrant.
:::

### 5.5 Orientation: J4, J5, J6

With the first three angles known, $R_{03} = R_z(\theta_1)R_y(\theta_2+\theta_3)$ (the two pitches about parallel axes add up), and the wrist must provide

$$M = R_{03}^T R = R_z(\theta_4)\,R_y(\theta_5)\,R_z(\theta_6)$$

(`cinematique.py:164-165`). Expanding the ZYZ product:

$$M = \begin{pmatrix} c_4c_5c_6 - s_4s_6 & -c_4c_5s_6 - s_4c_6 & c_4s_5 \\ s_4c_5c_6 + c_4s_6 & -s_4c_5s_6 + c_4c_6 & s_4s_5 \\ -s_5c_6 & s_5s_6 & c_5 \end{pmatrix}$$

so (`cinematique.py:166-174`):

- $\theta_5 = \operatorname{atan2}\big(\pm\sqrt{M_{02}^2 + M_{12}^2},\ M_{22}\big)$
- $\theta_4 = \operatorname{atan2}(\pm M_{12},\ \pm M_{02})$
- $\theta_6 = \operatorname{atan2}(\pm M_{21},\ \mp M_{20})$

The second set ($\theta_4 + \pi,\ -\theta_5,\ \theta_6 + \pi$) is the **wrist flip** (*poignet retourné*): same tool pose, wrist bent the other way with forearm and tool rolled by half a turn.

If $\sin\theta_5 \approx 0$ ($< 10^{-9}$) the wrist is straight, J4 and J6 are collinear, only $\theta_4 + \theta_6$ is defined: the code returns $\theta_4 = 0$ and $\theta_6 = \operatorname{atan2}(M_{10}, M_{00})$ (`cinematique.py:167-169`). The planner then improves this: it keeps J4 at its current value and puts the rest into J6 (`planif.py:94-98`), which avoids a useless 100-degree spin of J4.

### 5.6 Up to eight solutions: worked example

2 (shoulder front / back) x 2 (elbow) x 2 (wrist flip) = 8 (`cinematique.py:137-141`; test `test_huit_solutions_loin_des_singularites`, `test_cinematique.py:87-89`).

Target: flange at (300, 0, 200) mm, tool pointing down (`python3 tools/cinematique.py inverse 300 0 200`).

1. Wrist centre: (300, 0, 300.7); $c_z' = 300.7 - 246.68 = 54.02$.
2. $\rho = 300$, $r = \sqrt{300^2 - 12.81^2} = 299.73$; $\theta_1 = 0 - \operatorname{atan2}(12.81, 299.73) = -2.45°$.
3. $D = (299.73^2 + 54.02^2 - 200^2 - 236.5^2)/(2 \cdot 200 \cdot 236.5) = -0.0336$, $\theta_3 = \pm 91.93°$.
4. $\theta_2 = 79.78° - 50.91° = 28.88°$ for $\theta_3 = +91.93°$.
5. Wrist: $\theta_2 + \theta_3 = 120.81°$, the tool must reach 180, so model $\theta_5 = 59.19°$, i.e. arm J5 = $-59.19°$. J6 = +2.45 (arm angle) cancels the $-2.45°$ of J1 so the tool keeps zero roll about the vertical.

All eight, in arm angles (output of the code):

| J1 | J2 | J3 | J4 | J5 | J6 | In limits |
|---|---|---|---|---|---|---|
| -2.45 | 28.88 | 91.93 | 0 | -59.2 | 2.45 | yes |
| -2.45 | 28.88 | 91.93 | 180 | 59.2 | -177.55 | no (J4) |
| -2.45 | 130.69 | -91.93 | 0 | -141.24 | 2.45 | no |
| -2.45 | 130.69 | -91.93 | 180 | 141.24 | -177.55 | no |
| -177.55 | -130.69 | 91.93 | -180 | -141.24 | -2.45 | no |
| -177.55 | -130.69 | 91.93 | 0 | 141.24 | 177.55 | no |
| -177.55 | -28.88 | -91.93 | -180 | -59.2 | -2.45 | no |
| -177.55 | -28.88 | -91.93 | 0 | 59.2 | 177.55 | no |

Only one is in the limits here. For a pose in the middle of the workspace, e.g. FK of (20, 30, 40, 50, 60, 70), four of the eight are in the limits: both elbow branches and both wrist flips with the shoulder in front.

### 5.7 Choosing a solution

`planif.solutions()` (`planif.py:89-102`) filters by joint limits and sorts by the **infinity norm** of the difference with a reference (the current setpoint): the solution whose worst axis moves least comes first. `inverse_proche()` (`planif.py:105-112`) returns it, or explains why not: "reachable only outside the joint limits" vs "out of reach". The CLI and tests use the same criterion through `plus_proche()` (`cinematique.py:198-200`).

::: why
**Why nearest in the infinity norm.** On a continuous path, the right branch is the one that keeps the motion continuous, and the slowest axis sets the duration of a joint move, so minimising the largest joint change is the natural metric. An alternative would be a weighted 2-norm (weight the slow J1 to J3 more), or a cost on distance to limits. Not done: simple and adequate.
:::

### 5.8 Why closed form, and where a numerical method is used

The closed form is exact, takes microseconds, returns *all* solutions (so the branch choice is global and explicit), and tells "out of reach" from "out of limits". A numerical IK (Newton or damped least squares) returns one solution near its initial guess, may not converge, and gives no guarantee about which branch. The round-trip test runs FK then IK on 2000 random poses within the limits and checks every returned solution reproduces the pose to $10^{-6}$ mm and $10^{-9}$ in rotation, and that one of them is the original pose (`test_cinematique.py:69-85`). It skips poses within 1 degree of the elbow or wrist singularities, which are tested separately.

The numerical, differential approach is used where it fits better: the **Cartesian jog** (`pilote._cycle_jog`, section 6.3) uses the damped pseudo-inverse of the Jacobian every 20 ms, because the user commands a velocity, not a pose.

::: pitch
**How to say it in the interview (30 s).** "The wrist is spherical in the CAD, so I use Pieper's decoupling: wrist centre is the flange minus 100.7 mm along the tool axis; J1 comes from atan2 corrected for a 12.81 mm lateral offset of the forearm, so front and back solutions are 175, not 180 degrees apart; J2 and J3 are a planar two-link problem solved with the law of cosines; then J4 to J6 are ZYZ Euler angles of R03-transpose times R. That gives up to eight solutions; I filter by joint limits and take the one closest to the current pose in the max-norm. It is tested by FK-IK round trips on 2000 random poses, but the geometry itself has not been checked against an external measurement yet."
:::

## 6. Jacobian and singularities

### 6.1 The geometric Jacobian

::: theory
**Background.** The Jacobian maps joint rates to the flange twist: $\begin{pmatrix} v \\ \omega \end{pmatrix} = J(q)\,\dot q$. For a revolute joint $i$ with unit axis $z_i$ through point $o_i$ (both in the base frame), the column is

$$J_i = \begin{pmatrix} z_i \times (p_e - o_i) \\ z_i \end{pmatrix}$$

because rotating about that axis at unit rate moves the end point with velocity $\omega \times r$. The determinant (for a 6x6 $J$) or $\sqrt{\det(JJ^T)}$ (Yoshikawa's manipulability) goes to zero at singularities, where some Cartesian direction cannot be produced by any joint rate. Statics is the transpose: joint torques $\tau = J^T F$ for a wrench $F$ at the flange.
:::

`modele.jacobienne()` (`modele.py:79-90`) is exactly this construction, with two project details:

```python
def jacobienne(q_deg):                                   # webapp/serveur/modele.py:79-90
    r = reperes(q_deg)
    bride = r[-1][1]
    J = np.zeros((6, 6))
    for i, art in enumerate(chaine()[:6]):
        axe = r[i][0] @ np.array(AXE[art["axe"]])
        k = math.radians(1.0) * cinematique.SIGNES[i]
        J[:3, i] = np.cross(axe, bride - r[i][1]) * k
        J[3:, i] = axe * k
    return J
```

- Units: per **degree** of arm angle: mm/deg for the linear rows, rad/deg for the angular rows.
- The sign of each axis is inside: a column is for the arm's joint, not the model's.

The test `test_jacobienne` (`test_planif.py:34-43`) checks each column against central finite differences of the FK ($\pm 10^{-4}$ degrees), including the angular part through the rotation vector of $R_a R_b^T$.

At the work pose (rounded), with columns J1 to J6:

```text
 vx  -0.224 -0.310 -3.169  0      1.758  0        mm/deg
 vy   5.881  0      0     -1.652  0      0
 vz   0     -5.881 -3.879  0      0      0
 wx   0      0      0     -0.016  0      0        rad/deg
 wy   0      0.017  0.017  0     -0.017  0
 wz   0.017  0      0      0.006  0      0.017
```

Reading it: J1 moves the flange 5.88 mm per degree sideways (radius 337 mm $\times$ 0.01745); J2 and J3 move it mostly vertically at this pose; J6 only rotates (it is on the tool axis). The $-0.224$ in the J1 column is the 12.81 mm offset.

### 6.2 Singularities of this geometry

Decoupling also splits the singularities: $\det J = \det J_{arm}(q_1,q_2,q_3) \cdot \det J_{wrist}(q_5)$ (up to a factor) for a spherical wrist.

| Singularity | Condition here | Physical meaning |
|---|---|---|
| Shoulder | $r = 0$: wrist centre on the cylinder of radius 12.81 mm around the J1 axis | J1, J2 and J3 can no longer move the wrist centre along one direction. In the turret frame, $\partial c / \partial\theta_1 = (-d, r, 0)$, which at $r = 0$ lies in the arm plane like the J2 and J3 columns, so no joint can move the wrist across the arm plane. Without the offset it would be "wrist on the J1 axis, J1 undetermined". |
| Elbow | $\theta_3 = 0$ (arm fully stretched) or $\pm 180°$ (folded, outside the limits) | The two elbow solutions merge; the wrist centre cannot move along the arm line. Edge of the workspace. |
| Wrist | $\theta_5 = 0$ | J4 and J6 are collinear: one rotation direction is lost, and J4/J6 are only defined by their sum. |

::: numbers
**The zero pose is triply singular.** Arm vertical: $\theta_3 = 0$ (elbow), $\theta_5 = 0$ (wrist), and the wrist centre is at $(0, 12.81)$, exactly on the radius-12.81 cylinder ($r = 0$, shoulder). The singular values of the weighted Jacobian (section 6.3) at zero are $(11.9, 4.5, 2.05, 0, 0, 0)$: rank 3. At the work pose: $(8.42, 6.64, 3.29, 3.28, 1.74, 1.31)$, all above the 0.9 threshold. At (0, 35, 75, 0, -0.5, 0), wrist almost straight: smallest $= 0.012$. This is why `reglages.py:91-94` says "la pose zéro (bras vertical) est singulière" and the interface proposes `POSE_TRAVAIL`, and why `webapp/LISEZ_MOI.md` (section 8) warns that the Cartesian jog is slow and imprecise at zero. (Values computed by me with `modele.jacobienne`, not measured.)
:::

### 6.3 What the code does near singularities

Three different mechanisms, one per motion mode.

**1. Cartesian jog: damped least squares with variable damping** (`pilote.py:879-891`). Each 20 ms cycle the desired twist (plus a pull-back term, below) is converted to joint increments with

$$\dot q = J_W^{\#}\,W\dot x,\qquad J_W^{\#} = \sum_i \frac{\sigma_i}{\sigma_i^2 + \lambda^2}\,v_i u_i^T$$

where $J_W = WJ = U\Sigma V^T$ is the SVD of the weighted Jacobian. The weights $W = \mathrm{diag}(1,1,1,150,150,150)$ (`LONGUEUR_ROTATION_MM = 150`, `pilote.py:38`) turn radians into "equivalent millimetres", so that position and rotation rows are comparable in the SVD. The damping is

$$\lambda^2 = \begin{cases} 0 & \sigma_{min} \ge \varepsilon \\ \left(1 - (\sigma_{min}/\varepsilon)^2\right)\varepsilon^2 = \varepsilon^2 - \sigma_{min}^2 & \sigma_{min} < \varepsilon\end{cases}\qquad \varepsilon = 0.9\ \text{mm/deg}$$

(`SEUIL_SINGULARITE`, `pilote.py:39`, formula `pilote.py:886-887`).

::: theory
**Background: why damping.** The plain pseudo-inverse has gains $1/\sigma_i$: near a singularity a small Cartesian request in the weak direction demands huge joint speeds. DLS (Nakamura and Hanafusa, Wampler, 1986) minimises $\|J\dot q - \dot x\|^2 + \lambda^2\|\dot q\|^2$, which replaces $1/\sigma$ by $\sigma/(\sigma^2+\lambda^2)$: bounded by $1/(2\lambda)$, and smoothly going to 0. The price is a tracking error in the weak direction. Constant damping would also degrade tracking everywhere, so the damping is switched on only when $\sigma_{min}$ falls under a threshold (variable damping, in the spirit of Chiaverini, 1997). The project's choice $\lambda^2 = \varepsilon^2 - \sigma_{min}^2$ makes $\sigma_{min}^2 + \lambda^2 = \varepsilon^2$, so the gain on the weakest direction becomes $\sigma_{min}/\varepsilon^2$: it fades linearly to zero, continuously at the threshold.
:::

After the solve, all joint increments are scaled by one common factor so no axis exceeds its speed (`pilote.py:889-891`): the whole gesture slows down together and keeps its direction. A "pull-back" (*rappel*, `JOG_GAIN_RAPPEL = 4 /s`, `reglages.py:85`) adds $4\,\Delta t\,(x_{ideal} - x)$ to the request, where $x_{ideal}$ integrates the commanded twist. That is closed-loop inverse kinematics (CLIK): integrating joint velocities drifts, the feedback term removes the drift. Orientation error uses the rotation vector of $R_{ideal}R^T$ (`pilote.py:881`).

**2. Straight-line planning: slow down, then refuse** (`planif._brut_ligne`, `planif.py:117-147`). Each IK point is compared with the previous one. If one axis would need more than `RALENTI_MAX = 12` times the nominal step time to respect its speed, the line is refused "trop proche d'une singularité". If any axis jumps more than `SAUT_MAX_DEG = 8` degrees between two points 1 mm apart, the IK switched branch (typically a wrist flip when J5 crosses 0) and the line is refused "le bras devrait changer de configuration". Between those, the step time is stretched: the line stays geometrically straight but the tool slows down locally.

**3. IK at a straight wrist**: J4 kept at the reference, J6 takes the sum (`planif.py:94-98`).

::: pitfall
**Mislabelled refusal.** `SAUT_MAX_DEG` catches any branch change, not only singularities. If J6 (limits $\pm178°$) has to go past its limit, the nearest *in-limit* solution may be the wrist flip, a jump of about 180 degrees, and the message will say "singularité" while the real cause is a joint limit. Worth knowing if an interviewer asks how you would improve the error messages.
:::

### 6.4 A Jacobian you can feel: why X-lines are slow

The journal of 24-25 November notes that lines along X only reach about 7 mm/s at half speed (`JOURNAL_2026-11-24_25.md`, "Autres défauts mesurés"). The Jacobian explains it. At the work pose, solving $J\dot q = (1,0,0,0,0,0)$ gives $\dot q = (0, 0.279, -0.423, 0, -0.144, 0)$ degrees per mm. J2 is limited to 3.85 deg/s (`reglages.py:42`), so the tool can move along X at most $3.85/0.279 = 13.8$ mm/s at full speed, 6.9 mm/s at half speed. Along Y, J1 needs 0.17 deg/mm and can do 9.4 deg/s: 55 mm/s, more than the 40 mm/s default. (Computed by me from the model; the 7 mm/s is the journal's observation.)

## 7. Zeros, signs and joint limits: the model versus the real arm

### 7.1 Zero definition

The zero pose of every joint is the **straight, vertical arm** (pose `droit` in `poses/poses.json`). The model's zero is the same pose by construction, so there are no angle offsets between model and arm: model angle = sign x arm angle (`vers_modele` / `vers_bras`, `cinematique.py:97-102`). In general one would write $\theta_i = s_i q_i + \delta_i$; here every $\delta_i$ is assumed to be 0. That assumption is only as good as the zeroing:

- J1 to J3: the encoder reading in the straight pose is stored as zero (commands `zero`, `zero J2`, procedure in GUIDE_UTILISATION section 5 and FIRMWARE_PLAN section 21). Straightness is judged **by eye**.
- J4 to J6: servos recentred on 2026-11-24 with the wrist straight, zero = 2048 (GUIDE_UTILISATION section 6).

::: pitfall
**A zero 25 degrees off.** On 2026-11-24 the zeros of J1 to J3 were retaken with the arm straight; the old zeros read J1 $-0.79°$, **J2 $-25.40°$**, J3 $+1.85°$ in that pose (GUIDE_UTILISATION section 6). J2's zero had been wrong by 25 degrees, cause not established. For kinematics this is the worst kind of error: every computed tool position is off (25 degrees at the shoulder is about 15 cm at the tool), the limits (counted from zero) move by the same amount, and no reading shows it. Hence the project rule "contrôler le zéro à l'œil avant tout mouvement vers les limites" and the skill `zeros-et-limites`. In calibration terms, the zero offsets $\delta_i$ are the first parameters to identify.
:::

### 7.2 Signs (`SIGNES`) and their history

`SIGNES = (1, 1, 1, -1, -1, -1)` (`cinematique.py:39-53`). The model's convention: J1 counter-clockwise seen from above, J2, J3, J5 lean towards the front, J4 and J6 counter-clockwise seen from the tool.

| Joint | Sign | Evidence |
|---|---|---|
| J1 | +1 | Observed: J1 positive = counter-clockwise |
| J2, J3 | +1 | Observed: both "go down" for positive angles; "le sens relatif de J2 et J3 n'est pas confirmé" (`cinematique.py:42-43`) |
| J4 | -1 | Firmware of the servos at +1 and model at -1; confirmed by Jibs on 2026-11-25 that the wrist turns like the 3D view (A_FAIRE, "Fait récemment") |
| J5 | -1 | Observed by Jibs on 2026-11-24 in the 3D view: negative J5 bends the tool forward |
| J6 | -1 | **On trial**: during straight lines the tool head turned differently from the 3D view while J6 followed its setpoint |

::: why
**Why some errors are invisible.** A wrong J6 sign never moves the flange position, since J6 is on the tool axis (test `test_j6_ne_deplace_pas_la_bride`, `test_cinematique.py:61-65`). It only shows as the tool head rotating the wrong way. That is why it was noticed during `carre_3_cotes.seq`, where J6 has to compensate J1 to keep the head orientation fixed (J1 from $-93$ to $+87$, J6 from $-87$ to $+93$). A wrong J5 sign, on the other hand, is visible immediately: the tool bends the wrong way. Sign errors are observable only through measurements that excite them.
:::

::: pitfall
**The J4 back-and-forth (24 November).** Three round trips on the J4 sign (JOURNAL_2026-11-24_25, "Ce qui a été raté"). The lesson: there are two places to put a sign. Changing the model's `SIGNES` only changes the angles *computed* for a given tool pose; changing the firmware sign changes the *real* direction for a given command. Both must agree with each other and with reality, and you can only debug it by deciding first which one is the reference (here: the 3D view must move like the real arm). Final state: firmware +1, model -1.
:::

Sign changes also silently change old data. `poses.json` stores joint angles, so a pose saved before the J5 sign change now means something else: `reverence` = (0, 35, 45, 0, 40, 0) was meant to bend the tool forward; with $s_5 = -1$ its tool direction is now $(0.643, 0, 0.766)$, pointing up and forward. A_FAIRE lists "revérifier les poses" and notes that `sequences/demo.seq` still has J5 in the old sense.

### 7.3 Joint limits: three layers, the tightest wins

| Layer | Where | Values (degrees, arm sense) |
|---|---|---|
| Limits learned on the arm by jogging to the end stops, 5° back (*limites apprises*) | board memory, read by the web app on connection; copy in `LIMITES`, `cinematique.py:55-60` | J1 -97.48/+106.09; J2 -94.49/+94.58; J3 -121.56/+117.87; J4 $\pm$178; J5 -90.36/+91.86; J6 $\pm$178 |
| Physical caps from the CAD (*plafonds du CAD*): first contact when sweeping each joint alone, minus 5° | `PLAFONDS_CAD`, `cinematique.py:62-70`; `plafond_cad()` flips them for negative signs | J2 $\pm$95; J3 $\pm$130; J5 -94/+93 (model sense) i.e. -93/+94 arm sense; J1, J4, J6 $\pm$180 (Jibs' rule: never more than one turn) |
| Firmware caps | each `config.h` | J2 100 -> 95, J5 170 -> 93 written, applied after a flash |

`limite_utile()` returns the tightest of the three (`cinematique.py:191-195`); a board announcing a wider limit triggers a warning (`test_limite_de_la_carte_ramenee_au_plafond`, `webapp/tests/test_collisions.py:122-130`). J4 and J6 are $\pm178$ and not $\pm180$ because the servo cannot cross its 4095->0 wrap and an absolute encoder cannot tell +180 from -180.

How limits interact with IK: all eight solutions are computed, then filtered (`planif.py:99-101`). So "out of reach" and "reachable only outside the limits" are two different messages (`planif.py:110-112`). Note that the limits of J2 are still to recheck after its 25-degree zero change, and J3's after its new zero (A_FAIRE).

### 7.4 What separates the CAD model from the real arm

| Source of error | Size | Effect at the tool |
|---|---|---|
| Zero offsets judged by eye | one was 25° off (J2, found 2026-11-24); typical unknown | 1° at the shoulder with ~340 mm lever: about 6 mm |
| Backlash (*jeu*) | J1 1.73° on average; J2 about 3° (seen as a step at vertical); J3 0.22° (sweep of 2026-11-24) | J1 lag after reversal 0.3-0.55°: 2.6 to 3.3 mm at a corner (journal) |
| Encoder accuracy (AS5600, magnets too close) | 0.71° (J1), 0.91° (J3) worst case | up to about 5 mm |
| 1.27 mm offset J2/J1 along X | ignored | up to 1.27 mm |
| Sign of the 12.81 mm offset, direction of X | assumed | 25.6 mm sideways if wrong |
| Link lengths and wrist concurrency | CAD values; printed PETG, flex under load | unknown |
| Shoulder height | 246.68 since 2026-11-25, after Jibs said the new pulley was fitted | a 4 mm vertical error if not |

The README says it plainly: "Nothing external (ruler, dial gauge, camera) has checked the model against the arm, so there is no absolute accuracy or repeatability figure" (`README.md:225`). See section 10.

## 8. Motion planning

### 8.1 Joint space versus Cartesian space

::: theory
**Background.** Joint-space interpolation (move each joint linearly or with a profile from $q_A$ to $q_B$) is cheap, never needs IK during the motion, always stays inside the limits if both ends do, and avoids singularities; but the tool path is a curve and the tool orientation drifts. Cartesian interpolation (move the tool along a line, orientation interpolated) gives a predictable path, needed to draw or to approach an object, but requires IK at every sample, can hit singularities or limits mid-path, and joint speeds are no longer bounded by construction. Time scaling is a separate question: given a geometric path $q(s)$, choose $s(t)$ so velocity, acceleration and jerk limits hold (trapezoidal, S-curve, polynomial, or time-optimal like TOPP-RA).
:::

The project does both, in one pipeline, `planif.planifier()` (`planif.py:200-248`), with steps (*étapes*):

- `{"type": "J", "q": [...]}`: straight line in joint space;
- `{"type": "L", "pos": [x,y,z], "orientation": R or None, "vitesse": mm/s}`: straight line of the flange;
- `{"type": "pause", "duree": s}`: stop and wait.

The output is a list of joint vectors every `PERIODE_S = 0.02` s (`reglages.py:33`), which `pilote.py` streams to the boards at 50 Hz.

### 8.2 Step 1: the raw path, constant speed per piece

**Joint steps** (`planif.py:159-166`): duration = $\max_i |\Delta q_i| / v_{max,i}$, so the slowest axis sets the time and all axes arrive together (synchronised linear interpolation). Example: zero to the work pose, J2 has to move 35° at 3.85 deg/s: 9.09 s raw.

**Line steps** (`_brut_ligne`, `planif.py:117-147`):

1. Split into $n$ points so each step is at most `PAS_LIGNE_MM = 1` mm and `PAS_LIGNE_DEG = 0.5` degree (`reglages.py:55-56`).
2. Position: linear, $p_0 + s(p_1 - p_0)$. Orientation: geodesic, $R_0 \exp(s\,w)$ with $w = \log(R_0^T R_1)$, at most `ROTATION_OUTIL_DEG_S = 25` deg/s. In sequences `ligne` keeps the orientation ($w = 0$).
3. Closed-form IK at each point, nearest to the previous point (`planif.py:134`).
4. Nominal step time from the tool speed (40 mm/s default, 120 max, `reglages.py:52-53`); stretched if an axis would exceed its speed; refused beyond 12 times, or on a jump above 8 degrees (section 6.3).

Steps are concatenated **without any acceleration phase**: the raw path has velocity discontinuities at every junction. The smoothing does the rest.

### 8.3 Step 2: smoothing by a double moving average

`lisser()` (`planif.py:191-197`) passes the raw path, resampled at 20 ms, through two moving averages of lengths `LISSAGE_1_S = 0.80` s and `LISSAGE_2_S = 0.24` s (`reglages.py:48-49`), after padding the path with copies of its first and last point.

Derivation for one moving average of width $T$:

$$q_1(t) = \frac{1}{T}\int_{t-T}^{t} q(\tau)\,d\tau \;\Rightarrow\; \dot q_1(t) = \frac{q(t) - q(t-T)}{T} = \frac{1}{T}\int_{t-T}^{t}\dot q(\tau)\,d\tau$$

- **Velocity** is an average of raw velocities, so $|\dot q_1| \le \max|\dot q| \le v_{max}$: the speed limit is preserved by construction, no check needed (the final check at `planif.py:243-245` is a safety net).
- **Acceleration**: $\ddot q_1(t) = (\dot q(t) - \dot q(t-T))/T$. A velocity step $\Delta v$ becomes a constant acceleration $\Delta v / T$ lasting $T$: a trapezoidal velocity profile.
- The **second** average turns that acceleration step into a ramp of duration $T_2$: jerk $\le a/T_2$. The result is an S-curve-like, jerk-limited profile (the comment in `reglages.py:45-47` says so: "LISSAGE_2_S arrondit l'accélération (jerk limité)").

::: numbers
**Why 0.8 s and 0.24 s.** Full-speed start, $\Delta v = v_{max}$, gives $a = v_{max}/0.8$:

| Axis | $v_{max}$ (deg/s) | $v_{max}/0.8$ | `ACCEL_MAX` | jerk $a/0.24$ |
|---|---|---|---|---|
| J1 | 9.4 | 11.75 | 12 | 49 deg/s$^3$ |
| J2 | 3.85 | 4.81 | 5 | 20 |
| J3 | 9.5 | 11.9 | 12 | 49 |
| J4-J6 | 33 | 41 | 90 | 172 |

So 0.8 s is just long enough for the steppers' accelerations (`reglages.py:37-43`: 60 rpm at the motor shaft, ramp of 78.7 rpm/s). In my simulation of zero to work pose, J2's peak acceleration is exactly 4.81 deg/s$^2$. A full reversal ($\Delta v = 2v_{max}$) would double it: that is what the slowdown loop (8.4) is for. The smoothing adds $(n_1 + n_2 - 2)\,\Delta t = (40 + 12 - 2) \times 0.02 = 1.0$ s to every trajectory (zero to work pose: 9.09 + 1.0 = 10.1 s).
:::

**Blending at corners.** Because the steps are concatenated without stopping, the average "cuts the corner": the arm does not stop at intermediate points (test `test_enchainement_sans_arret`, `test_planif.py:79-91`: tool speed stays above 2 mm/s in the middle, passes within 5 mm of each corner). For one symmetric box of width $T$ around a corner where the velocity changes from $v_a$ to $v_b$, the averaged position at the corner time is

$$\frac{1}{T}\left(\int_{-T/2}^{0} v_a\tau\,d\tau + \int_{0}^{T/2} v_b\tau\,d\tau\right) = \frac{T}{8}(v_b - v_a)$$

so the corner is cut by about $T|\Delta v|/8$: 0.8 s and a 90-degree turn at 40 mm/s give about 5.7 mm. In my run of the first corner of `demo_lignes` the path passed 2.9 mm from the corner (the X leg is slowed by J2). Smaller `LISSAGE_1_S` means sharper corners but higher accelerations. A `pause` step adds `LISSAGE_1_S + LISSAGE_2_S` of rest so the arm really stops on the point (`planif.py:171-174`).

**Lines stay straight, almost.** The averaging is done on joint angles. The joint path of a Cartesian line is curved, and averaging points of a curve pulls the result inside the curve by roughly $\frac12\ddot q\,\sigma^2$ with $\sigma^2 = (T_1^2 + T_2^2)/12 = 0.058$ s$^2$. In practice this is small: the test tolerates 0.2 mm in X+Z on a 120 mm Y-line (`test_ligne_droite_est_droite`, `test_planif.py:67-77`), and I measured 0.16 mm.

### 8.4 Step 3: local slowdown where acceleration is too high

`planifier()` iterates at most 12 times (`planif.py:223-242`): smooth, compute accelerations by second differences, and where one exceeds its limit, stretch the duration of the raw pieces that influence it (each smoothed point depends on the `marge` raw points before it) by $\min(\text{excess}, 3) \times 1.02$, then smooth again. Pieces where the arm is not moving are not stretched. After 12 failed iterations the trajectory is refused. Test `test_demi_tour_ralenti_localement` (`test_planif.py:93-99`): a J1 reversal from +45 to -45 is accepted and the total time stays under 1.35 x the raw time, i.e. the slowdown is local.

::: why
**Why stretch by the excess and not by its square root.** Slowing a piece by a factor $k$ divides its velocity by $k$ and the resulting acceleration by $k$ (the window $T$ is fixed in time, $a = \Delta v/T$). So stretching by the excess ratio is the right first-order correction, the 2 % and the cap of 3 make it converge in a few iterations without wild overshoot.
:::

Finally every 5th sample (every 100 ms) is checked against limits, minimum height and collisions (`planif.py:246-247`).

### 8.5 Execution: time scaling at run time

The trajectory is a table of joint vectors; `Trajectoire.angles(t)` interpolates linearly between samples (`planif.py:36-43`). `pilote._cycle_trajectoire()` (`pilote.py:780-793`) does not play it at fixed speed: it advances a trajectory time $\tau$ by `taux_lisse * DT` each cycle. The rate goes from 0 to the speed override (*allure*) with a ramp of 0.9 s (`RAMPE_TAUX_S`) plus a first-order filter of 0.12 s. Pause, resume, speed change and soft stop (*arrêt en douceur*) are therefore pure **time scaling**: the joint path never changes, the arm stays on the planned path. Slowing time by a factor $k$ divides velocities by $k$ and accelerations by $k^2$, so a slower override is always safe. The setpoints then go to the boards; how the boards follow them (100 ms buffer, interpolation, F5 commands) is in the Streaming section.

### 8.6 The other motion modes in `pilote.py`

- **Joint pursuit** (*poursuite*: sliders, joint jog buttons; `_pas_poursuite`, `pilote.py:795-807`). Per axis, the commanded speed is $\min\left(v_{max},\ \sqrt{2 \cdot 0.8\,a\,|e|}\right)$, accelerations clamped to $a$. That is the braking curve of a time-optimal trapezoid computed online: it always leaves room to stop at the target using 80 % (`FREINAGE`) of the maximum deceleration.
- **Cartesian jog**: DLS (section 6.3), tool twist ramped at 160 mm/s$^2$ and 90 deg/s$^2$, in the world frame or the tool frame.
- **Go to a point with the mouse** (`viser_outil`, `pilote.py:295-341`; dragging the orange ball in `Scene.tsx:119-213`). If the target is infeasible, a 7-step **bisection** along the segment finds the furthest feasible point ($1/128$ of the distance), and the tool goes there; the reason is shown in red. Progress is monitored: no 0.5 mm progress in 1.5 s means stop.

### 8.7 The older path: `tools/bras.py` and the `bouge` command

Before the web app, `tools/bras.py` sent `bouge j1 ... j6 t=<s>` to both boards, each running its own trapezoidal ramp to arrive at a common duration. The arm stops at every pose. Its height guard is different (`bras.py:69-83`): a worst-case bound that does not trust the kinematics (J3 sign assumed in the worst direction, tool pointing straight down), refusing below 100 mm. The web app's guard uses the real FK and requires elbow, wrist centre and flange above 60 mm (`reglages.py:64`, `planif.verifier_hauteur`, `planif.py:64-68`).

### 8.8 Poses and sequences

- A **pose** (`poses/poses.json`): a name and six joint angles in degrees, arm convention, J1 to J6. Today: `droit` (all zero), `reverence`, `salut`, `tete_haute`.
- A **sequence** (`sequences/*.seq`, parser `webapp/serveur/sequences.py:24-85`): one instruction per line: `pose NOM [t=S]`, `angles J1..J6 [t=S]` (`=` keeps an axis), `ligne X Y Z [v=MM_S]` (web app only), `attends S` (0 to 600 s), `allure F` (1 to 20 times slower), `repete N ... fin` (1 to 100). In the web app consecutive steps are blended; only `attends` stops the arm. Every repository sequence must plan (test `test_sequences_du_depot_planifiables`, `test_planif.py:146`).

::: pitfall
**Lesson from the heart (`coeur_z.seq`).** The tool rotated at the start and at the end of the heart drawing because the approach was a joint move (`angles ...`), which does not preserve tool orientation (JOURNAL_2026-11-24_25). Joint interpolation is fine for "go somewhere", not for "approach while keeping the tool orientation". Fix planned: approach with a straight line from a clearance pose. Also, the start angles of `coeur_z.seq` were computed with the old shoulder height: FK now puts them at Z = 283.3 mm instead of 279.3, a 4 mm gap the first `ligne` silently absorbs.
:::

### 8.9 Alternatives and why they were not used

| Option | Pros | Cons for this project |
|---|---|---|
| Per-segment trapezoid or S-curve with stops | simple, time-optimal per move | stops at every point; drawing with stops looks bad |
| Quintic polynomials through via points | smooth, closed form | no explicit limit enforcement; needs time allocation per segment |
| Ruckig (online jerk-limited OTG) | time-optimal, handles target changes; recommended by the research note | extra dependency; blending a long Cartesian path still needs a path |
| TOPP-RA (time-optimal path parameterisation) | optimal speed along a fixed path | no jerk limit; dependency |
| **Double moving average + local slowdown (chosen)** | 50 lines of numpy; velocity bounded by construction; acceleration bounded by the window; jerk-limited; blending for free | not time-optimal; fixed 0.8 s acceleration time even for small moves; corner cut depends on speed; trajectory 1 s longer |

The moving-average trick is a known technique in CNC (FIR-filter-based interpolation): filtering a constant-velocity path with box filters produces trapezoidal then S-curve profiles.

## 9. Collision checking

### 9.1 What is checked

`collisions.degagement(q)` (`collisions.py:193-218`) returns the smallest distance, capped at the margin, between:

- every pair of **non-adjacent** segments among the 7 (base, turret, upper arm, forearm elbow side, forearm wrist side, wrist, tool holder): pairs $(i, j)$ with $j \ge i+2$, that is $\binom{7}{2} - 6 = 15$ pairs;
- each moving segment and the **table** plane at `Z_TABLE_MM = -69`.

A pose is refused if anything is closer than `COLLISION_MARGE_MM = 10` mm (`reglages.py:74`). On top of this: joint limits and the height guard (`webapp/LISEZ_MOI.md` section 9).

### 9.2 Algorithm

1. **Meshes** (`webapp/modele/maillages/*.stl`, about 23 MB, exported from Fusion by Cowork on 2026-11-23): one per segment, in the segment frame. Bodies smaller than 9 mm ignored, bodies over 250 faces replaced by their bounding box (`geometrie_cad.json`, `simplifications`). Cables not modelled.
2. **Surface sampling** once at connection (`_echantillonner`, `collisions.py:75-96`): every triangle is subdivided with a barycentric grid so points are at most 4 mm apart (`COLLISION_PAS_MM`), then voxel-downsampled to one point per 4 mm cube. Point counts I measured: base 83 802, turret 18 891, upper arm 20 517, forearm (elbow) 10 197, forearm (wrist) 4 115, wrist 4 944, tool holder 522 (after removing the CAD XYZ arrows with `collision_boite`).
3. **One KD-tree per segment** (`scipy.spatial.cKDTree`), built in the segment's own frame, plus its bounding box and bounding sphere (`Nuage`, `collisions.py:51-57`).
4. **Per pair** (`_distance_paire`, `collisions.py:179-190`):
   - broad phase: if the bounding spheres are further apart than the margin, done;
   - transform the *smaller* cloud into the frame of the *larger* one ($x = R_a^T(R_b x_b + p_b - p_a)$), so trees are never rebuilt: only points move;
   - keep only points inside the larger cloud's bounding box grown by the margin;
   - nearest-neighbour query with `distance_upper_bound = margin`.
5. **Table**: lowest $z$ of each cloud in the base frame, a dot product with the third row of $R$ (`collisions.py:201-210`).

```python
def _distance_paire(a, ra, pa, b, rb, pb, marge):        # collisions.py:179-190
    if np.linalg.norm((ra @ a.centre + pa) - (rb @ b.centre + pb)) > a.rayon + b.rayon + marge:
        return marge
    if len(a.points) < len(b.points):     # tree of the bigger one, points of the smaller one
        a, ra, pa, b, rb, pb = b, rb, pb, a, ra, pa
    x = b.points @ (rb.T @ ra) + (pb - pa) @ ra          # points of b in the frame of a
    proches = x[np.all((x > a.mini - marge) & (x < a.maxi + marge), axis=1)]
    if not len(proches):
        return marge
    d, _ = a.arbre.query(proches, k=1, distance_upper_bound=marge)
    return float(min(d.min(), marge))
```

Cost: $O(m \log n)$ per pair for $m$ query points against a tree of $n$ points. Documented: 1.6 ms median, 8 ms worst per pose, against the 20 ms cycle (`collisions.py` docstring and `webapp/LISEZ_MOI.md` section 9). The test asserts a median under 6 ms on 200 random poses (`test_collisions.py:110-119`). My runs: 2.5 to 4.5 ms per call.

### 9.3 Accuracy and validation

A distance between two sampled surfaces **overestimates** the true distance (the nearest sampled points are never closer than the nearest true surface points). Measured on 2026-11-24 with 4 mm sampling against 1 mm sampling: overestimate under 1 mm in 95 % of cases, 3.4 mm worst. So with a 10 mm margin the alarm triggers between about 6.6 and 10 mm of true distance (`collisions.py:10-17`). It is never optimistic: a true contact always gives a cloud distance under 3.4 mm, well inside the margin.

Validated against an independent computation: Cowork's J2 x J3 map in `geometrie_cad.json` (`carte_j2_j3`, 35 x 47 = 1645 cells at 6° steps, 1485 compared after excluding the axis stops), made with **python-fcl** on the full meshes. Same result on every compared cell (`test_meme_resultat_que_la_carte_du_cad`, `test_collisions.py:88-108`).

### 9.4 Why adjacent segments are not checked

Two segments connected by a joint touch by construction (the bearing, the shaft). More interesting: **their relative pose depends on one joint only**. So their contact is fully described by an interval of that joint, which is exactly what `PLAFONDS_CAD` is: each joint swept alone in 0.5° steps, first contact minus 5° (`geometrie_cad.json`, `limites_par_collision`). The contacts found are all between adjacent segments: J2 upper arm against turret, J3 forearm against upper arm, J5 wrist nut against fork. That is why a single-joint sweep is exact for them, while non-adjacent pairs, whose relative pose depends on several joints, need the full check.

### 9.5 Discrete checking, braking look-ahead, and the right to escape

Collision checking here is **discrete**: it checks poses, not the swept volume between poses.

- Planned trajectories: every 5th sample, 100 ms apart (`planif.py:246-247`). At the 33 deg/s wrist speed this is 3.3° between checks; the 10 mm margin is what covers the gap.
- Joint pursuit: the check is done at the **stopping point** $p + v|v|/(2 \cdot 0.8\,a)$ (`_point_d_arret`, `pilote.py:810-812`), not at the next position. If the stopping point collides, the arm brakes towards the last verified stopping point. Test: J3 needs 4.7° to stop at full speed, and it must stop before the margin, not in it (`test_3_le_jog_s_arrete_avant_l_obstacle`, `test_collisions.py:167-179`).
- Escape rule (`collision(q, depuis)`, `collisions.py:221-244`): if the arm is already inside the margin (model error, start pose), a small step is allowed if it does not get closer. Because the distance noise over a 0.2° step (0.5 mm, `BRUIT_MM`) hides the trend, the direction is judged with a probe 3° further (`SONDE_DEG`). Below half the margin it must move away clearly.

::: theory
**Background: alternatives.**

| Method | How | Trade-off |
|---|---|---|
| Spheres or capsules per link | analytic segment-segment distances | microseconds, very common on arms, but conservative and hand-tuned; bad for odd shapes like the turret |
| Convex decomposition + GJK/EPA (FCL, Bullet) | exact distance between convex pieces | fast and exact, but needs a decomposition and a C++ dependency |
| Triangle BVH (FCL OBB/RSS) | exact mesh distance | what Cowork used offline for the map |
| Signed distance fields | precomputed distance grid per link | O(1) queries, memory heavy, resolution-limited |
| **Point clouds + KD-trees (chosen)** | sampled surfaces, nearest neighbour | only numpy and scipy; any mesh works; error bounded by the sampling and known (3.4 mm); fast enough for 20 ms |
| Continuous (swept-volume, conservative advancement) | checks the motion between poses | guarantees no tunnelling; more complex |
:::

### 9.6 What it does not see

Cables, a tool mounted on the flange, objects on the table, and the gap between model and arm (signs of X and of the offset are assumptions). The web app manual says it does not replace Jibs' presence or the emergency stop (`webapp/LISEZ_MOI.md` section 9).

## 10. "Not verified on the arm": what it means, and how to verify it

The header of `tools/cinematique.py:11-16` states: "ce modèle N'EST PAS ENCORE VÉRIFIÉ SUR LE BRAS. Les longueurs viennent du modèle 3D. Le reste est supposé : la pose zéro est le bras vertical, les sens positifs sont ceux de SIGNES, et les trois axes du poignet se coupent en un point." What has been checked: the code is self-consistent (FK-IK round trips, Jacobian against finite differences, two FK implementations against each other, collision checker against FCL), and the 3D view moves like the real arm for the signs of J4 and J5. What has **not**: any measured tool position. All mm figures in the README (J1 ripple ±0.55 mm, corner error 2.6-3.3 mm, 13.5 mm drop) are joint readings passed through this unverified model.

### 10.1 A practical verification ladder (from cheap to thorough)

1. **Zero pose**: arm vertical with a spirit level or a plumb line on each link; flange height should be 783.88 mm above the underside of the base.
2. **Single-joint checks**: J2 = 90° should put the flange at shoulder height (246.68 mm), 537.2 mm in front, 12.81 mm to the left (`test_epaule_a_90_degres_bras_a_l_horizontale_vers_l_avant`, `test_cinematique.py:28-32`). Measure with a ruler or a height gauge. This also checks the sign of X and of the offset.
3. **A few poses with a ruler**: Jibs' to-do list since 2026-11-18, "deux ou trois mesures à la règle pour vérifier la cinématique" (JOURNAL_2026-11-17_18).
4. **Straightness**: run a straight line with a pen on paper, or past a dial gauge on a straight edge.
5. **Orientation**: `carre_3_cotes.seq`, does the tool head keep its orientation (J6 sign)?
6. **Fixed point from several configurations**: a pointed tool touching the same point with different J1/elbow/wrist configurations; the computed positions should coincide. This exposes errors that a single configuration hides.

### 10.2 Kinematic calibration (theory)

::: theory
**Background.** Write the FK as $x = f(q, \phi)$ with $\phi$ the geometric parameters (link lengths, offsets, axis directions, joint zero offsets $\delta_i$, base and tool transforms). Measure $N$ poses $x_k^{meas}$ at known joint readings $q_k$. Linearise: $\Delta x_k = x_k^{meas} - f(q_k, \phi_0) \approx J_\phi(q_k, \phi_0)\,\Delta\phi$. Stack all poses and solve the least-squares problem $\min\|\Delta X - J_\Phi\Delta\phi\|^2$, iterate (Gauss-Newton or Levenberg-Marquardt). Points to know:

- **Number of independent parameters** for a serial arm: $4R + 2P + 6$ (Everett, Hollerbach), so 30 for a 6R arm including base and tool. Joint zero offsets are among them.
- **Identifiability**: some parameters cannot be separated (e.g. a length along an axis and a translation of the tool); check the rank and condition number of the stacked $J_\Phi$; choose poses that excite all parameters (observability indices).
- **DH and parallel axes**: with J2 parallel to J3, a tiny misalignment moves the DH common normal very far, so DH parameters are discontinuous there. Calibration uses Hayati's modification (an extra rotation $\beta$ about $y$) or the product-of-exponentials formulation, which is continuous. This is another argument for this project's URDF/PoE-style chain.
- **Measurement**: position-only gives 3 equations per pose, so at least 10 poses for 30 parameters, in practice several times more. Tools: touch-point fixture, camera with AprilTags, laser tracker, or a ball bar.
- **Limits**: calibration does not remove backlash or encoder non-linearity; those set the floor. Here: J1 1.73° backlash, J2 about 3°, encoder errors up to 0.9° worst case. The project's own plan is a per-axis encoder correction table from the sweep (A_FAIRE, "Étalonnage logiciel des encodeurs").
:::

::: pitch
**How to say it in the interview (30 s).** "The kinematic model comes from the CAD and it is self-consistent: IK and FK round-trip on 2000 random poses, two implementations agree, the Jacobian matches finite differences. What I have not done is measure the real tool against it, so I do not claim an absolute accuracy. The biggest risks are the zero offsets, which I set by eye, one of them was 25 degrees off, and the backlash of J1 and J2. The next step is a few ruler measurements in poses that isolate each joint, then a touch-point calibration that identifies the joint offsets and lengths by least squares."
:::

## 11. Whiteboard drills

### 11.1 Planar 2R inverse kinematics (textbook form)

Link lengths $a_1, a_2$, angles from the x axis, target $(x, y)$:

$$x = a_1 c_1 + a_2 c_{12},\qquad y = a_1 s_1 + a_2 s_{12}$$

$$x^2 + y^2 = a_1^2 + a_2^2 + 2a_1a_2 c_2 \;\Rightarrow\; c_2 = \frac{x^2 + y^2 - a_1^2 - a_2^2}{2a_1a_2},\quad \theta_2 = \operatorname{atan2}\left(\pm\sqrt{1-c_2^2},\ c_2\right)$$

$$\theta_1 = \operatorname{atan2}(y, x) - \operatorname{atan2}(a_2 s_2,\ a_1 + a_2 c_2)$$

Reachable iff $|a_1 - a_2| \le \sqrt{x^2+y^2} \le a_1 + a_2$: here $|200 - 236.5| = 36.5$ mm to 436.5 mm for the wrist centre from the shoulder. The arm uses the same equations with angles from the vertical, so $x \leftrightarrow z$ (section 5.4).

### 11.2 Planar 2R Jacobian and its singularity

$$J = \begin{pmatrix} -a_1s_1 - a_2s_{12} & -a_2s_{12} \\ a_1c_1 + a_2c_{12} & a_2c_{12}\end{pmatrix},\qquad \det J = a_1a_2\sin\theta_2$$

Singular at $\theta_2 = 0$ (stretched) or $\pi$ (folded). For this arm: $200 \times 236.5 = 47\,300$ mm$^2$ times $\sin\theta_3$. Physically, when stretched, both joint velocities move the end point perpendicular to the arm line; nothing can move it along the line, and a request along that line needs infinite joint speed. Near it, small Cartesian moves need large joint moves; force-wise ($\tau = J^T F$), the arm can resist a large force along the line with almost no torque, which is why a straight arm "locks" under a radial load.

### 11.3 A singularity explained physically: the wrist

At $\theta_5 = 0$, J4 and J6 spin about the same line. Three joints, but only two independent rotation directions: the tool cannot rotate about the axis perpendicular to both the J5 axis and the tool axis without first moving J5. A tool path that requires that rotation near $\theta_5 = 0$ asks J4 and J6 to spin fast in opposite directions. In the project: the planner refuses with "trop proche d'une singularité" or slows down; the jog damps it; the IK keeps J4 and gives J6 the sum.

### 11.4 Derive the ZYZ wrist angles

Given $M = R_z(\alpha)R_y(\beta)R_z(\gamma)$, the last column is $(c_\alpha s_\beta, s_\alpha s_\beta, c_\beta)$ (the tool axis seen from frame 3), and the last row is $(-s_\beta c_\gamma, s_\beta s_\gamma, c_\beta)$. Hence $\beta = \operatorname{atan2}(\pm\sqrt{M_{02}^2+M_{12}^2}, M_{22})$, $\alpha = \operatorname{atan2}(M_{12}, M_{02})$, $\gamma = \operatorname{atan2}(M_{21}, -M_{20})$, valid when $s_\beta \ne 0$. Two solutions = wrist flip.

## Cheat sheet

1. Base frame: origin on J1 axis at the underside of the base, Z up, X forward (where the arm leans for J2 > 0), Y left, mm. Table at Z = -69.
2. Geometry: shoulder 246.68 mm (was 242.68 until 2026-11-25), $L_1$ 200, $L_2$ 236.5, $L_3$ 100.7, lateral offset 12.81 mm along the J2 axis (sign assumed). Flange at zero: (0, 12.81, 783.88).
3. Axes: Z, Y, Y, Z, Y, Z; zero pose = arm vertical; chain written URDF/PoE-style (`modele.chaine`), not DH. Equivalent DH: $d_1$ 246.68, $a_2$ 200, $d_3$ 12.81, $d_4$ 236.5, $d_6$ 100.7, offsets $-90°$ on $\theta_2$ and $+90°$ on $\theta_3$.
4. Rotations: matrices for composition and IK, ZYZ Euler ("lacet/tangage/roulis") for the user's tool orientation, rotation vectors (log/exp) for orientation error and interpolation, no quaternions.
5. IK: closed form, Pieper decoupling, wrist centre = flange minus 100.7 mm along the tool axis; J1 with offset (front/back 175° apart, not 180); J2/J3 law of cosines; J4-J6 ZYZ from $R_{03}^TR$; up to 8 solutions; filter by limits, nearest in max-norm.
6. Work pose (0, 35, 75, 0, -70, 0): flange (336.95, 12.81, 228.92), tool down.
7. Singularities: shoulder (wrist centre on the 12.81 mm cylinder), elbow ($q_3 = 0$), wrist ($q_5 = 0$). Zero pose is all three: rank 3.
8. Jacobian: geometric, per degree, signs included; tested by finite differences.
9. Jog: DLS on a Jacobian weighted by 150 mm/rad, damping $\lambda^2 = \varepsilon^2 - \sigma_{min}^2$ below $\varepsilon = 0.9$ mm/deg, CLIK pull-back gain 4/s, common speed scaling.
10. Lines: IK every 1 mm / 0.5°, refuse if a joint jumps > 8° or needs > 12x slowdown.
11. Smoothing: two moving averages, 0.8 s and 0.24 s: velocity bounded by construction, accel $= \Delta v/0.8$ (J2: 3.85/0.8 = 4.81 < 5), jerk-limited; +1.0 s per trajectory; corners cut by about $T|\Delta v|/8$.
12. Speeds: J1 9.4, J2 3.85, J3 9.5, wrist 33 deg/s; tool 40 mm/s default. X-lines limited by J2 to about 13.8 mm/s.
13. Execution: 50 Hz; pause, speed override and soft stop are time scaling of a fixed path.
14. Limits: tightest of learned limits, `LIMITES`, `PLAFONDS_CAD` (CAD first contact minus 5°).
15. Signs: (1, 1, 1, -1, -1, -1); J5 observed, J4 confirmed 25/11, J6 on trial.
16. Collisions: CAD meshes to 4 mm point clouds, one KD-tree per segment, 15 non-adjacent pairs + table, margin 10 mm, overestimate at most 3.4 mm, about 2-4 ms per pose, validated against python-fcl on 1485 cells. Adjacent pairs covered by joint caps.
17. Discrete checks: planner every 100 ms; pursuit at the braking point; the arm may always move away.
18. Not verified: no external measurement; README gives no absolute accuracy figure.

## Open points and honest limits

- **No external measurement of the tool.** The model is from the CAD; the three hypotheses (vertical zero, signs, concurrent wrist) plus the sign of X and of the 12.81 mm offset are unconfirmed. Present it as: "verified in software, measurement plan ready, first step is a ruler check of single-joint poses".
- **Zeros set by eye**, one found 25° off; limits of J2 and J3 to recheck after their zero changes.
- **J6 sign on trial**; old poses (`reverence`) and `demo.seq` still use the old J5 sense.
- **Shoulder height change of 2026-11-25** is uncommitted at the time of writing and not yet exercised on the arm: for the same target the real tool now goes 4 mm lower; A_FAIRE asks to replay `demo_lignes` at low speed first.
- **Backlash and encoder accuracy** (J1 1.73°, J2 about 3°, up to 0.9° encoder error) limit any accuracy claim; a per-axis encoder correction table is planned.
- **Planner is not time-optimal**, has a fixed 0.8 s acceleration time and adds 1 s per trajectory; acceptable for a demonstrator, Ruckig or TOPP-RA would be the next step if cycle time mattered.
- **Collision checking is discrete** and does not see cables, tools or objects; the jog has no joint-acceleration limit yet (A_FAIRE, low priority).
- **Documentation lags the code in places** (see the coordinator notes): several docs still describe the offset as missing, the shoulder at 242.68, or stream mode as never tried. In an interview, say that the code and `A_FAIRE.md` are the reference and that keeping docs synchronous with code is one of the lessons of the project.
