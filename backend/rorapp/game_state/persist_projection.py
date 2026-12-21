from typing import Any

from django.db.models import ForeignKey, Model

from rorapp.game_state.game_state_projection import GameStateProjection, _field_snapshot
from rorapp.models import Log


def persist_projection(projection: GameStateProjection) -> None:
    """Save all state from a projection to the database."""

    # Ordered so that FK targets are saved before FK sources.
    # E.g. campaigns must be saved before legions that reference them.
    ordered_lists: list[list[Any]] = [
        projection.wars,
        projection.factions,
        projection.provinces,
        projection.enemy_leaders,
        projection.senators,
        projection.campaigns,
        projection.legions,
        projection.fleets,
    ]

    # First pass: save new objects (placeholder negative IDs) to get real IDs
    id_map: dict[int, int] = {}
    for obj_list in ordered_lists:
        for obj in obj_list:
            if obj.id is not None and obj.id < 0:
                placeholder_id = obj.id
                _remap_foreign_keys(obj, id_map)
                obj.id = None
                obj.save()
                id_map[placeholder_id] = obj.id

    # Second pass: remap any references to placeholder IDs, then save only changed objects
    for obj_list in ordered_lists:
        for obj in obj_list:
            _remap_foreign_keys(obj, id_map)
            initial = projection._initial_state.get(obj.id)
            if initial is None or _field_snapshot(obj) != initial:
                obj.save()

    if _field_snapshot(projection.game) != projection._initial_game_state:
        projection.game.save()

    for message in projection.log_messages:
        Log.create_object(projection.game.id, message)


def _remap_foreign_keys(obj: Model, id_map: dict[int, int]) -> None:
    if not id_map:
        return
    for field in type(obj)._meta.get_fields():
        if isinstance(field, ForeignKey):
            value = getattr(obj, field.attname)
            if value is not None and value in id_map:
                setattr(obj, field.attname, id_map[value])
