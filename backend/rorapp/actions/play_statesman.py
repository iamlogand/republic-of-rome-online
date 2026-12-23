from typing import Any, Dict, List, Optional
from rorapp.actions.meta.base import ActionBase
from rorapp.actions.meta.execution_result import ExecutionResult
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import RandomResolver
from rorapp.game_state.game_state_live import GameStateLive
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.force_strength import force_strength
from rorapp.helpers.game_data import get_senator_codes, load_senators, load_statesmen
from rorapp.models import AvailableAction, Faction, Game, Legion, Log, Senator, War

_STATESMAN_PREFIX = "statesman:"


class PlayStatesmanAction(ActionBase):
    NAME = "Play statesman"
    POSITION = 0

    @classmethod
    def is_allowed(
        cls, game_state: GameStateLive | GameStateSnapshot, faction_id: int
    ) -> Optional[Faction]:

        faction = game_state.get_faction(faction_id)
        if not faction:
            return None

        if not bool(faction.get_cards_by_prefix(_STATESMAN_PREFIX)):
            return None

        if (
            game_state.game.phase == Game.Phase.REVOLUTION
            and game_state.game.sub_phase == Game.SubPhase.PLAY_STATESMEN_CONCESSIONS
            and faction.has_status_item(FactionStatusItem.AWAITING_DECISION)
        ):
            return faction

        if (
            game_state.game.phase == Game.Phase.INITIAL
            and game_state.game.sub_phase == Game.SubPhase.PLAY_STATESMEN_CONCESSIONS
            and faction.has_status_item(FactionStatusItem.AWAITING_DECISION)
        ):
            return faction

        return None

    @classmethod
    def get_schema(
        cls, snapshot: GameStateSnapshot, faction_id: int
    ) -> List[AvailableAction]:

        faction = cls.is_allowed(snapshot, faction_id)
        if not faction:
            return []

        statesman_cards = faction.get_cards_by_prefix(_STATESMAN_PREFIX)

        statesmen_dict = load_statesmen()

        options = []
        for card in statesman_cards:
            statesman_code = card[len(_STATESMAN_PREFIX):]
            family_code = get_senator_codes(statesman_code)[0]

            # Skip if same statesman already in play
            if any(s.code == statesman_code and s.alive for s in snapshot.senators):
                continue

            # Skip if opponent controls the family senator
            if any(
                s.code == family_code
                and s.family
                and s.alive
                and s.faction
                and s.faction.id != faction_id
                for s in snapshot.senators
            ):
                continue

            display_name = next(
                (k for k, v in statesmen_dict.items() if v["code"] == statesman_code),
                statesman_code,
            )
            options.append({"value": card, "name": display_name})

        if not options:
            return []

        return [
            AvailableAction.objects.create(
                game=snapshot.game,
                faction=faction,
                base_name=cls.NAME,
                position=cls.POSITION,
                field_descriptors=[
                    {
                        "type": "select",
                        "name": "Statesman",
                        "options": options,
                    }
                ],
            )
        ]

    @classmethod
    def execute(
        cls,
        game_id: int,
        faction_id: int,
        selection: Dict[str, Any],
        random_resolver: RandomResolver,
    ) -> ExecutionResult:

        card = selection["Statesman"]
        statesman_code = card[len(_STATESMAN_PREFIX):]
        family_code = get_senator_codes(statesman_code)[0]

        statesmen_dict = load_statesmen()
        match = next(
            ((k, v) for k, v in statesmen_dict.items() if v["code"] == statesman_code),
            None,
        )
        if not match:
            return ExecutionResult(False, "Unknown statesman.")
        statesman_full_name, statesman_data = match

        faction = Faction.objects.get(game=game_id, id=faction_id)

        # Check for same-faction family senator to upgrade
        family_senator = Senator.objects.filter(
            game=game_id, code=family_code, family=True, alive=True, faction=faction_id
        ).first()

        # Fallback: check for unaligned family senator (in the forum)
        if not family_senator:
            family_senator = Senator.objects.filter(
                game=game_id, code=family_code, family=True, alive=True, faction__isnull=True
            ).first()

        if family_senator:
            senator = family_senator
            outgoing_display_name = senator.display_name
            # Upgrade existing family senator row to statesman
            senator.code = statesman_code
            senator.statesman_name = statesman_full_name
            senator.military = statesman_data["military"]
            senator.oratory = statesman_data["oratory"]
            senator.loyalty = statesman_data["base_loyalty"]
            senator.influence = max(senator.influence, statesman_data["influence"])
            senator.popularity = max(senator.popularity, statesman_data["popularity"])
            senator.faction = faction
            senator.save()
            # The rebel's Military rating is part of his revolt's strength (1.11.37)
            revolt = senator.revolts.exclude(status=War.Status.DEFEATED).first()
            if revolt:
                legions = Legion.objects.filter(campaign__commander=senator, destroyed=False)
                revolt.land_strength = force_strength(
                    sum(l.strength for l in legions), senator.military
                )
                revolt.save(update_fields=["land_strength"])
            Log.create_object(
                game_id=game_id,
                text=f"{outgoing_display_name} of {faction.display_name} became known as {senator.display_name}.",
            )
        else:
            # Independent statesman - look up family name from senator.json
            senators_dict = load_senators()
            family_senator_data = next(
                (v for v in senators_dict.values() if v["code"] == int(family_code)),
                None,
            )
            family_name = (
                next(
                    k for k, v in senators_dict.items() if v["code"] == int(family_code)
                )
                if family_senator_data
                else family_code
            )
            senator = Senator.objects.create(
                game_id=game_id,
                faction=faction,
                family_name=family_name,
                family=False,
                code=statesman_code,
                statesman_name=statesman_full_name,
                military=statesman_data["military"],
                oratory=statesman_data["oratory"],
                loyalty=statesman_data["base_loyalty"],
                influence=statesman_data["influence"],
                popularity=statesman_data["popularity"],
            )
            Log.create_object(
                game_id=game_id,
                text=f"{faction.display_name} played {senator.display_name} into their faction.",
            )

        # Remove card from faction hand
        faction.remove_card(card)
        faction.save()

        return ExecutionResult(True)
