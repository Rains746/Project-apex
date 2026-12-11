"""Module F: Autonomous Controller — action state machine, conflict prevention, and E-stop."""

from __future__ import annotations

from enum import Enum
from typing import Optional

from app.models.schemas import AgentAction, GameStateSnapshot
from apex_ai.decision.engine import HybridDecisionEngine
from apex_ai.navigation.astar import NavigationEngine
from apex_ai.perception.detector import PerceptionOutput
from apex_ai.state.intelligence import GameStateIntelligence
from apex_ai.tactics.policies import select_policy


class ControllerActionState(str, Enum):
    IDLE = "IDLE"
    MOVING = "MOVING"
    ENGAGING = "ENGAGING"
    RELOADING = "RELOADING"
    HEALING = "HEALING"
    EMERGENCY_HALT = "EMERGENCY_HALT"


class AutonomousController:
    """Arbitrates perception, state, decision, navigation, and tactics into safe simulator actions."""

    def __init__(
        self,
        intelligence: GameStateIntelligence,
        decision_engine: HybridDecisionEngine,
        navigation: NavigationEngine,
    ) -> None:
        self.intelligence = intelligence
        self.decision_engine = decision_engine
        self.navigation = navigation
        self.state: ControllerActionState = ControllerActionState.IDLE
        self.emergency_stopped: bool = False
        self._reload_cooldown_ticks: int = 0

    def trigger_emergency_stop(self) -> None:
        self.emergency_stopped = True
        self.state = ControllerActionState.EMERGENCY_HALT

    def reset_emergency_stop(self) -> None:
        self.emergency_stopped = False
        self.state = ControllerActionState.IDLE

    def step(
        self,
        snapshot: GameStateSnapshot,
        perception: Optional[PerceptionOutput] = None,
    ) -> AgentAction:
        """Execute one autonomous control cycle and return a validated AgentAction."""
        if self.emergency_stopped or snapshot.health <= 0.0:
            self.state = ControllerActionState.EMERGENCY_HALT if self.emergency_stopped else ControllerActionState.IDLE
            return AgentAction(action_type="IDLE")

        # Prevent conflicting commands while reload animation is active
        if self._reload_cooldown_ticks > 0:
            self._reload_cooldown_ticks -= 1
            self.state = ControllerActionState.RELOADING
            return AgentAction(action_type="IDLE")

        situation = self.intelligence.update(snapshot, perception)
        decision = self.decision_engine.decide(situation)
        policy = select_policy(snapshot.mode)
        tactical_out = policy.select_action(situation, decision.directive, self.navigation)
        action = tactical_out.action

        if action.action_type == "RELOAD":
            self._reload_cooldown_ticks = 3
            self.state = ControllerActionState.RELOADING
        elif action.action_type == "USE_MEDKIT":
            self.state = ControllerActionState.HEALING
        elif action.action_type == "FIRE":
            self.state = ControllerActionState.ENGAGING
        elif action.action_type == "MOVE":
            self.state = ControllerActionState.MOVING
        else:
            self.state = ControllerActionState.IDLE

        return action
