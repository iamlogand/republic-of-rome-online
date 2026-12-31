from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.effects.meta.base import EffectBase, EffectResult
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import has_active_proposal
from rorapp.helpers.cold.dictator_appointment import appoint_dictator
from rorapp.models import Faction, Game, Log, Senator


class DictatorAppointmentResolveEffect(EffectBase):
    PRIORITY = 10

    @classmethod
    def validate(cls, game_state: GameStateSnapshot) -> bool:
        if not (
            game_state.game.phase == Game.Phase.SENATE
            and game_state.game.sub_phase == Game.SubPhase.DICTATOR_APPOINTMENT
            and not has_active_proposal(game_state.motions)
        ):
            return False

        # Collect unique factions that hold a consul senator
        consul_faction_ids = {
            s.faction_id
            for s in game_state.senators
            if s.faction_id
            and (
                s.has_title(Senator.Title.ROME_CONSUL)
                or s.has_title(Senator.Title.FIELD_CONSUL)
            )
        }
        if not consul_faction_ids:
            return False

        consul_factions = [f for f in game_state.factions if f.id in consul_faction_ids]
        # All consul-holding factions must have decided (SKIPPED or DONE)
        if not all(
            f.has_status_item(FactionStatusItem.SKIPPED)
            or f.has_status_item(FactionStatusItem.DONE)
            for f in consul_factions
        ):
            return False

        # If no faction skipped, a suggested dictator must exist
        any_skipped = any(
            f.has_status_item(FactionStatusItem.SKIPPED) for f in consul_factions
        )
        if not any_skipped:
            has_suggested = any(
                s.has_status_item(Senator.StatusItem.SUGGESTED_DICTATOR)
                for s in game_state.senators
            )
            if not has_suggested:
                return False

        return True

    @classmethod
    def execute(
        cls, game_id: int, snapshot: GameStateSnapshot, random_resolver: RandomResolver
    ) -> EffectResult:
        senators = list(Senator.objects.filter(game=game_id, alive=True))

        consul_faction_ids = {
            s.faction_id
            for s in senators
            if s.faction_id
            and (
                s.has_title(Senator.Title.ROME_CONSUL)
                or s.has_title(Senator.Title.FIELD_CONSUL)
            )
        }
        consul_factions = list(
            Faction.objects.filter(game=game_id, id__in=consul_faction_ids)
        )

        any_skipped = any(
            f.has_status_item(FactionStatusItem.SKIPPED) for f in consul_factions
        )

        if any_skipped:
            # At least one consul's faction skipped → go to election
            all_skipped = all(
                f.has_status_item(FactionStatusItem.SKIPPED) for f in consul_factions
            )
            if not all_skipped:
                Log.create_object(
                    game_id,
                    "Consuls could not agree on a Dictator.",
                )
            elif len(consul_factions) > 1:
                Log.create_object(
                    game_id,
                    "The Consuls declined to appoint a Dictator.",
                )

            # Clear SUGGESTED_DICTATOR from all senators
            for s in senators:
                s.remove_status_item(Senator.StatusItem.SUGGESTED_DICTATOR)
            Senator.objects.bulk_update(senators, ["status_items"])
            # Clear DONE and SKIPPED from consul-holding factions
            for f in consul_factions:
                f.remove_status_item(FactionStatusItem.DONE)
                f.remove_status_item(FactionStatusItem.SKIPPED)
            Faction.objects.bulk_update(consul_factions, ["status_items"])

            game = Game.objects.get(id=game_id)
            game.sub_phase = Game.SubPhase.DICTATOR_ELECTION
            game.save()
        else:
            # No skips — single-consul-faction case: appoint the SUGGESTED_DICTATOR senator
            suggested = next(
                (
                    s
                    for s in senators
                    if s.has_status_item(Senator.StatusItem.SUGGESTED_DICTATOR)
                ),
                None,
            )
            if not suggested:
                return EffectResult(executed=False)

            Log.create_object(
                game_id,
                f"The Consuls appointed {suggested.display_name} as Dictator.",
            )
            suggested.remove_status_item(Senator.StatusItem.SUGGESTED_DICTATOR)
            suggested.save()
            # Clear DONE from all factions
            factions = list(Faction.objects.filter(game=game_id))
            for f in factions:
                f.remove_status_item(FactionStatusItem.DONE)
            Faction.objects.bulk_update(factions, ["status_items"])

            appoint_dictator(game_id, suggested.id)

        return EffectResult()
