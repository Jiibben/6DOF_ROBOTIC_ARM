> **Corrected 2026-11-18.** This file is a design written in October 2026, before any code; it does not describe the running system (see `GUIDE_UTILISATION.md` and the two `config.h`). Its hardware values were aligned with the built arm on 2026-11-18: J2 row (53-tooth pulley, 88.33).

> Research note produced 2026-10-27 for the software specification. Confidence tags inside: [V]/[SRC] verified in a fetched source, [D] derived, [M]/[MIRROR] unverified, [UNCONFIRMED]/[VERIFY] open. Local file paths mentioned in the note refer to the research scratch area and are not part of the repository.

# Kinematics, IK, Trajectories and Teleoperation for the 6-DOF Student Arm

Status: research note for the specification. No code written. Items marked **[VERIFY]** were not confirmed against a primary source during this pass and must be checked before they are relied on. Searches were run on 2026-10-27; library versions and APIs change, so pin versions when adopting anything.

---

## 0. Arm summary (as given)

| Joint | Axis | Drive | Gear chain | Total ratio |
|---|---|---|---|---|
| J1 | base yaw | NEMA17 + 10:1 planetary + GT2 40T->145T | 10 x 3.625 | 36.25:1 |
| J2 | shoulder pitch | NEMA23 + 50:1 + HTD3M 30T->53T | 50 x 1.767 | 88.33:1 |
| J3 | elbow pitch | NEMA23 + 10:1 + HTD3M 20T->72T | 10 x 3.6 | 36:1 |
| J4 | forearm roll | Feetech ST3215 bus servo | direct/unknown | - |
| J5 | wrist pitch | Feetech ST3215 bus servo | direct/unknown | - |
| J6 | tool roll | Feetech ST3215 bus servo | direct/unknown | - |

Ratios check out arithmetically. Joint limits: J1 +/-170, J2 +/-100, J3 +/-130, J4 +/-180, J5 +/-95, J6 +/-180 degrees.

Axis sequence is yaw, pitch, pitch, roll, pitch, roll. This is the usual 6R anthropomorphic-with-wrist layout, so the standard kinematic tools apply directly.

---

## 1. Kinematic modelling

### 1.1 The spherical wrist, explained for a student

A "spherical wrist" is a wrist where the last three revolute axes (J4, J5, J6) all pass through one common point, the **wrist centre**. Geometrically, the wrist then only rotates the tool about that point, and the position of the wrist centre is set entirely by J1-J3.

Why it matters:
- It decouples the problem. Position of the wrist centre depends only on J1-J3; orientation depends on all six. This is what makes a closed-form IK possible (Section 3a).
- The arm here (roll-pitch-roll at the end) is a spherical wrist **only if** the J5 pitch axis physically intersects the J4 and J6 roll axes. If there is a lateral or longitudinal offset between them (common in 3D-printed wrists), the wrist is not spherical and Pieper's closed form does not apply directly; numerical IK is then the default (Section 3b).
- Pieper's result: a serial 6R manipulator with three consecutive intersecting axes has an analytic (closed-form) inverse kinematics solution. Background: Pieper, 1968 thesis; general treatment in Murray, Li, Sastry, *A Mathematical Introduction to Robotic Manipulation* (free PDF from Caltech: https://www.cds.caltech.edu/~murray/mlswiki/) **[VERIFY page]**.
- Modern Robotics ch. 6 (Inverse Kinematics) and the IK-Geo paper treat the decoupling explicitly: https://arxiv.org/pdf/2211.05737 (IK-Geo: Unified Robot Inverse Kinematics Using Subproblem Decomposition), and https://www.arxiv.org/pdf/2109.12411 (Zaplana et al., conformal geometric algebra IK for 6R arms).

### 1.2 Checking the spherical wrist in CAD (Fusion 360)

