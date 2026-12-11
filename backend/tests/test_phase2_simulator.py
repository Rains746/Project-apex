"""Phase 2 tests for Headless FPS Simulator and /ws/simulator WebSocket bridge."""

from __future__ import annotations

import os
import sys
import tempfile
import unittest

from fastapi.testclient import TestClient

# Allow importing unity_simulator/headless_sim.py cleanly
REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from app.core.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models.schemas import AgentAction, GameMode, Vector3  # noqa: E402
from unity_simulator.headless_sim import HeadlessFpsSimulator  # noqa: E402


class TestPhase2Simulator(unittest.TestCase):
    def setUp(self) -> None:
        self.tmpdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmpdir.name, "test_phase2.db")
        self.token = "phase2-token"
        settings = Settings(api_token=self.token, db_path=self.db_path)
        self.app = create_app(settings)
        self.client_ctx = TestClient(self.app)
        self.client = self.client_ctx.__enter__()
        self.headers = {"Authorization": f"Bearer {self.token}"}

    def tearDown(self) -> None:
        self.client_ctx.__exit__(None, None, None)
        self.tmpdir.cleanup()

    def test_multiplayer_movement_fire_reload_and_capture(self) -> None:
        sim = HeadlessFpsSimulator(mode=GameMode.MULTIPLAYER)
        sim.objective_pos = Vector3(x=0.0, y=0.0, z=1.5)

        move_forward = AgentAction(action_type="MOVE", move_vector=Vector3(x=0.0, y=0.0, z=1.0))
        for _ in range(5):
            sim.step(move_forward, dt=0.05)

        self.assertGreater(sim.position.z, 1.0)

        sim.step(AgentAction(action_type="FIRE"), dt=0.05)
        self.assertEqual(sim.ammo_in_mag, 29)

        sim.step(AgentAction(action_type="RELOAD"), dt=0.05)
        self.assertEqual(sim.ammo_in_mag, 30)
        self.assertEqual(sim.ammo_reserve, 119)

        for _ in range(110):
            snap = sim.step(AgentAction(action_type="IDLE"), dt=0.05)
        self.assertTrue(sim.mission_completed)
        self.assertIn("Mission Complete", snap.current_objective)

    def test_battle_royale_safe_zone_damage_and_medkit(self) -> None:
        sim = HeadlessFpsSimulator(mode=GameMode.BATTLE_ROYALE)
        sim.position = Vector3(x=150.0, y=0.0, z=0.0)
        snap = sim.step(AgentAction(action_type="IDLE"), dt=1.0)

        self.assertIsNotNone(snap.safe_zone)
        self.assertFalse(snap.safe_zone.player_inside)
        self.assertLess(snap.health, 100.0)

        prev_health = snap.health
        snap_healed = sim.step(AgentAction(action_type="USE_MEDKIT"), dt=0.05)
        self.assertGreater(snap_healed.health, prev_health)

    def test_simulator_websocket_updates_runtime_and_respects_estop(self) -> None:
        self.client.post(
            "/api/v1/agent/start",
            json={"mode": "BATTLE_ROYALE", "objective": "Survive"},
            headers=self.headers,
        )

        sim = HeadlessFpsSimulator(mode=GameMode.BATTLE_ROYALE)
        sim.health = 72.5
        sim.ammo_in_mag = 18

        with self.client.websocket_connect("/ws/simulator") as ws:
            ws.send_text(sim.snapshot().model_dump_json())
            reply = ws.receive_json()
            self.assertIn(reply["action_type"], ("IDLE", "MOVE", "RELOAD", "USE_MEDKIT", "FIRE"))

            status_res = self.client.get("/api/v1/agent/status", headers=self.headers)
            self.assertEqual(status_res.status_code, 200)
            self.assertAlmostEqual(status_res.json()["health"], 72.5)
            self.assertEqual(status_res.json()["ammo_in_mag"], 18)

            self.client.post(
                "/api/v1/agent/emergency-stop",
                json={"reason": "Phase 2 E-stop test"},
                headers=self.headers,
            )
            ws.send_text(sim.snapshot().model_dump_json())
            estop_reply = ws.receive_json()
            self.assertEqual(estop_reply["status"], "EMERGENCY_STOP")


if __name__ == "__main__":
    unittest.main()
