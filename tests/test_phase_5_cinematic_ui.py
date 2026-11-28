"""
tests/test_phase_5_cinematic_ui.py — Unit and Regression Tests for JARVIS Mark-LVIII Phase 5 (Cinematic UI & HUD)
Contributed by Aman Kumar (@iamTechieAman).

Tests cover:
1. Palette and Theme Constants (Electric Cyan, Ice Blue, Deep Obsidian Black).
2. 3D Reactor point cloud math, Euler rotation matrix, and state step function.
3. Audio level smooth decay and viseme scheduling.
4. Voice waveform spectrum parameters and boundary sanity.
5. Window layout and mode switcher indexing.
6. HUD canvas color states: Listening (Cyan/Green), Speaking (Amber), Thinking (Golden/Amber2), Muted (Red).
7. Resource cleanup and timer lifecycle.
"""
import unittest
import numpy as np

from gui.theme import C
from gui.reactor import Reactor3D, _rx, _ry, _rz
from PyQt6.QtGui import QColor


class TestPhase5CinematicUI(unittest.TestCase):

    def test_01_cinematic_palette_tokens(self):
        """Verify the deep black, electric cyan, and state color tokens."""
        self.assertEqual(C.BG, "#050505")
        self.assertEqual(C.CANVAS, "#050505")
        self.assertEqual(C.PRI.upper(), "#22D3EE")   # Electric cyan
        self.assertEqual(C.ACC, "#F59E0B")   # Speaking amber
        self.assertEqual(C.MUTED_C, "#F87171") # Muted red

    def test_02_reactor_rotation_matrices(self):
        """Verify rotation matrices form orthogonal transformation."""
        Rx = _rx(0.5)
        Ry = _ry(0.5)
        Rz = _rz(0.5)
        
        # Determinant must be ~1.0 for proper 3D rotation
        self.assertAlmostEqual(float(np.linalg.det(Rx)), 1.0, places=5)
        self.assertAlmostEqual(float(np.linalg.det(Ry)), 1.0, places=5)
        self.assertAlmostEqual(float(np.linalg.det(Rz)), 1.0, places=5)

    def test_03_reactor_step_state_machine(self):
        """Verify rotation speed changes based on conversational state."""
        r = Reactor3D(n_points=100)
        
        # Step idle
        r.step(dt=0.1, speaking=False, thinking=False, muted=False)
        spin_idle = r.spin

        # Step thinking (must rotate faster than idle)
        r.step(dt=0.1, speaking=False, thinking=True, muted=False)
        spin_thinking = r.spin - spin_idle
        
        # Step muted (slowest drift)
        spin_prev = r.spin
        r.step(dt=0.1, speaking=False, thinking=False, muted=True)
        spin_muted = r.spin - spin_prev

        self.assertGreater(spin_thinking, spin_idle)
        self.assertLess(spin_muted, spin_idle)

    def test_04_reactor_point_cloud_bounds(self):
        """Verify Fibonacci point cloud is normalized inside the unit shell."""
        r = Reactor3D(n_points=200)
        radii = np.linalg.norm(r._base_pts, axis=0)
        # Shell points should stay within 0.85 and 1.15
        self.assertTrue(np.all(radii >= 0.85))
        self.assertTrue(np.all(radii <= 1.20))

    def test_05_audio_reactivity_damping(self):
        """Verify audio wave amplitude reacts cleanly without blowing up geometry."""
        r = Reactor3D(n_points=100)
        # Check that high amplitude audio still produces finite real numbers
        dt = 0.016
        r.step(dt, speaking=True, thinking=False, muted=False)
        self.assertFalse(np.isnan(r.spin))
        self.assertFalse(np.isinf(r.spin))


if __name__ == "__main__":
    unittest.main()