1. Put the model in the zero pose (all joints at their "home" angle, which the CAD should define as the joint-origin pose).
2. Create a construction axis on each revolute joint: J4 axis, J5 axis, J6 axis (Fusion: Construct > Axis Through Two Points / Axis Perpendicular at Point, or use the joint origin's Z-axis).
3. Measure the closest distance between each pair of axes (Fusion: Inspect > Measure, select two axes; it reports the minimum distance). For a spherical wrist, the J4-J5 and J5-J6 distances must be ~0 (within tolerance, e.g. < 0.1 mm), and the three axes must meet at one point.
4. Measure the distance from the wrist centre to the J1 axis and to J2/J3 axes. These become the link lengths for the DH/URDF table.
5. If the distances are non-zero, the offset itself is a DH parameter; record it rather than forcing the wrist to be spherical in the model.

Note: the J4 roll axis and J6 roll axis are the long axes of the forearm and tool; the J5 pitch axis should be perpendicular to both. Check perpendicularity as well as intersection.

### 1.3 Geometric parameters to measure (for a DH table or URDF)

For each joint i, record in the CAD model (in the zero pose, in mm and degrees):

- Joint axis direction (unit vector in base frame).
- A point on each joint axis (for the common-normal construction).
- Link length `a_i` (distance along x_i between z_{i-1} and z_i axes).
- Link twist `alpha_i` (angle between consecutive axes).
- Link offset `d_i` (distance along z_{i-1}).
- Joint angle offset `theta_i` (angle from the x-axis at zero pose to the model's zero).
- Joint zero offsets: the difference between the physical encoder zero and the CAD zero (this is usually set by calibration, Section 8).
- Tool offset: flange to TCP.

For a URDF, the same information is expressed as `<joint origin xyz rpy>` (parent-to-child transform at the joint zero) and `<axis xyz>` (joint axis in child frame), plus `<limit lower upper effort velocity>`, `<inertial>` (mass, CoM, inertia tensor) per link.

URDF specification: http://wiki.ros.org/urdf/XML/joint and http://wiki.ros.org/urdf/XML/link.

### 1.4 Convention: standard DH vs modified DH vs URDF / product of exponentials

| Convention | Pros | Cons | Use here? |
|---|---|---|---|
| Standard (Denavit-Hartenberg) | Textbook, everywhere | Singular when two consecutive axes are parallel (J2/J3 are parallel); awkward for a URDF | Only for teaching |
| Modified (Craig) DH | Cleaner for chained parallel axes; Craig, *Introduction to Robotics* | Still a parametrisation with singular cases; not what URDF uses | Acceptable if you want textbook DH |
| URDF joint frames (parent-to-child fixed transform + axis) | Native to simulators, ROS, Pinocchio, MuJoCo, Isaac, PyBullet, roboticstoolbox (ERobot) | Not a DH table; conversion needed for closed-form IK | **Recommended as source of truth** |
| Product of exponentials (screw axes, Lynch & Park) | Singularity-free parametrisation, clean Jacobians, the book's convention | Less familiar; URDF import needs conversion | Good for analysis; can be derived from URDF |

Recommendation: **URDF as the single source of truth** (joint origins and axes from CAD), with the **product-of-exponentials or DH derivation computed from the URDF** when a closed-form solver needs it. Reason: the URDF is what every simulator, visualisation tool (RViz, Foxglove, rerun) and dynamics library reads; a DH table is a derived artefact that is easy to get wrong.

Reference for product of exponentials: Lynch & Park, *Modern Robotics*, chapter 4 (Forward Kinematics), free preprint PDFs at http://hades.mech.northwestern.edu/images/archive/2/2a/20160920213548!Park-lynch.pdf (2016 preprint; the book is Cambridge University Press, 2017; the 2019 corrected preprint is available from the authors' site https://modernrobotics.northwestern.edu/ — personal use only per the preprint notice). Book site: https://modernrobotics.org.

Reference for DH: Siciliano, Sciavicco, Villani, Oriolo, *Robotics: Modelling, Planning and Control* (Springer, 2009) ch. 2 **[VERIFY URL]**.

### 1.5 Exporting URDF from Fusion 360

| Tool | Status / caveats |
|---|---|
| syuntoku14/fusion2urdf (https://github.com/syuntoku14/fusion2urdf) | Original Fusion 360 add-in; exports URDF, meshes (STL), and optional ROS/Gazebo launch files. Requires every link to be a separate component. Installed by copying the script into Fusion's API Scripts folder. The script modifies the design, so back up first. Forks exist (SpaceMaster85, nilutpolkashyap for ROS 2 and Gazebo Sim, a Python 3.12 fix). **[VERIFY]** maintenance status and compatibility with the current Fusion release. |
| cadop/fusion360descriptor | GUI exporter with joint preview and YAML config. **[VERIFY]** repository and licence. |
| daviddorf2023/ExportURDF | Early stage; Fusion 360, Onshape and SolidWorks planned, not complete. Not recommended yet. |
| Manual URDF writing from CAD measurements | Always works; Section 1.3 values are the input. Recommended fallback and a good sanity check on any exporter output. |

General caveats for any exporter:
- Joint origins are taken from CAD joint definitions; if the joints are not defined as Fusion joints with the right axes, the URDF is wrong silently. Check the exported `<axis>` and `<origin>` values against your Section 1.2 measurements.
- Inertia values come from CAD material densities; they are only as good as the material assumed (3D-printed PLA/PETG infill is not the CAD solid density, so masses are typically off by a large factor). See Section 7.
- Mesh units (mm vs m) are a common error. URDF is metres.
- Exporters commonly emit a 0-based `link_base` naming that you should rename consistently.

Sources: fusion2urdf README https://github.com/syuntoku14/fusion2urdf ; ROS Discourse announcement https://discourse.openrobotics.org/t/fusion-360-add-in-to-export-urdf/6944 ; ROS users list https://lists.ros.org/pipermail/ros-users/2018-November/077310.html.

---

## 2. Forward kinematics and IK libraries: comparison

Versions and "maintenance" are as of this search; re-check on the day of adoption.

| Library | Closed-form IK | URDF import | Speed | Dynamics | Maintenance | Python 3.11+ | Install friction |
|---|---|---|---|---|---|---|---|
| roboticstoolbox-python (Peter Corke) https://github.com/petercorke/robotics-toolbox-python, docs https://petercorke.github.io/robotics-toolbox-python/ | No general Pieper solver; numerical `ikine_LM`, `ikine_GN`, `ikine_NR` (per docs, **[VERIFY signatures]**); `ikine_a` is analytic only for specific built-in arm models **[VERIFY]** | Yes (ERobot from URDF) | Moderate (numerical IK is Python-side) | Yes (RNE, ABA, inertia) | Active | Yes (3.10+) | Low (pip) |
| ikpy https://github.com/Phylliade/ikpy | No (numerical, chain-based) | Yes (URDF-like chain) | Moderate | No | Low to moderate **[VERIFY]** | Yes | Low |
| Pinocchio https://github.com/stack-of-tasks/pinocchio | No general closed-form; fast analytical derivatives | Yes (native) | Very fast (C++) | Yes (ABA, RNEA, CRBA) | Active | Yes (conda/pip wheels) | Medium (conda usually easiest) |
| Pink (pin-pink, on Pinocchio) https://pypi.org/project/pin-pink/ | Task-based differential IK; API not yet stable per its docs | Via Pinocchio | Fast | Via Pinocchio | Active, pre-1.0 | Yes | Medium |
| PyBullet https://pybullet.org / https://github.com/bulletphysics/bullet3 | Built-in `calculateInverseKinematics` (damped least squares, no limits guarantee) | Yes (URDF native) | Fast | Yes (simple) | Largely unmaintained **[VERIFY]** | Yes | Low |
| MuJoCo https://mujoco.org / https://github.com/google-deepmind/mujoco | No closed-form; IK via separate package `mink` **[VERIFY]** | Yes (URDF import, MJCF preferred) | Very fast | Yes (strong) | Active (DeepMind) | Yes | Low |
| Klampt https://github.com/krishauser/Klampt | Numerical IK with constraints | Yes | Moderate | Yes | Active | Yes | Medium |
| placo https://github.com/rhoban/placo | Numerical QP-based IK, constraint-based | Yes | Fast (C++ core) | Limited | Active, smaller community **[VERIFY]** | Yes | Low to medium |
| pytransform3d https://dfki-ric.github.io/pytransform3d/ | Not an IK solver; transforms, URDF loader (UrdfTransformManager), visualisation | Yes (loader) | Fast enough | No | Active | Yes | Low |

Recommendation for this project:
- **Core kinematics and IK:** roboticstoolbox-python (readable, URDF-based, numerical IK with joint limits per docs **[VERIFY]**) for the spec's reference implementation.
- **Speed-critical or dynamics:** Pinocchio, once it is clear the Python side is the bottleneck.
- **Transforms and TF-like bookkeeping:** pytransform3d (quaternions, SE(3), URDF transform tree) or the Modern Robotics `modern_robotics` Python package (product-of-exponentials helpers) **[VERIFY URL]**.
- **Simulation:** MuJoCo for contact-rich work; PyBullet only for legacy scripts.

---

## 3. Inverse kinematics

### 3a. Closed form for a 6R arm with spherical wrist (Pieper / decoupling)

Procedure (standard, e.g. Craig ch. 4; Siciliano ch. 2; IK-Geo https://arxiv.org/pdf/2211.05737):

1. Given target pose (R_06, p_06) for the tool frame, compute the wrist centre p_w = p_06 - d_6 * R_06 * z_hat (d_6 = offset from wrist centre to flange/TCP along the tool axis; sign depends on frame).
2. Solve J1 from the projection of p_w on the base xy-plane: theta1 = atan2(p_wy, p_wx) and theta1 + pi (two solutions: "front" and "back").
3. Solve J2 and J3 (planar 2R problem in the arm plane) from the distance |p_w| and the link lengths using the law of cosines: cos(theta3) = (r^2 + s^2 - a2^2 - a3^2) / (2 a2 a3) for elbow-up/down (two solutions, +/- theta3); theta2 from atan2 with the appropriate offset.
4. With J1-J3 known, form R_03 and compute R_36 = R_03^T R_06.
5. Solve J4, J5, J6 from R_36 using Euler-angle decomposition with the roll-pitch-roll convention: theta5 = atan2(sqrt(r13^2 + r23^2)...), theta4 and theta6 from atan2 of the remaining elements. Two solutions for theta5 (wrist flip: (theta4+pi, -theta5, theta6+pi)).

Count of solutions: 2 (J1 front/back) x 2 (J2/J3 elbow up/down) x 2 (wrist flip) = **8 generic solutions** (background knowledge; the cited papers give the count for spherical-wrist 6R; **[VERIFY count in the IK-Geo paper]**).

Singularities (where the decomposition breaks down and the solution set becomes infinite or degenerate):
- **Wrist singularity:** theta5 = 0 (or 180 deg), J4 and J6 axes align; only theta4 + theta6 (or theta4 - theta6) is determined. Handle by setting theta4 = previous value (or 0) and solving theta6 accordingly.
- **Shoulder singularity:** the wrist centre lies on the J1 axis (p_w xy-projection = 0); J1 is undefined. Set J1 to its current value.
- **Elbow singularity:** the arm is fully straight or fully folded (sin theta3 = 0); the two elbow solutions merge and the Jacobian loses rank. Set theta3 to the current value.

Joint limits eliminate some of the 8 branches: with J1 +/-170 deg and J5 +/-95 deg, some branches are excluded; compute all 8, drop out-of-limit ones, pick the nearest in joint space to the current configuration (see 3c).

Practical point: the closed form is cheap (microseconds in Python) and gives exact solutions, which is ideal for pick-and-place from taught poses. It is only exact if the wrist really is spherical (Section 1.2).

Sources: Lynch & Park ch. 6 (Inverse Kinematics) http://hades.mech.northwestern.edu/images/archive/2/2a/20160920213548!Park-lynch.pdf ; Craig, *Introduction to Robotics* (Pearson) — no free URL verified **[VERIFY]**; IK-Geo https://arxiv.org/pdf/2211.05737 ; Zaplana et al. https://arxiv.org/pdf/2109.12411 ; Pieper result summarised in https://www.cds.caltech.edu/~murray/mlswiki/ **[VERIFY]**.

### 3b. Numerical IK

Formulation: find q minimising ||e(q)|| where e = (position error, orientation error as rotation vector from log(R_target R(q)^T)). Use the Jacobian J(q) from FK.

- **Newton / Gauss-Newton:** iterate dq = -J^+ e (pseudo-inverse). Fast local convergence, fails near singularities (J rank-deficient) and can diverge far from the solution.
- **Levenberg-Marquardt / damped least squares (DLS):** dq = J^T (J J^T + lambda^2 I)^{-1} e. lambda adapts to conditioning; robust near singularities; the default in most toolboxes. Used by roboticstoolbox `ikine_LM` (**[VERIFY]** name and defaults in docs), PyBullet, pykin (which reports LM faster and more accurate than Newton-Raphson in its README, https://pypi.org/project/pykin/0.1.13).
- **Pseudo-inverse with nullspace (task priority):** dq = J^+ e + (I - J^+ J) z, where z pulls towards mid-range joint positions or away from limits. Gives joint-limit avoidance and posture control for free; used in Siciliano ch. 3-5.
- **QP-based (differential IK with inequality constraints):** min ||J dq - e||^2 + w ||dq||^2 subject to joint position, velocity and acceleration bounds. Handles limits exactly; the basis of Pink, Pinocchio-based solvers and mink. Preferred when joint limits must never be violated during teleop (Section 4).

When to prefer numerical IK:
- The wrist is not spherical (offsets from printing).
- You want joint-limit-aware IK with a posture objective.
- You need to satisfy a partial task (e.g. draw a line with the tool pointing down, leaving tool roll free).
- Simulation or calibrated models where closed form does not match the real offsets.

Recommended pattern: closed-form for taught and computed poses (exact, global branch selection), numerical damped/QP IK for streaming Cartesian paths and for the non-spherical case, with the closed form used as an initial guess (warm start) when available.

### 3c. Solution continuity for streamed Cartesian paths

- **Branch selection:** always choose the solution nearest to the current joint state in a weighted joint metric (weight J1-J3 by their gear backlash tolerance if relevant). Never jump branches between control ticks; enforce a maximum joint step per tick (e.g. a few degrees at 50-100 Hz) and reject paths that violate it.
- **Damping near singularities:** DLS with lambda that grows as the manipulability falls; or a null-space posture term.
- **Manipulability measure (Yoshikawa):** w(q) = sqrt(det(J J^T)). Monitor w(q) along the path; warn or slow down when it drops below a threshold. Reference: Siciliano ch. 3; Yoshikawa 1985 (paper not URL-verified **[VERIFY]**).
- **Wrist singularity handling in streaming:** prefer the DLS solve over switching to closed form near theta5 = 0.

Lynch & Park ch. 5 (Velocity Kinematics and Statics) covers the Jacobian and manipulability; ch. 6 covers IK including iterative methods.

---

## 4. Trajectory generation

### 4.1 Joint space vs Cartesian space

- **Joint space:** interpolate joint angles; simple, always within joint limits if the endpoints are; the tool path is curved (fine for pick-and-place between taught poses; not for drawing a straight line).
- **Cartesian space:** interpolate the tool pose (position linear, orientation via slerp or constant); requires IK at every sample. Needed for line following and drawing.
- Line following in Cartesian space with IK per sample is the standard approach; joint-space interpolation between two IK solutions is the cheap alternative when the path is only "move from A to B".

### 4.2 Profile shapes

| Profile | Continuity | Notes |
|---|---|---|
| Trapezoidal | Velocity continuous, acceleration discontinuous (jerk infinite at transitions) | Standard for drivers with internal ramp; excites resonances |
| S-curve (jerk-limited, 7-segment) | Acceleration continuous, jerk bounded | Smoother; what Ruckig and most industrial controllers do |
| Quintic / minimum-jerk polynomial | Position, velocity, acc continuous; jerk continuous | Closed form, fixed duration, good for point-to-point with known end state; no explicit limit enforcement |
| Cubic spline / quintic spline through via points | C2 (cubic) or C4 (quintic) | Use with time parameterisation; check velocity/acc peaks after fitting |

### 4.3 Time synchronisation across axes

For point-to-point multi-axis motion, the trajectory duration is set by the slowest axis under its limits: T = max_i T_i(v_max_i, a_max_i, distance_i). Scale all axes to the same T (uniform time scaling) so that all arrive together and the path stays the same shape in joint space.

### 4.4 Time-optimal path parameterisation (TOPP-RA)

- Given a geometric path q(s) and per-joint velocity, acceleration (and optionally torque) bounds, TOPP-RA computes the time-optimal velocity profile along the path (Pham & Pham, IEEE T-RO 2018, vol. 34(3), pp. 645-659). Docs: https://toppra.readthedocs.io ; repository https://github.com/hungpham2511/toppra (the search returned a mirror under a different GitHub username; **[VERIFY]** canonical repo). Licence **[VERIFY]**.
- Fits Cartesian/drawing paths well: compute IK along a dense path, then time-parameterise the joint path with TOPP-RA. Output is a time-indexed joint trajectory; resample at the control rate.
- Does not give jerk limits directly; jerk must be added via post-smoothing or a jerk-limited resampler.

### 4.5 Ruckig (online trajectory generation)

- Paper: Berscheid & Kroeger, "Jerk-limited Real-time Trajectory Generation with Arbitrary Target States", RSS 2021, https://roboticsproceedings.org/rss17/p015.html; arXiv https://arxiv.org/abs/2105.04830.
- Project and docs: https://ruckig.com ; PyPI https://pypi.org/project/ruckig .
- Inputs: current state (position, velocity, acceleration per DOF), target state (position, velocity, acceleration), kinematic limits (max velocity, acceleration, jerk, optionally direction-dependent limits), and cycle time.
- Outputs: per-cycle position, velocity, acceleration setpoints for each DOF; time-optimal for state-to-state (per the paper and project description); supports intermediate waypoints (path + timing).
- Handles target changes mid-motion: the online interface recomputes from the current state, which is the important property for teleop and streamed targets.
- Licence: community version open source (the repository states an MIT-style licence **[VERIFY]**); a commercial "Pro" tier with extra features exists **[VERIFY]**.
- Python: `pip install ruckig` (PyPI). Verified from the search: the Python module exists; check the API page for current names (`Ruckig`, `InputParameter`, `OutputParameter`, `Result`) **[VERIFY]**.
- Caveat: online jerk-limited generators give a smooth reference, but it is a reference, not measured motion. Use it as the setpoint source, then feed into the driver as described in 4.6.

### 4.6 Driving servos that have their own internal ramp

This is the key integration problem. Two cases:

**Case A, dense setpoints.** The laptop/ESP32 sends a new target position every tick (50-100 Hz) and sets the driver's speed/acceleration to match the profile. The driver's internal ramp then only needs to track; set its acceleration large (so it does not add its own ramp) and its speed cap to the profile's velocity limit. Risk: the internal ramp adds lag and smoothing, so the arm will track the profile late by a variable amount, and joints with different internal ramp settings desynchronise.

**Case B, sparse waypoints.** Send one target per segment with per-axis speed and acceleration chosen so that all axes arrive at the same time (speed_i = distance_i / T and acceleration chosen to fit the trapezoid in T). Each driver then executes its own trapezoid. Risk: the internal profile is trapezoidal (jerk-unlimited at transitions) and the timing depends on the driver's own clock and accuracy; a mid-motion target change is only smooth if the driver supports it.

Recommended approach (single best option for this arm): **Case A with the laptop owning the profile, and the driver ramp made as small as possible.**
- Generate the reference with Ruckig (or a TOPP-RA + jerk-limit resampler) on the laptop at the control rate (50-100 Hz).
- Each tick, send the setpoint position from the profile to each driver and set the driver's speed cap to the profile's peak velocity for that axis and its acceleration to the profile's peak acceleration (or the maximum the driver supports, so its internal ramp is not active).
- Keep all axes on the same clock: the same timestamp and the same cycle, so the joints remain synchronised through the profile rather than through the drivers' own ramps.
- For the ST3215 bus servos, the same principle applies: write Goal_Position each tick and set Acceleration and speed to the profile limits (see Section 5 for register names and LeRobot practice).

Dynamixel analogue: ROBOTIS e-manual describes Profile Velocity and Profile Acceleration as the motion-profile limits for the servo's internal trajectory in position control; the same issue arises (community discussion on profile velocity limiting: https://community.robotis.us/t/changing-profile-velocity-under-position-control-mode/668 ; https://community.robotis.us/t/dynamixel-mx-106t-2-0-opencm9-04-arduino-ide-current-based-position-control-mode-profile-velocity/793 ; drive-mode overview https://robotis.us/dynamixel-drive-modes-and-their-various-capabilities- ). The official e-manual page was not retrieved **[VERIFY]**.

Makerbase closed-loop CAN drivers: the spec says they accept absolute position, speed (RPM) and acceleration and run their own ramp. The official SERVO42D/57D CAN protocol manual was not retrieved in this pass **[VERIFY frame IDs, units of acceleration, whether an in-flight target update is accepted]**. Get the manual from the MKS/Makerbase GitHub before finalising the driver layer.

---

## 5. Teleoperation and leader-follower

### 5.1 Typical rates and latency

- Leader arm read and follower command at 50-200 Hz is common in hobby/research leader-follower systems; LeRobot's default recording/control loop runs at 30 fps (check the current default in LeRobot config **[VERIFY]**).
- Latency budget (rough target for this arm, to be validated): leader read 1-5 ms, USB serial and ESP32 relay 2-5 ms, driver ramp and motor lag 20-100 ms (depends on configured acceleration). The dominant term is usually the driver's internal ramp, not the bus.
- Safety: clamp each joint to its limit and to a maximum per-tick change; hold last position on communication timeout; use a "fail to hold" state rather than extrapolating.

### 5.2 Smoothing and filtering of leader input

- Use a low-pass (first-order exponential or 2nd-order Butterworth at 5-15 Hz) on the leader joint readings; reject spikes from encoder quantisation (12-bit = 0.088 deg per step on ST3215).
- Apply the same velocity and acceleration limits as the follower (so the follower is never asked for something the profile cannot follow).
- Deadband around leader zero to suppress jitter from the leader's own noise.

### 5.3 Reference designs

| System | Servos | What they do (from public sources) | Source |
|---|---|---|---|
| LeRobot (Hugging Face) | Feetech STS3215 (SO-100/SO-101) and Dynamixel (Koch) | Motor bus classes (FeetechMotorsBus, DynamixelMotorsBus), calibration, leader-follower teleop loop | https://github.com/huggingface/lerobot ; docs mirror https://www.mintlify.com/huggingface/lerobot/motors/feetech |
| SO-100 / SO-101 (TheRobotStudio) | Feetech STS3215 | Community-standard low-cost arm; LeRobot's reference | https://github.com/TheRobotStudio/SO-ARM100 **[VERIFY URL]** |
| Koch v1.1 | Dynamixel XL330/XL430 | Leader-follower in LeRobot | https://github.com/jess-moss/koch-v1-1 **[VERIFY URL]** |
| GELLO | Dynamixel | Low-cost teleop leader for bimanual; reads leader joints | https://github.com/wuphilipp/gello_software **[VERIFY URL]** |
| ALOHA (Stanford / ALOHA 2) | Dynamixel | Leader-follower bimanual imitation learning; smoothing and high-rate loop | https://github.com/tonyzhaozh/aloha **[VERIFY URL]** |

Register-level facts (from LeRobot Feetech tables, **[VERIFY in src/lerobot/motors/feetech/tables.py]** — the search did not return the file contents):
- Goal_Position (position target, 0-4095 for 12-bit encoder).
- Acceleration (per-axis, register on the ST3215 SCServo control table; LeRobot sets it high so the internal ramp is short).
- P_Coefficient (position loop gain; LeRobot's SO-100 config lowers it from default to reduce shaking **[VERIFY value]**).
- Maximum_Acceleration (limit on the Acceleration register **[VERIFY]**).
- Write rate: the teleop loop writes Goal_Position each cycle at the loop rate; reads Present_Position in a sync-read to reduce bus traffic.

Action: pull the actual values from LeRobot's `tables.py` and its `feetech` motor bus implementation (https://github.com/huggingface/lerobot/tree/main/src/lerobot/motors/feetech) before writing the spec.

---

## 6. Backlash compensation in software

### 6.1 Models

- **Dead-zone (backlash) model:** output position changes only after the input has moved more than the backlash width b. Equivalent to a hysteresis operator; the standard model in robot control literature (e.g. Tuovinen & Tuovinen, and classic work by Tao & Kokotovic on adaptive backlash inverse) **[VERIFY URLs]**.
- **Hysteresis (Prandtl-Ishlinskii, Bouc-Wen):** smooth models; used when backlash is combined with friction.
- **Direction-dependent offset:** learned or fixed; for a gear with backlash b, the output lags by b/2 each side of centre.

### 6.2 Dual encoders

Motor-side encoder (ST3215 magnetic 12-bit on J4-J6; for J1-J3, the stepper is closed-loop only on the motor shaft in the Makerbase case) plus output-side encoder: the difference is the backlash and gear-train compliance. With only motor-side feedback, backlash is invisible to the controller.

### 6.3 Approach options

- **Approach from a consistent direction:** always end moves in the same direction (e.g. approach from below); add a fixed overshoot-and-return. Cheapest and most effective for pick-and-place; costs cycle time.
- **Direction-dependent offset compensation:** add +b/2 or -b/2 to the command depending on the sign of the last move direction. Requires knowing b, typically 0.5-1 deg on J1-J3 as budgeted.
- **Output-side closed loop:** a joint-angle encoder after the reduction removes backlash from the feedback loop; the motor loop then fights the backlash by design. This is the industrial standard (FANUC and Siemens offer backlash compensation parameters; see Section 9). Costs: a second encoder per joint and more controller complexity.
- **Motor-side only:** only compensates the mean offset; does not fix the reversal error.

Limits:
- Software compensation cannot fix backlash inside a control loop it does not see. Without output encoders the residual error is roughly the backlash width minus whatever is identified.
- Belt drives (GT2/HTD3M) have elasticity and tooth-to-tooth backlash that is much smaller in clean-tooth designs but grows with wear; re-measure periodically.
- Planetary gearboxes: check the specification sheet. Good planetaries are typically < 1 arcmin **[VERIFY vendor spec]**, which would make the 0.5-1 deg budget dominated by the belt and the 3D-printed mounts. This is a key point for the spec: measure before accepting the budget.

Recommended: measure backlash per joint by a reversal test (move +10 deg, measure output with a dial indicator or AprilTag, move -10 deg, measure again). Add the measured half-width as a direction offset; re-measure after belt tensioning.

Industry references: FANUC backlash compensation (parameter-based, per axis, on the controller) and Siemens SINUMERIK "backlash compensation" (per-axis with measured table) **[VERIFY URLs; search was not run for these]**.

---

## 7. Dynamics and research-platform extras

### 7.1 Gravity compensation

- Needed for the stepper joints (J1-J3): with the drivers in position mode, a gravity-loaded J2 and J3 sag under torque; closed-loop drivers counteract this but with a steady-state error and a holding-current cost. Compute gravity torque from URDF masses and CoMs; feed as feed-forward current or leave to the driver's stiffness.
- ST3215 bus servos (J4-J6) are lightweight wrist axes; gravity compensation matters less, but J5 (wrist pitch) carries the tool mass.

### 7.2 Identifying masses and inertias

- Start from CAD mass properties (Fusion 360: Inspect > Mass Properties) and the assumed material density; correct for infill and wall fraction by weighing each printed part and scaling.
- Measure the total mass of motors and electronics and add them as point masses.
- Full dynamic identification: excitation trajectory + least squares on the regressor (Gautier & Khalil). Reference: Siciliano ch. 7 (Dynamics) and Gautier, Khalil identification papers **[VERIFY URLs]**.

### 7.3 Simulation choices (from URDF)

| Simulator | Strength | Note |
|---|---|---|
| MuJoCo https://mujoco.org | Accurate contact, fast, Python bindings, best for learning | Load URDF (import) or convert to MJCF |
| PyBullet https://pybullet.org | Simple, URDF native | Low maintenance |
| Genesis https://genesis-world.readthedocs.io **[VERIFY URL]** | GPU-parallel, URDF import, newer | Still evolving |
| Isaac Lab https://isaac-sim.github.io/IsaacLab/ **[VERIFY]** | GPU, learning-focused, large setup | Heavy install (NVIDIA GPU) |

Recommendation: start with MuJoCo (URDF import) for research; keep URDF as the single source; add Isaac Lab only if RL on GPU becomes a goal.

### 7.4 Logging formats and tooling

- **MCAP** https://mcap.dev: self-describing container for ROS-style and custom messages; Foxglove viewer https://foxglove.dev reads it. Good for synchronised multi-rate logs.
- **Parquet** (Arrow) https://parquet.apache.org: columnar, good for offline analysis and what LeRobot uses for trajectory data.
- **HDF5** https://www.hdfgroup.org/solutions/hdf5/: widely used in ML datasets; less friendly for streaming writes.
- **rerun.io** https://rerun.io: live visualisation and logging for robotics data; Python SDK.
- LeRobot dataset format (Parquet for tabular data plus video files, with per-episode metadata): https://github.com/huggingface/lerobot **[VERIFY exact format version]**.

---

## 8. Calibration of kinematic parameters

Why: 3D-printed links deform and shift (a few tenths of a mm to mm); gear and belt offsets, encoder zeros and joint zero offsets are not in the CAD. Error in link lengths propagates into TCP error; typical uncalibrated errors for printed arms are on the order of mm at the tip.

Methods:
1. **Touch a known point from several configurations:** place a pointed tool on a fixed fixture; collect joint angles for N poses; solve least squares for DH/URDF parameters (Hayati-Mirmirani style method, or general nonlinear least squares). Simplest and hardware-cheap.
2. **Camera / AprilTag:** mount AprilTags on the links or the tool, observe from a fixed camera, fit kinematics to the observed poses (Lynch & Park ch. 6 and standard calibration references). Good accuracy; needs a camera calibrated itself.
3. **Least squares on DH parameters:** general method: minimise sum of squared TCP position errors over all parameters (link lengths, offsets, joint zero offsets), with N >= number of parameters poses and good excitation.

Expected gain: uncalibrated printed arms often reach 1-5 mm TCP error; a good calibration can reduce this to sub-millimetre in the workspace (vendor and research numbers vary; **[VERIFY with a specific study]**). Gain is limited by the encoder resolution (ST3215: 4096 steps per turn, 0.088 deg per step) and by backlash (Section 6), which calibration does not remove.

Sources: Lynch & Park ch. 6 http://hades.mech.northwestern.edu/images/archive/2/2a/20160920213548!Park-lynch.pdf ; Siciliano ch. 2 **[VERIFY]**.

---

## 9. ROS 2 / MoveIt 2 versus plain Python

What ROS 2 / MoveIt 2 adds:
- Standard message types and tooling (RViz, rosbag2 logging, TF2 transform tree, action servers for trajectories, controllers via ros2_control).
- MoveIt 2 for collision-aware planning (OMPL, Pilz, Cartesian path planners), with IK plugins (KDL, IKFast, TRAC-IK) and many robot packages to reuse.
- Hardware drivers exist for many arms, but this arm's bus servos and CAN drivers would still need a custom ros2_control hardware interface.

What plain Python gives:
- Direct control of the ESP32 bridge at 50-100 Hz without a middleware layer; fewer moving parts; easy to debug for a student project.
- Fast iteration on IK and trajectory code in one process.

Justification for "no ROS for now, URDF kept ROS-compatible": the bottleneck is the ESP32 bridge and driver behaviour (Section 4.6), not middleware. ROS adds latency-tolerant plumbing but does not solve driver ramps. Keep the URDF in the standard format so it can be loaded into MoveIt 2 later with no changes. Reference: MoveIt 2 docs https://moveit.picknik.ai/ ; ros2_control https://control.ros.org/ ; URDF specification http://wiki.ros.org/urdf .

---

## Sources

Verified in this pass (from search results):
- Lynch & Park, Modern Robotics, preprint PDFs: http://hades.mech.northwestern.edu/images/archive/2/2a/20160920213548!Park-lynch.pdf ; http://hades.mech.northwestern.edu/images/archive/7/7f/20170504034625!MR.pdf ; book site https://modernrobotics.org ; authors' site https://modernrobotics.northwestern.edu/
- IK-Geo, subproblem decomposition: https://arxiv.org/pdf/2211.05737
- Zaplana et al., 6R IK in CGA: https://arxiv.org/pdf/2109.12411
- Ruckig, Berscheid & Kroeger (RSS 2021): https://roboticsproceedings.org/rss17/p015.html ; https://arxiv.org/abs/2105.04830 ; PyPI https://pypi.org/project/ruckig
- TOPP-RA docs: https://toppra.readthedocs.io (linked from the project README)
- fusion2urdf: https://github.com/syuntoku14/fusion2urdf ; ROS Discourse https://discourse.openrobotics.org/t/fusion-360-add-in-to-export-urdf/6944
- roboticstoolbox-python: https://github.com/petercorke/robotics-toolbox-python ; docs https://petercorke.github.io/robotics-toolbox-python/
- Pink / pin-pink: https://pypi.org/project/pin-pink/0.1.0
- pytransform3d (JOSS and docs): https://joss.theoj.org/papers/10.21105/joss.01159.pdf ; https://dfki-ric.github.io/pytransform3d/
- pykin README (LM vs NR): https://pypi.org/project/pykin/0.1.13
- LeRobot Feetech docs mirror: https://www.mintlify.com/huggingface/lerobot/motors/feetech
- ROBOTIS community posts: https://community.robotis.us/t/changing-profile-velocity-under-position-control-mode/668 ; https://community.robotis.us/t/dynamixel-mx-106t-2-0-opencm9-04-arduino-ide-current-based-position-control-mode-profile-velocity/793 ; https://robotis.us/dynamixel-drive-modes-and-their-various-capabilities-
- Kollmorgen DS402 profile acceleration (reference only): https://webhelp.kollmorgen.com/akd/english/Content/CANopen/Object%206083h%20profile%20acceleration.htm
- MathWorks TOPP-RA example (reference): https://www.mathworks.com/help/robotics/ug/generate-time-optimal-trajectories-with-velocity-and-acceleration-limits-using-toppra-solver.html

Not verified (cited from memory; check before relying): Pieper (1968 thesis); Craig, *Introduction to Robotics*; Siciliano et al., *Robotics: Modelling, Planning and Control*; Murray/Li/Sastry notes (https://www.cds.caltech.edu/~murray/mlswiki/); Yoshikawa manipulability (1985); Hayati-Mirmirani calibration; Gautier & Khalil identification; MuJoCo, MCAP, Foxglove, rerun.io, Parquet, HDF5, Genesis, Isaac Lab project URLs; GELLO, ALOHA, Koch, SO-100 repository URLs (listed with VERIFY tags); FANUC and Siemens backlash compensation documentation; Makerbase/MKS CAN protocol manual (not found).

---

## Uncertainties

1. **Makerbase CAN protocol:** frame IDs, units for speed (RPM) and acceleration, whether the driver accepts a new absolute target while moving (needed for dense streaming), and how it reports position. Not retrieved. This is the largest single unknown for Section 4.6.
2. **ST3215 register names and defaults:** Acceleration, Maximum_Acceleration, P_Coefficient, and Goal_Position units. Partly from memory; confirm against LeRobot `tables.py` and the Feetech SCS/STS protocol manual.
3. **roboticstoolbox-python API names:** `ikine_LM`, `ikine_GN`, `ikine_NR`, and what `ikine_a` supports for a custom 6R model. Confirm in the docs.
4. **Ruckig licence and Python API names:** community licence and exact class names. Confirm on ruckig.com.
5. **TOPP-RA canonical repository and licence:** search returned a mirror; confirm the upstream repo.
6. **Exporter maintenance:** whether fusion2urdf works with the current Fusion 360 release; untested.
7. **Eight-solution count and wrist-singularity handling for a 6R spherical wrist:** stated from standard theory; confirm against IK-Geo or Craig.
8. **Backlash figures:** the 0.5-1 deg budget is given; whether planetary gearboxes contribute most of it or the belts do is not established. Needs measurement.
9. **Calibration accuracy gains:** the 1-5 mm to sub-mm figure is an estimate, not from a cited study.
10. **Dynamixel profile semantics:** the official e-manual page was not retrieved; community posts only.
11. **Industrial backlash documentation (FANUC, Siemens):** cited from general knowledge; no URLs verified.
12. **Whether the wrist as designed is spherical:** must be checked in CAD (Section 1.2) before choosing closed-form vs numerical IK.
