"""Phase 7, 8 & 9 tests for Navigation Engine, Tactical Policies, and Autonomous Controller."""

from __future__ import annotations

import os
import sys
import unittest

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from app.models.schemas import GameMode, GameStateSnapshot, SafeZoneState, Vector3  # noqa: E402
from apex_ai.controller.autonomous import AutonomousController, ControllerActionState  # noqa: E402
from apex_ai.decision.engine import HybridDecisionEngine  # noqa: E402
from apex_ai.decision.groq_client import GroqStrategicAdvisor  # noqa: E402
from apex_ai.navigation.astar import NavigationEngine  # noqa: E402
from apex_ai.state.intelligence import GameStateIntelligence  # noqa: E402


class TestPhase789NavTacticsController(unittest.TestCase):
    def test_astar_avoids_obstacle_wall_and_recovers_when_stuck(self) -> None:
        nav = NavigationEngine(cell_size_m=2.0, stuck_ticks_threshold=3)
        nav.add_obstacle_cell(1, 0)
        nav.add_obstacle_cell(1, 1)
        nav.add_obstacle_cell(1, -1)

        path = nav.find_path(Vector3(x=0.0, y=0.0, z=0.0), Vector3(x=6.0, y=0.0, z=0.0))
        self.assertGreater(len(path), 1)
        for wp in path:
            self.assertNotEqual(nav.world_to_grid(wp), (1, 0))

        # Trigger stuck recovery after 1 initial sample + 3 stationary ticks
        snap = GameStateSnapshot(
            session_id="s-nav",
            tick=1,
            mode=GameMode.MULTIPLAYER,
            health=100.0,
            ammo_in_mag=30,
            ammo_reserve=90,
            position=Vector3(x=0.0, y=0.0, z=0.0),
            current_objective="Capture Alpha",
        )
        sit = GameStateIntelligence().update(snap)
        for _ in range(4):
            plan = nav.compute_navigation(sit, Vector3(x=10.0, y=0.0, z=0.0), attempting_move=True)
        self.assertTrue(plan.stuck_detected)

    def test_battle_royale_rotates_to_safe_zone_when_outside(self) -> None:
        ctrl = AutonomousController(
            intelligence=GameStateIntelligence(),
            decision_engine=HybridDecisionEngine(GroqStrategicAdvisor(api_key="")),
            navigation=NavigationEngine(),
        )
        snap = GameStateSnapshot(
            session_id="s-br",
            tick=1,
            mode=GameMode.BATTLE_ROYALE,
            health=85.0,
            ammo_in_mag=25,
            ammo_reserve=60,
            position=Vector3(x=120.0, y=0.0, z=0.0),
            current_objective="Survive",
            safe_zone=SafeZoneState(
                center=Vector3(x=0.0, y=0.0, z=0.0),
                radius_m=80.0,
                shrink_countdown_s=10.0,
                player_inside=False,
            ),
        )
        action = ctrl.step(snap)
        self.assertEqual(action.action_type, "MOVE")
        self.assertLess(action.move_vector.x, 0.0)
        self.assertEqual(ctrl.state, ControllerActionState.MOVING)

    def test_controller_reload_cooldown_and_emergency_stop_lockout(self) -> None:
        ctrl = AutonomousController(
            intelligence=GameStateIntelligence(),
            decision_engine=HybridDecisionEngine(GroqStrategicAdvisor(api_key="")),
            navigation=NavigationEngine(),
        )
        empty_snap = GameStateSnapshot(
            session_id="s-ctrl",
            tick=1,
            mode=GameMode.MULTIPLAYER,
            health=100.0,
            ammo_in_mag=0,
            ammo_reserve=60,
            position=Vector3(x=0.0, y=0.0, z=0.0),
            current_objective="Capture Alpha",
        )
        a1 = ctrl.step(empty_snap)
        self.assertEqual(a1.action_type, "RELOAD")
        self.assertEqual(ctrl.state, ControllerActionState.RELOADING)

        # Next tick must hold IDLE while reload completes (conflict prevention)
        a2 = ctrl.step(empty_snap)
        self.assertEqual(a2.action_type, "IDLE")

        # Emergency stop locks controller
        ctrl.trigger_emergency_stop()
        a3 = ctrl.step(empty_snap)
        self.assertEqual(a3.action_type, "IDLE")
        self.assertEqual(ctrl.state, ControllerActionState.EMERGENCY_HALT)


if __name__ == "__main__":
    unittest.main()
