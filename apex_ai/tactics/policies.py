"""Module E: Tactical Engine — Independent policies for Multiplayer and Battle Royale."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from app.models.schemas import AgentAction, GameMode, TacticalDirective, Vector3
from apex_ai.navigation.astar import NavigationEngine
from apex_ai.state.intelligence import TacticalSituation


@dataclass(frozen=True)
class TacticalDecisionOutput:
    action: AgentAction
    target_destination: Optional[Vector3] = None


class BaseTacticalPolicy:
    def select_action(
        self,
        sit: TacticalSituation,
        directive: TacticalDirective,
        nav: NavigationEngine,
    ) -> TacticalDecisionOutput:
        raise NotImplementedError


class MultiplayerTacticalPolicy(BaseTacticalPolicy):
    """Objective-driven, team-aware tactical policy for Multiplayer simulation."""

    def __init__(self, primary_objective_pos: Optional[Vector3] = None) -> None:
        self.primary_objective_pos = primary_objective_pos or Vector3(x=0.0, y=0.0, z=20.0)

    def select_action(
        self,
        sit: TacticalSituation,
        directive: TacticalDirective,
        nav: NavigationEngine,
    ) -> TacticalDecisionOutput:
        s = sit.snapshot

        if directive.strategy == "RELOAD" or sit.needs_reload:
            return TacticalDecisionOutput(action=AgentAction(action_type="RELOAD"))

        if directive.strategy == "HEAL" and s.health < 85.0:
            return TacticalDecisionOutput(action=AgentAction(action_type="USE_MEDKIT"))

        if directive.strategy == "ENGAGE" and sit.nearest_enemy and s.ammo_in_mag > 0:
            if sit.nearest_enemy.distance_m <= 25.0:
                return TacticalDecisionOutput(action=AgentAction(action_type="FIRE", duration_ms=50))

        # Avoid crowding teammates if one is within 2m
        teammates = [e for e in s.visible_entities if e.label == "teammate" and e.distance_m < 2.0]
        if teammates:
            return TacticalDecisionOutput(
                action=AgentAction(action_type="MOVE", move_vector=Vector3(x=0.8, y=0.0, z=0.2))
            )

        dest = self.primary_objective_pos
        plan = nav.compute_navigation(sit, dest, attempting_move=True)
        return TacticalDecisionOutput(
            action=AgentAction(action_type="MOVE", move_vector=plan.next_move_vector),
            target_destination=dest,
        )


class BattleRoyaleTacticalPolicy(BaseTacticalPolicy):
    """Survival-first, safe-zone and loot-aware policy for Battle Royale simulation."""

    def select_action(
        self,
        sit: TacticalSituation,
        directive: TacticalDirective,
        nav: NavigationEngine,
    ) -> TacticalDecisionOutput:
        s = sit.snapshot

        if directive.strategy == "RELOAD" or sit.needs_reload:
            return TacticalDecisionOutput(action=AgentAction(action_type="RELOAD"))

        if (directive.strategy == "HEAL" or sit.is_low_health) and s.health < 70.0:
            return TacticalDecisionOutput(action=AgentAction(action_type="USE_MEDKIT"))

        # Safe-zone survival overrides looting/engagement
        if sit.outside_safe_zone and s.safe_zone is not None:
            dest = s.safe_zone.center
            plan = nav.compute_navigation(sit, dest, attempting_move=True)
            return TacticalDecisionOutput(
                action=AgentAction(action_type="MOVE", move_vector=plan.next_move_vector),
                target_destination=dest,
            )

        if directive.strategy == "LOOT" and sit.nearest_loot and sit.nearest_loot.position:
            dest = sit.nearest_loot.position
            plan = nav.compute_navigation(sit, dest, attempting_move=True)
            return TacticalDecisionOutput(
                action=AgentAction(action_type="MOVE", move_vector=plan.next_move_vector),
                target_destination=dest,
            )

        if directive.strategy == "ENGAGE" and sit.nearest_enemy and s.ammo_in_mag > 0:
            if sit.nearest_enemy.distance_m <= 20.0:
                return TacticalDecisionOutput(action=AgentAction(action_type="FIRE", duration_ms=50))

        dest = s.safe_zone.center if s.safe_zone else Vector3(x=0.0, y=0.0, z=0.0)
        plan = nav.compute_navigation(sit, dest, attempting_move=True)
        return TacticalDecisionOutput(
            action=AgentAction(action_type="MOVE", move_vector=plan.next_move_vector),
            target_destination=dest,
        )


def select_policy(mode: GameMode) -> BaseTacticalPolicy:
    if mode == GameMode.BATTLE_ROYALE:
        return BattleRoyaleTacticalPolicy()
    return MultiplayerTacticalPolicy()
