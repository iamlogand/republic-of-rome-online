from typing import Any

from django.db.models import ForeignKey, Model

from rorapp.game_state.game_state_projection import GameStateProjection, field_snapshot
from rorapp.models import (
    Campaign,
    EnemyLeader,
    Faction,
    Fleet,
    Legion,
    Log,
    Province,
    Senator,
    War,
)


def persist_projection(projection: GameStateProjection) -> None:
    """Save all state from a projection to the database."""

    # Ordered so that FK targets are saved before FK sources.
    # E.g. campaigns must be saved before legions that reference them.
    ordered_lists: list[tuple[str, type[Model], list[Any]]] = [
        ("wars", War, projection.wars),
        ("factions", Faction, projection.factions),
        ("provinces", Province, projection.provinces),
        ("enemy_leaders", EnemyLeader, projection.enemy_leaders),
        ("senators", Senator, projection.senators),
        ("campaigns", Campaign, projection.campaigns),
        ("legions", Legion, projection.legions),
        ("fleets", Fleet, projection.fleets),
    ]

    # First pass: save new objects (placeholder negative IDs) to get real IDs
    id_map: dict[int, int] = {}
    # Primary keys are unique only within a model.
    newly_created: set[tuple[type, int]] = set()
    for _key, _model_cls, obj_list in ordered_lists:
        for obj in obj_list:
            if obj.id is not None and obj.id < 0:
                placeholder_id = obj.id
                _remap_foreign_keys(obj, id_map)
                obj.id = None
                obj.save()
                id_map[placeholder_id] = obj.id
                newly_created.add((type(obj), obj.id))

    # Second pass: remap any references to placeholder IDs, then save only changed objects
    for _key, _model_cls, obj_list in ordered_lists:
        for obj in obj_list:
            object_key = (type(obj), obj.id)
            if object_key in newly_created:
                continue
            _remap_foreign_keys(obj, id_map)
            initial = projection._initial_state.get(object_key)
            if initial is None or field_snapshot(obj) != initial:
                obj.save()

    # Third pass: soft-delete objects removed from projection lists.
    # Reverse order so FK sources are handled before FK targets.
    soft_delete_fields = {
        "legions": "destroyed",
        "fleets": "destroyed",
        "campaigns": "dissolved",
        "enemy_leaders": "dead",
    }
    unsupported_removal_keys = {"senators", "factions", "provinces"}
    for key, model_cls, obj_list in reversed(ordered_lists):
        surviving_ids = {obj.id for obj in obj_list}
        removed_ids = projection._initial_ids[key] - surviving_ids
        if not removed_ids:
            continue
        if key in unsupported_removal_keys:
            raise RuntimeError(
                f"persist_projection does not support removing {key} "
                f"(IDs: {removed_ids}). This is likely a bug in a measure's "
                f"project() method."
            )
        soft_delete_field = soft_delete_fields.get(key)
        if soft_delete_field:
            model_cls.objects.filter(id__in=removed_ids).update(  # type: ignore[attr-defined]
                **{soft_delete_field: True}
            )
        elif key == "wars":
            War.objects.filter(id__in=removed_ids).update(
                status=War.Status.DEFEATED, unprosecuted=False
            )

    if field_snapshot(projection.game) != projection._initial_game_state:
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
