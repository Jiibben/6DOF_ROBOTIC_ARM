# Kinematics and trajectories

> **Corrected 2026-11-18.** This file is a design written in October 2026, before any code; it does not describe the running system (see `GUIDE_UTILISATION.md` and the two `config.h`). Its hardware values were aligned with the built arm on 2026-11-18: link lengths from the CAD.

Covers REQ-F02, F04, F05, F06, F10, REQ-P04/P05. Research basis: research/kinematics_motion.md.

## 1. The model: URDF first

The arm's geometry lives in **one file**, `urdf/arm.urdf`, exported from Fusion (or written by hand from measurements) and consumed unchanged by the kinematics library, the simulator and the live viewer. Anything else (a DH table for the closed-form IK, the product-of-exponentials screw axes) is *derived* from the URDF in code, never typed in by hand. Reason: a DH table is easy to get wrong and is singular for the parallel J2/J3 axes in the standard convention; URDF is what every tool reads.

Frames: `base` (J1 axis, z up), `link1…link6`, `flange` (J6 output), `tool` (TCP, configurable). Units in the URDF are metres and radians.

## 2. What to measure in Fusion (and the spherical-wrist check)

A spherical wrist means the three last axes (J4 forearm roll, J5 wrist pitch, J6 tool roll) meet at one point, the wrist centre. If they do, the IK splits into a 3-joint position problem and a 3-joint orientation problem with an exact solution.

In the assembly at the zero pose:

1. For each joint J1…J6, create a construction axis on the joint (the Fusion joint's rotation axis).
2. **Measure the minimum distance** between J4 and J5, and between J5 and J6 (Inspect → Measure, two axes). Spherical wrist ⇔ both ≈ 0 (< 0.2 mm). Also check J5 ⟂ J4 and J5 ⟂ J6.
3. Record for every joint, in the base frame: a point on the axis (x, y, z) and the axis direction (unit vector). This is all a URDF needs (`origin xyz rpy` and `axis xyz` per joint are built from it). It is also all the product-of-exponentials form needs.
4. Record the flange frame (point + orientation) at the zero pose and the TCP offset.
5. Record the joint limits (already in the guide) and the masses, centres of mass and inertia tensors per link from Inspect → Mass Properties; correct the masses by weighing the printed parts (CAD density ≠ PETG with infill).
6. Define the **zero pose** physically: a pose you can reproduce with a jig or a level (e.g. all links vertical/horizontal). The same pose defines `zero_j` in ENCODERS §7.

Exporter: `fusion2urdf` (or a fork) does steps 3–5 automatically if every link is a separate component and the joints are real Fusion joints; verify its output against your measurements (mesh units, joint axes). Manual URDF is the fallback and takes an hour for six joints.

If step 2 gives a non-zero offset, the wrist is not spherical: keep the offset in the URDF and use the numerical IK (§4.2). Do not force the model.

## 3. Forward kinematics and Jacobian

Library: **roboticstoolbox-python** (`ERobot` from URDF, `fkine`, `jacob0`, manipulability) as the readable reference; **Pinocchio** when speed or dynamics matter (FK + Jacobian in microseconds, RNEA for gravity torques, REQ-F12). Both load the same URDF. `pytransform3d` for transform bookkeeping. Versions pinned in `pyproject.toml`.

## 4. Inverse kinematics

### 4.1 Closed form (if the wrist is spherical)

Pieper decoupling: wrist centre `p_w = p_tool − d_6·R·ẑ`; J1 from `atan2(p_wy, p_wx)` (2 solutions), J2/J3 from the planar triangle to `p_w` (2 solutions), then `R_36 = R_03ᵀ R` gives J4/J5/J6 as a roll-pitch-roll decomposition (2 solutions). Up to 8 solutions; those outside joint limits are dropped; the one nearest the current configuration (weighted joint distance) is chosen. Singularities handled explicitly: wrist (J5 = 0: J4+J6 only defined jointly → keep J4 at its current value), shoulder (wrist centre on the J1 axis), elbow (arm fully stretched). Cost: microseconds. Use: taught/computed poses (REQ-F04), initial guess for the numerical solver.

### 4.2 Numerical (always available)

Damped least squares / Levenberg–Marquardt on the pose error, with joint-limit avoidance in the null space; QP-based differential IK (`pink` on Pinocchio) when limits must be hard during streaming. Use: non-spherical wrist, Cartesian path streaming (continuity from warm start, small steps), partial tasks (tool pointing down, roll free).

### 4.3 Continuity rules for streaming

Never jump IK branch between ticks; cap the joint step per tick (consistent with REQ-P07); monitor Yoshikawa manipulability `√det(JJᵀ)` and slow the path (time scaling) below a threshold instead of fighting the singularity; reject a path offline if any sample violates limits or the step cap.

## 5. Trajectory generation

| Use case | Pipeline | Library |
|---|---|---|
| Joint move to a pose (pick-and-place) | jerk-limited point-to-point in joint space, all joints time-synchronised | Ruckig (offline or online) |
| Cartesian path (drawing, lines) | dense geometric path in SE(3) → IK per sample → joint path → time-optimal parameterisation under velocity/acceleration limits → resample at 100 Hz → jerk-limited smoothing | TOPP-RA then Ruckig as a filter |
| Teleoperation | filtered input → Ruckig online from the measured state each tick | Ruckig |
| Taught sequences | via-points with cubic/quintic splines, velocity-continuous | own code or Ruckig waypoints |

Ruckig (community edition, MIT) gives per-tick position/velocity/acceleration for each joint under velocity, acceleration and jerk limits and accepts a new target at any tick — this is the property that makes it the backbone of both teleop and the dense-setpoint stream (MOTION_CONTROL §1). TOPP-RA (MIT) gives the time-optimal timing of a fixed path. Both have pip wheels; confirm the current API names at adoption.

Limits are per joint in SI, loaded from `calibration/limits.yaml`, with the slow-mode set at 10 % (REQ-S05).

## 6. Simulation (REQ-F10)

MuJoCo from the URDF (via its URDF importer or a converted MJCF) behind the same bridge interface as the real arm; PyBullet is the lighter fallback. The simulator is used for (a) checking every trajectory against limits before hardware, (b) developing IK/paths without the arm, (c) later, dynamics and learning. Backlash and belt compliance are *not* simulated in v1.

## 7. Performance expectations

With 0.088° joint resolution on all six joints and a reach of r metres, one encoder LSB at the tool is ≈ 1.5·10⁻³·r. Link lengths (Q3, 2026-10-27): biceps 200.0 mm, forearm 236.5 mm, wrist 100.7 mm (CAD values; the October estimate was 200 / 200 / 100), so r ≈ 0.54 m and one LSB at the tool ≈ 0.77 mm. Repeatability near 2 mm (REQ-P03) and path error of a few mm before kinematic calibration is the realistic starting point for a printed arm; calibration (ENCODERS §7) typically halves that.

## 8. What ROS 2 would add, for the record

Collision-aware planning (MoveIt 2), RViz, standard drivers and a message bus between processes. None of that solves the driver-ramp problem that dominates this arm's motion quality, and all of it reads the same URDF. The plan is "URDF now, ROS later if a planner or vision pipeline makes it worth it".
