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
