from __future__ import annotations

from enum import Enum
from typing import List, Tuple, TYPE_CHECKING

from pydantic import BaseModel, ConfigDict

from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.game_state.persist_projection import persist_projection

if TYPE_CHECKING:
    from rorapp.models import Game, Measure, Motion


class GroupType(Enum):
    NONE = "none"
    CONCESSIONS = "concessions"
    RECRUITMENT = "recruitment"
    DEPLOYMENT = "deployment"


class ParameterSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MeasureBase:
    parameter_schema: type[ParameterSchema] = ParameterSchema
    group_type: GroupType = GroupType.NONE

    _required_overrides = frozenset(
        {
            "is_available",
            "get_options",
            "sanitize",
            "validate",
            "project",
            "get_description",
            "get_named_senator_ids",
        }
    )

    def __init_subclass__(cls, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        missing = {
            name for name in cls._required_overrides if name not in cls.__dict__
        }
        if missing:
            raise TypeError(
                f"{cls.__name__} must implement: {', '.join(sorted(missing))}"
            )

    @classmethod
    def validate_parameters(cls, parameters: dict) -> None:
        cls.parameter_schema.model_validate(parameters)

    @classmethod
    def is_available(cls, projection: GameStateProjection) -> Tuple[bool, List[str]]:
        """Whether this measure type can be added given the projected game state.
        Returns (available, reasons) where reasons explains why it's unavailable."""
        return False, ["Not yet available"]

    @classmethod
    def get_options(cls, projection: GameStateProjection) -> dict:
        """Return valid parameter choices given the projected game state."""
        return {}

    @classmethod
    def sanitize(cls, options: dict, parameters: dict) -> dict:
        """Remove parameter values that are no longer valid given the options.
        Returns a new dict with invalid values cleared."""
        return parameters

    @classmethod
    def validate(cls, projection: GameStateProjection, parameters: dict) -> List[str]:
        """Return validation errors for the given parameters (empty = valid)."""
        return []

    @classmethod
    def project(cls, projection: GameStateProjection, parameters: dict) -> None:
        """Mutate the projection to reflect this measure's effect on game state."""
        pass

    @classmethod
    def get_description(cls, game_id: int, parameters: dict) -> str:
        """Generate a human-readable description of this measure."""
        return ""

    @classmethod
    def get_named_senator_ids(cls, parameters: dict) -> List[int]:
        """Return senator IDs that should be marked NAMED_IN_PROPOSAL."""
        return []

    @classmethod
    def prepare_for_voting(
        cls, game: "Game", motion: "Motion", parameters: dict
    ) -> None:
        """Called after a motion is submitted for voting.

        Override this to set up measure-specific state at submission time,
        such as marking senators with ACCUSED or CONSENT_REQUIRED status
        for prosecution measures.
        """
        pass

    @classmethod
    def execute(
        cls, game_id: int, parameters: dict, measure: "Measure | None" = None
    ) -> None:
        """Execute this measure's effects and persist to the database."""
        snapshot = GameStateSnapshot(game_id)
        projection = GameStateProjection(snapshot)
        cls.project(projection, parameters)
        persist_projection(projection)

