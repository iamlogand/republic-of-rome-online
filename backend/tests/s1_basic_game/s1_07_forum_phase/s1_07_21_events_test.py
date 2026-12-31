from typing import Callable

import pytest

from rorapp.actions.attempt_assassination import AttemptAssassinationAction
from rorapp.actions.resolve_new_alliance import ResolveNewAllianceAction
from rorapp.actions.resolve_storm_at_sea import ResolveStormAtSeaAction
from rorapp.actions.select_enemy_leader_to_die import SelectEnemyLeaderToDieAction
from rorapp.classes.concession import Concession
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.game_effect_item import GameEffect
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.helpers.cold.elect_governor import assign_governor
from rorapp.effects.helpers.cold.handle_event import handle_storm_at_sea
from rorapp.effects.senate_phase_end import SenatePhaseEndEffect
from rorapp.engine import execute_action, submit_action, tick
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.hrao import set_hrao
from rorapp.helpers.cold.provinces import province_static_fields
from rorapp.helpers.hot.game_data import load_enemy_leaders
from rorapp.helpers.hot.senator_properties import get_display_name_with_faction
from rorapp.models import (
    AvailableAction,
    Campaign,
    EnemyLeader,
    Faction,
    Fleet,
    Game,
    Legion,
    Log,
    Measure,
    Province,
    Senator,
    War,
)
from tests.helpers import create_test_motion


def _setup_initiative_roll(game: Game, faction: Faction) -> None:
    game.phase = Game.Phase.FORUM
    game.sub_phase = Game.SubPhase.INITIATIVE_ROLL
    game.deck = ["senator:18"]
    game.save()
    faction.add_status_item(FactionStatusItem.CURRENT_INITIATIVE)
    faction.save()


def _create_war(
    game: Game,
    name: str,
    fleet_support: int,
    naval_strength: int = 0,
) -> War:
    return War.objects.create(
        game=game,
        name=name,
        index=1,
        land_strength=5,
        fleet_support=fleet_support,
        naval_strength=naval_strength,
        spoils=10,
        location="Italy",
        status=War.Status.ACTIVE,
    )


@pytest.mark.django_db
def test_rolling_7_on_initiative_triggers_allied_enthusiasm(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 13]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.has_effect(GameEffect.ALLIED_ENTHUSIASM)
    assert game.count_effect(GameEffect.ALLIED_ENTHUSIASM) == 1


@pytest.mark.django_db
def test_rolling_7_does_not_draw_a_card(basic_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 13]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert len(game.deck) == 1


@pytest.mark.django_db
def test_drawing_allied_enthusiasm_twice_escalates_to_extreme(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.add_effect(GameEffect.ALLIED_ENTHUSIASM)
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 13]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.ALLIED_ENTHUSIASM) == 2


@pytest.mark.django_db
def test_rolling_unimplemented_event_draws_a_card_instead(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [
        7,
        18,
    ]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert len(game.deck) == 0


@pytest.mark.django_db
def test_storm_at_sea_pauses_for_the_hrao_and_preserves_the_initiative(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    current_faction: Faction = game.factions.get(position=3)
    _setup_initiative_roll(game, current_faction)
    set_hrao(game.id)
    hrao = game.senators.get(titles__contains=[Senator.Title.HRAO.value])
    hrao_faction = hrao.faction
    assert hrao_faction is not None

    war = _create_war(game, "1st Punic War", fleet_support=2)
    commander = game.senators.exclude(faction=hrao_faction).first()
    assert commander is not None
    campaign = Campaign.objects.create(game=game, war=war, commander=commander)
    uncommanded_war = _create_war(game, "1st Macedonian War", fleet_support=0)
    uncommanded_campaign = Campaign.objects.create(
        game=game, war=uncommanded_war, commander=None
    )
    uncommanded_war.status = War.Status.DEFEATED
    uncommanded_war.save()
    Fleet.objects.create(game=game, number=4, campaign=campaign)
    Fleet.objects.create(game=game, number=2)
    Fleet.objects.create(game=game, number=1)
    Fleet.objects.create(game=game, number=3, campaign=campaign)
    Fleet.objects.create(game=game, number=5)
    Fleet.objects.create(game=game, number=6, campaign=uncommanded_campaign)
    resolver.dice_rolls = [7, 11, 3]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    current_faction.refresh_from_db()
    hrao_faction.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.STORM_AT_SEA
    assert game.storm_at_sea_fleet_losses == 3
    assert current_faction.has_status_item(FactionStatusItem.CURRENT_INITIATIVE)
    assert hrao_faction.has_status_item(FactionStatusItem.AWAITING_DECISION)
    assert not game.factions.exclude(id=hrao_faction.id).filter(
        status_items__contains=[FactionStatusItem.AWAITING_DECISION.value]
    ).exists()

    actions = AvailableAction.objects.filter(
        game=game, base_name=ResolveStormAtSeaAction.NAME
    )
    assert actions.count() == 1
    action = actions.get(faction=hrao_faction)
    field = action.field_descriptors[0]
    assert field["required_count"] == 3
    fleet_numbers = dict(
        Fleet.objects.filter(game=game, destroyed=False).values_list("id", "number")
    )
    assert [fleet_numbers[option["id"]] for option in field["options"]] == [
        1,
        2,
        5,
        3,
        4,
        6,
    ]
    assert all(
        option["object_class"] == "fleet" and option["value"] == option["id"]
        for option in field["options"]
    )
    assert [option["group"] for option in field["options"][:3]] == [
        "Reserve",
        "Reserve",
        "Reserve",
    ]
    assert field["options"][-1]["group"] == (
        "Uncommanded campaign — 1st Macedonian War"
    )


@pytest.mark.django_db
def test_storm_at_sea_applies_evil_omens_to_its_fleet_loss_roll(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction = game.factions.get(position=1)
    game.add_effect(GameEffect.EVIL_OMENS)
    game.add_effect(GameEffect.EVIL_OMENS)
    game.save()
    set_hrao(game.id)
    for number in range(1, 7):
        Fleet.objects.create(game=game, number=number)
    resolver.dice_rolls = [5]

    # Act
    advances = handle_storm_at_sea(game, faction, resolver)

    # Assert
    game.refresh_from_db()
    assert not advances
    assert game.storm_at_sea_fleet_losses == 3
    assert game.logs.filter(
        text=(
            f"{faction.display_name} drew storm at sea. "
            "The HRAO must choose 3 Roman fleets to eliminate."
        )
    ).exists()


@pytest.mark.django_db
def test_storm_at_sea_automatically_destroys_all_existing_fleets(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction = game.factions.get(position=1)
    Fleet.objects.create(game=game, number=1)
    resolver.dice_rolls = [8]

    # Act
    advances = handle_storm_at_sea(game, faction, resolver)

    # Assert
    assert advances
    game.refresh_from_db()
    assert game.storm_at_sea_fleet_losses == 0
    assert not Fleet.objects.filter(game=game, destroyed=False).exists()
    assert game.logs.filter(
        text=f"{faction.display_name} drew storm at sea."
    ).exists()
    assert game.logs.filter(text="Storm at sea destroyed 1 fleet (I).").exists()
    assert not AvailableAction.objects.filter(
        game=game, base_name=ResolveStormAtSeaAction.NAME
    ).exists()


@pytest.mark.django_db
def test_storm_at_sea_has_no_effect_when_rome_has_no_fleets(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction = game.factions.get(position=1)
    resolver.dice_rolls = [7]

    # Act
    advances = handle_storm_at_sea(game, faction, resolver)

    # Assert
    assert advances
    game.refresh_from_db()
    assert game.storm_at_sea_fleet_losses == 0
    assert game.logs.filter(
        text=f"{faction.display_name} drew storm at sea. No fleets were lost."
    ).exists()


@pytest.mark.django_db
def test_storm_at_sea_has_no_effect_when_no_fleets_are_lost(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction = game.factions.get(position=1)
    game.add_effect(GameEffect.EVIL_OMENS)
    game.add_effect(GameEffect.EVIL_OMENS)
    game.save()
    Fleet.objects.create(game=game, number=1)
    resolver.dice_rolls = [2]

    # Act
    advances = handle_storm_at_sea(game, faction, resolver)

    # Assert
    assert advances
    game.refresh_from_db()
    assert game.storm_at_sea_fleet_losses == 0
    assert Fleet.objects.filter(game=game, number=1, destroyed=False).exists()
    assert game.logs.filter(
        text=f"{faction.display_name} drew storm at sea. No fleets were lost."
    ).exists()


@pytest.mark.django_db
def test_hrao_selects_exact_fleets_and_new_support_failures_are_logged(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    current_faction = game.factions.get(position=3)
    _setup_initiative_roll(game, current_faction)
    set_hrao(game.id)
    hrao = game.senators.get(titles__contains=[Senator.Title.HRAO.value])
    hrao_faction = hrao.faction
    assert hrao_faction is not None

    commanders = list(game.senators.exclude(faction=hrao_faction)[:2])
    assert len(commanders) == 2
    land_war = _create_war(game, "1st Punic War", fleet_support=1)
    naval_war = _create_war(game, "1st Illyrian War", fleet_support=0, naval_strength=4)
    land_campaign = Campaign.objects.create(
        game=game, war=land_war, commander=commanders[0]
    )
    naval_campaign = Campaign.objects.create(
        game=game, war=naval_war, commander=commanders[1]
    )
    land_fleet = Fleet.objects.create(game=game, number=1, campaign=land_campaign)
    naval_fleet = Fleet.objects.create(game=game, number=2, campaign=naval_campaign)
    Legion.objects.create(game=game, number=1, campaign=land_campaign)
    Fleet.objects.create(game=game, number=3)
    resolver.dice_rolls = [7, 11, 2]
    tick(game.id, resolver)

    # Act
    result = submit_action(
        game.id,
        hrao_faction.id,
        "Resolve storm at sea",
        {ResolveStormAtSeaAction.FLEETS_FIELD: [land_fleet.id, naval_fleet.id]},
        resolver,
    )

    # Assert
    assert result.success
    game.refresh_from_db()
    hrao_faction.refresh_from_db()
    assert game.sub_phase in (
        Game.SubPhase.PERSUASION_ATTEMPT,
        Game.SubPhase.ATTRACT_KNIGHT,
    )
    assert game.storm_at_sea_fleet_losses == 0
    assert not hrao_faction.has_status_item(FactionStatusItem.AWAITING_DECISION)
    assert not Fleet.objects.filter(id__in=[land_fleet.id, naval_fleet.id], destroyed=False).exists()
    assert Fleet.objects.filter(game=game, number=3, campaign__isnull=True, destroyed=False).exists()
    assert game.logs.filter(
        text__contains="no longer has sufficient fleet support for its land battle"
    ).exists()
    assert game.logs.filter(
        text__contains="no longer has any fleets for its naval battle"
    ).exists()


@pytest.mark.django_db
def test_storm_at_sea_rejects_an_invalid_or_stale_fleet_selection(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction = game.factions.get(position=1)
    game.phase = Game.Phase.FORUM
    game.save()
    set_hrao(game.id)
    hrao = game.senators.get(titles__contains=[Senator.Title.HRAO.value])
    hrao_faction = hrao.faction
    assert hrao_faction is not None
    for number in range(1, 4):
        Fleet.objects.create(game=game, number=number)
    resolver.dice_rolls = [2]
    advances = handle_storm_at_sea(game, faction, resolver)
    assert not advances
    fleets = list(Fleet.objects.filter(game=game, destroyed=False).order_by("number"))

    # Act and assert
    action = ResolveStormAtSeaAction
    too_few_result = execute_action(
        game.id,
        hrao_faction.id,
        action.NAME,
        {ResolveStormAtSeaAction.FLEETS_FIELD: [fleets[0].id]},
        resolver,
    )
    assert not too_few_result.success
    assert too_few_result.message == "Select exactly 2 Roman fleets."

    too_many_result = execute_action(
        game.id,
        hrao_faction.id,
        action.NAME,
        {
            ResolveStormAtSeaAction.FLEETS_FIELD: [
                fleets[0].id,
                fleets[1].id,
                fleets[2].id,
            ]
        },
        resolver,
    )
    assert not too_many_result.success
    assert too_many_result.message == "Select exactly 2 Roman fleets."

    other_faction = game.factions.exclude(id=hrao_faction.id).first()
    assert other_faction is not None
    assert action.is_allowed(GameStateSnapshot(game.id), other_faction.id) is None

    other_game = Game.objects.create(name="Other game", host=game.host)
    other_game_fleet = Fleet.objects.create(game=other_game, number=1)
    wrong_game_result = execute_action(
        game.id,
        hrao_faction.id,
        action.NAME,
        {
            ResolveStormAtSeaAction.FLEETS_FIELD: [
                fleets[0].id,
                other_game_fleet.id,
            ]
        },
        resolver,
    )
    assert not wrong_game_result.success
    assert wrong_game_result.message == (
        "One or more selected fleets no longer exist."
    )

    duplicate_result = execute_action(
        game.id,
        hrao_faction.id,
        action.NAME,
        {ResolveStormAtSeaAction.FLEETS_FIELD: [fleets[0].id, fleets[0].id]},
        resolver,
    )
    assert not duplicate_result.success
    assert duplicate_result.message == "Select exactly 2 Roman fleets."

    hrao.location = "Sicilia"
    hrao.save()
    assert action.is_allowed(GameStateSnapshot(game.id), hrao_faction.id) is None
    hrao.location = "Rome"
    hrao.save()

    stale_fleet_id = fleets[1].id
    fleets[1].delete()
    stale_result = execute_action(
        game.id,
        hrao_faction.id,
        action.NAME,
        {ResolveStormAtSeaAction.FLEETS_FIELD: [fleets[0].id, stale_fleet_id]},
        resolver,
    )
    assert not stale_result.success
    assert stale_result.message == "One or more selected fleets no longer exist."

    invalid_type_result = execute_action(
        game.id,
        hrao_faction.id,
        action.NAME,
        {ResolveStormAtSeaAction.FLEETS_FIELD: [fleets[0].id, 2.5]},
        resolver,
    )
    assert not invalid_type_result.success
    assert invalid_type_result.message == "Invalid Roman fleet selection."

    success_result = execute_action(
        game.id,
        hrao_faction.id,
        action.NAME,
        {ResolveStormAtSeaAction.FLEETS_FIELD: [fleets[0].id, fleets[2].id]},
        resolver,
    )
    assert success_result.success

    assert action.is_allowed(GameStateSnapshot(game.id), hrao_faction.id) is None


@pytest.mark.django_db
def test_additional_storms_at_sea_are_resolved_normally(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction = game.factions.get(position=1)
    game.phase = Game.Phase.FORUM
    game.save()
    set_hrao(game.id)
    hrao = game.senators.get(titles__contains=[Senator.Title.HRAO.value])
    hrao_faction = hrao.faction
    assert hrao_faction is not None
    fleets = [
        Fleet.objects.create(game=game, number=number) for number in range(1, 6)
    ]

    # Act
    resolver.dice_rolls = [2]
    assert not handle_storm_at_sea(game, faction, resolver)
    first_result = execute_action(
        game.id,
        hrao_faction.id,
        "Resolve storm at sea",
        {ResolveStormAtSeaAction.FLEETS_FIELD: [fleets[0].id, fleets[1].id]},
        resolver,
    )

    resolver.dice_rolls = [2]
    assert not handle_storm_at_sea(game, faction, resolver)
    second_result = execute_action(
        game.id,
        hrao_faction.id,
        "Resolve storm at sea",
        {ResolveStormAtSeaAction.FLEETS_FIELD: [fleets[2].id, fleets[3].id]},
        resolver,
    )

    # Assert
    assert first_result.success
    assert second_result.success
    assert list(Fleet.objects.filter(game=game, destroyed=False).values_list("number", flat=True)) == [
        5
    ]
    assert game.logs.filter(text__startswith="Storm at sea destroyed").count() == 2


@pytest.mark.django_db
def test_campaign_without_restored_fleet_support_is_recalled_at_senate_end(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction = game.factions.get(position=1)
    game.phase = Game.Phase.FORUM
    game.add_effect(GameEffect.EVIL_OMENS)
    game.save()
    set_hrao(game.id)
    hrao = game.senators.get(titles__contains=[Senator.Title.HRAO.value])
    hrao_faction = hrao.faction
    assert hrao_faction is not None

    commander = game.senators.exclude(faction=hrao_faction).first()
    assert commander is not None
    commander.location = "Sicilia"
    commander.save()
    war = _create_war(game, "1st Punic War", fleet_support=1)
    campaign = Campaign.objects.create(game=game, war=war, commander=commander)
    legion = Legion.objects.create(game=game, number=1, campaign=campaign)
    deployed_fleet = Fleet.objects.create(game=game, number=1, campaign=campaign)
    Fleet.objects.create(game=game, number=2)

    resolver.dice_rolls = [2]
    assert not handle_storm_at_sea(game, faction, resolver)
    storm_result = execute_action(
        game.id,
        hrao_faction.id,
        "Resolve storm at sea",
        {ResolveStormAtSeaAction.FLEETS_FIELD: [deployed_fleet.id]},
        resolver,
    )
    assert storm_result.success

    # Act
    game.refresh_from_db()
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.END
    game.save()
    tick(game.id, resolver)

    # Assert
    commander.refresh_from_db()
    legion.refresh_from_db()
    assert not Campaign.objects.filter(id=campaign.id, dissolved=False).exists()
    assert commander.location == "Rome"
    assert legion.campaign_id is None
    assert Fleet.objects.filter(game=game, number=2, campaign__isnull=True, destroyed=False).exists()


@pytest.mark.django_db
def test_campaign_with_restored_fleet_support_is_not_recalled_at_senate_end(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction = game.factions.get(position=1)
    game.phase = Game.Phase.FORUM
    game.add_effect(GameEffect.EVIL_OMENS)
    game.save()
    set_hrao(game.id)
    hrao = game.senators.get(titles__contains=[Senator.Title.HRAO.value])
    hrao_faction = hrao.faction
    assert hrao_faction is not None
    hrao.add_title(Senator.Title.PRESIDING_MAGISTRATE)
    hrao.save()

    commander = game.senators.exclude(faction=hrao_faction).first()
    assert commander is not None
    commander.location = "Sicilia"
    commander.save()
    war = _create_war(game, "1st Punic War", fleet_support=1)
    campaign = Campaign.objects.create(
        game=game,
        war=war,
        commander=commander,
        recently_deployed=False,
    )
    Legion.objects.create(game=game, number=1, campaign=campaign)
    deployed_fleet = Fleet.objects.create(game=game, number=1, campaign=campaign)
    reserve_fleet = Fleet.objects.create(
        game=game,
        number=2,
        recently_raised=False,
    )

    resolver.dice_rolls = [2]
    assert not handle_storm_at_sea(game, faction, resolver)
    storm_result = execute_action(
        game.id,
        hrao_faction.id,
        "Resolve storm at sea",
        {ResolveStormAtSeaAction.FLEETS_FIELD: [deployed_fleet.id]},
        resolver,
    )
    assert storm_result.success

    game.refresh_from_db()
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.OTHER_BUSINESS
    game.save()
    motion = create_test_motion(
        game,
        votes_yea=15,
        measure_type=Measure.Type.REINFORCE_PROCONSUL,
        parameters={
            "campaign": campaign.id,
            "fleet_ids": [reserve_fleet.id],
        },
    )
    factions = list(game.factions.all())
    for voting_faction in factions:
        motion.faction_abstain(voting_faction.id, [])
    motion.save(update_fields=["faction_voting_states"])
    tick(game.id, resolver)

    reserve_fleet.refresh_from_db()
    assert reserve_fleet.campaign_id == campaign.id

    # Act
    game.refresh_from_db()
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.END
    game.save()
    SenatePhaseEndEffect.execute(game.id, GameStateSnapshot(game.id), resolver)

    # Assert
    commander.refresh_from_db()
    reserve_fleet.refresh_from_db()
    assert Campaign.objects.filter(id=campaign.id, dissolved=False).exists()
    assert commander.location == "Sicilia"
    assert reserve_fleet.campaign_id == campaign.id
    assert not game.logs.filter(
        text__contains=(
            "automatically recalled from the 1st Punic War due to "
            "insufficient fleet support"
        )
    ).exists()


@pytest.mark.django_db
def test_rolling_7_with_evil_omens_event_roll_adds_effect(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 6]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.has_effect(GameEffect.EVIL_OMENS)
    assert game.count_effect(GameEffect.EVIL_OMENS) == 1


@pytest.mark.django_db
def test_evil_omens_costs_20T_on_first_draw(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.state_treasury = 100
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 6]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.state_treasury == 80


@pytest.mark.django_db
def test_evil_omens_second_draw_does_not_cost_additional_20T(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.state_treasury = 100
    game.add_effect(GameEffect.EVIL_OMENS)
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 6]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.state_treasury == 100


@pytest.mark.django_db
def test_evil_omens_does_not_affect_initiative_roll(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.add_effect(GameEffect.EVIL_OMENS)
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 13]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.has_effect(GameEffect.ALLIED_ENTHUSIASM)


@pytest.mark.django_db
def test_rolling_7_on_initiative_triggers_drought(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 9]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.DROUGHT) == 1


@pytest.mark.django_db
def test_drawing_drought_beyond_severe_still_increases_famine(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.add_effect(GameEffect.DROUGHT)
    game.add_effect(GameEffect.DROUGHT)
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 9]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.DROUGHT) == 3


@pytest.mark.django_db
def test_rolling_7_on_initiative_triggers_manpower_shortage(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 12]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.MANPOWER_SHORTAGE) == 1


@pytest.mark.django_db
def test_drawing_manpower_shortage_twice_stacks(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.add_effect(GameEffect.MANPOWER_SHORTAGE)
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 12]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.MANPOWER_SHORTAGE) == 2


@pytest.mark.django_db
def test_drawing_allied_enthusiasm_at_max_has_no_effect(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.add_effect(GameEffect.ALLIED_ENTHUSIASM)
    game.add_effect(GameEffect.ALLIED_ENTHUSIASM)
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 13]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.ALLIED_ENTHUSIASM) == 2


@pytest.mark.django_db
def test_rolling_7_on_initiative_triggers_epidemic(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 8]
    resolver.mortality_chits = [["1"]]
    victim = game.senators.get(code="1")

    # Act
    tick(game.id, resolver)

    # Assert
    victim.refresh_from_db()
    assert victim.alive == False


@pytest.mark.django_db
def test_epidemic_kills_every_senator_in_rome_that_is_drawn(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 8]
    resolver.mortality_chits = [["1", "5"]]

    # Act
    tick(game.id, resolver)

    # Assert
    assert game.senators.filter(code="1", alive=True).count() == 0
    assert game.senators.filter(code="5", alive=True).count() == 0


@pytest.mark.django_db
def test_epidemic_does_not_kill_senators_away_from_rome(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    commander = game.senators.get(code="1")
    commander.location = "Sicilia"
    commander.save()
    resolver.dice_rolls = [7, 8]
    resolver.mortality_chits = [["1"]]

    # Act
    tick(game.id, resolver)

    # Assert
    commander.refresh_from_db()
    assert commander.alive == True


@pytest.mark.django_db
def test_epidemic_without_matching_chits_kills_nobody(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 8]
    resolver.mortality_chits = [["21", "22", "23", "24", "25", "26"]]
    senator_count = game.senators.filter(alive=True).count()

    # Act
    tick(game.id, resolver)

    # Assert
    assert game.senators.filter(alive=True).count() == senator_count


@pytest.mark.django_db
def test_epidemic_killing_the_hrao_and_his_successor_leaves_a_new_hrao(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    set_hrao(game.id)
    resolver.dice_rolls = [7, 8]
    resolver.mortality_chits = [["1", "2"]]

    # Act
    tick(game.id, resolver)

    # Assert
    assert (
        game.senators.filter(
            alive=True, titles__contains=[Senator.Title.HRAO.value]
        ).count()
        == 1
    )


@pytest.mark.django_db
def test_epidemic_does_not_promote_a_senator_who_dies_in_it(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    set_hrao(game.id)
    resolver.dice_rolls = [7, 8]
    resolver.mortality_chits = [["1", "2"]]

    # Act
    tick(game.id, resolver)

    # Assert
    assert not game.logs.filter(text__startswith="Fabius").filter(
        text__endswith="became HRAO."
    ).exists()


@pytest.mark.django_db
def test_epidemic_stays_in_play_for_the_turn(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 8]
    resolver.mortality_chits = [["21"]]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.EPIDEMIC) == 1


def _make_proconsul(game: Game, senator: Senator) -> None:
    senator.add_title(Senator.Title.PROCONSUL)
    senator.location = "Italy"
    senator.save()


def _make_governor(game: Game, senator: Senator) -> None:
    province = Province.objects.create(
        game=game, name="Sicilia", developed=False, **province_static_fields("Sicilia")
    )
    assign_governor(province, senator)


def _make_captive(game: Game, senator: Senator) -> None:
    senator.captor = _create_war(game, "1st Punic War", fleet_support=0)
    senator.location = "Italy"
    senator.save()


def _make_rebel(game: Game, senator: Senator) -> None:
    senator.rebel = True
    senator.location = "Italia"
    senator.save()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "send_away", [_make_proconsul, _make_governor, _make_captive, _make_rebel]
)
def test_foreign_epidemic_kills_a_senator_away_from_rome(
    basic_game: Game,
    resolver: FakeRandomResolver,
    send_away: Callable[[Game, Senator], None],
):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    game.add_effect(GameEffect.EPIDEMIC)
    game.save()
    victim = game.senators.get(code="1")
    send_away(game, victim)
    resolver.dice_rolls = [7, 8]
    resolver.mortality_chits = [["1"]]

    # Act
    tick(game.id, resolver)

    # Assert
    victim.refresh_from_db()
    assert not victim.alive
    game.refresh_from_db()
    assert game.count_effect(GameEffect.EPIDEMIC) == 2
    assert game.logs.filter(
        text=f"{faction.display_name} drew epidemic. A foreign epidemic broke out."
    ).exists()


@pytest.mark.django_db
def test_foreign_epidemic_kills_only_the_first_senator_away_from_rome_that_is_drawn(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    game.add_effect(GameEffect.EPIDEMIC)
    game.save()
    in_rome = game.senators.get(code="2")
    first_away = game.senators.get(code="5")
    second_away = game.senators.get(code="1")
    _make_proconsul(game, first_away)
    _make_proconsul(game, second_away)
    resolver.dice_rolls = [7, 8]
    resolver.mortality_chits = [["2", "5", "1"]]

    # Act
    tick(game.id, resolver)

    # Assert
    for senator in [in_rome, first_away, second_away]:
        senator.refresh_from_db()
    assert in_rome.alive
    assert not first_away.alive
    assert second_away.alive


@pytest.mark.django_db
def test_further_epidemics_are_foreign_epidemics(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    game.add_effect(GameEffect.EPIDEMIC)
    game.add_effect(GameEffect.EPIDEMIC)
    game.save()
    in_rome = game.senators.get(code="1")
    resolver.dice_rolls = [7, 8]
    resolver.mortality_chits = [["1"]]

    # Act
    tick(game.id, resolver)

    # Assert
    in_rome.refresh_from_db()
    assert in_rome.alive
    game.refresh_from_db()
    assert game.count_effect(GameEffect.EPIDEMIC) == 2
    assert game.logs.filter(
        text=f"{faction.display_name} drew epidemic. "
        "A foreign epidemic broke out, but every senator survived."
    ).exists()


@pytest.mark.django_db
def test_rolling_7_on_initiative_triggers_natural_disaster(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 4, 1]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.NATURAL_DISASTER) == 1


@pytest.mark.django_db
def test_natural_disaster_costs_50T_on_first_draw(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.state_treasury = 100
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 4, 1]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.state_treasury == 50


@pytest.mark.django_db
def test_natural_disaster_second_draw_does_not_cost_additional_50T(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.state_treasury = 100
    game.add_effect(GameEffect.NATURAL_DISASTER)
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 4, 1]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.state_treasury == 100


@pytest.mark.django_db
def test_natural_disaster_second_draw_still_destroys_a_concession(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.add_effect(GameEffect.NATURAL_DISASTER)
    game.add_concession(Concession.MINING)
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 4, 1]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.NATURAL_DISASTER) == 2
    assert game.has_destroyed_concession(Concession.MINING)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "concession_roll, concession",
    [
        (1, Concession.MINING),
        (2, Concession.MINING),
        (3, Concession.HARBOR_FEES),
        (4, Concession.HARBOR_FEES),
        (5, Concession.ARMAMENTS),
        (6, Concession.SHIP_BUILDING),
    ],
)
def test_natural_disaster_destroys_the_rolled_concession(
    basic_game: Game,
    resolver: FakeRandomResolver,
    concession_roll: int,
    concession: Concession,
):
    # Arrange
    game = basic_game
    for value in Concession:
        game.add_concession(value)
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 4, concession_roll]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.destroyed_concessions == [concession.value]
    assert not game.has_concession(concession)


@pytest.mark.django_db
def test_natural_disaster_takes_the_concession_from_its_holder(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    holder = game.senators.get(code="1")
    holder.add_concession(Concession.MINING)
    holder.add_corrupt_concession(Concession.MINING)
    holder.save()
    resolver.dice_rolls = [7, 4, 1]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    holder.refresh_from_db()
    assert not holder.has_concession(Concession.MINING)
    assert not holder.has_corrupt_concession(Concession.MINING)
    assert game.has_destroyed_concession(Concession.MINING)
    assert not game.has_concession(Concession.MINING)


@pytest.mark.django_db
def test_natural_disaster_has_no_effect_on_a_concession_out_of_play(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    faction.add_card(f"concession:{Concession.MINING.value}")
    faction.save()
    resolver.dice_rolls = [7, 4, 1]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    faction.refresh_from_db()
    assert game.destroyed_concessions == []
    assert faction.has_card(f"concession:{Concession.MINING.value}")
    assert not Log.objects.filter(game=game, text__contains="mining").exists()


@pytest.mark.django_db
def test_natural_disaster_has_no_effect_on_an_already_destroyed_concession(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.add_destroyed_concession(Concession.MINING)
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 4, 1]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.destroyed_concessions == [Concession.MINING.value]
    assert not game.has_concession(Concession.MINING)


@pytest.mark.django_db
def test_evil_omens_do_not_modify_the_natural_disaster_roll(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.add_effect(GameEffect.EVIL_OMENS)
    game.add_concession(Concession.MINING)
    game.add_concession(Concession.HARBOR_FEES)
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 4, 3]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.has_destroyed_concession(Concession.HARBOR_FEES)
    assert not game.has_destroyed_concession(Concession.MINING)


@pytest.mark.django_db
def test_widespread_natural_disaster_destroys_more_without_further_payment(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.state_treasury = 100
    game.add_concession(Concession.MINING)
    game.add_concession(Concession.ARMAMENTS)
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 4, 1]

    # Act
    tick(game.id, resolver)
    game.refresh_from_db()
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 4, 5]
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.NATURAL_DISASTER) == 2
    assert game.state_treasury == 50
    assert game.has_destroyed_concession(Concession.MINING)
    assert game.has_destroyed_concession(Concession.ARMAMENTS)


@pytest.mark.django_db
def test_rolling_7_on_initiative_triggers_mob_violence(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.unrest = 4
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 3]
    resolver.mortality_chits = [["1"]]
    victim = game.senators.get(code="1")

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    victim.refresh_from_db()
    assert game.count_effect(GameEffect.MOB_VIOLENCE) == 1
    assert victim.alive == False


@pytest.mark.django_db
def test_mob_violence_spares_senators_as_popular_as_the_unrest_level(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.unrest = 3
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    survivor = game.senators.get(code="1")
    survivor.popularity = 3
    survivor.save()
    victim = game.senators.get(code="2")
    victim.popularity = 2
    victim.save()
    resolver.dice_rolls = [7, 3]
    resolver.mortality_chits = [["1", "2"]]

    # Act
    tick(game.id, resolver)

    # Assert
    survivor.refresh_from_db()
    victim.refresh_from_db()
    assert survivor.alive == True
    assert victim.alive == False
    assert survivor.faction is not None
    assert Log.objects.filter(
        game=game,
        text=f"{survivor.display_name} of {survivor.faction.display_name} was caught by the mob but quickly released thanks to his popularity.",
    ).exists()


@pytest.mark.django_db
def test_mob_violence_does_not_kill_senators_away_from_rome(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.unrest = 4
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    commander = game.senators.get(code="1")
    commander.location = "Sicilia"
    commander.save()
    resolver.dice_rolls = [7, 3]
    resolver.mortality_chits = [["1"]]

    # Act
    tick(game.id, resolver)

    # Assert
    commander.refresh_from_db()
    assert commander.alive == True


@pytest.mark.django_db
def test_mob_violence_without_unrest_draws_no_chits(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.unrest = 0
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    senator = game.senators.get(code="1")
    senator.popularity = -1
    senator.save()
    resolver.dice_rolls = [7, 3]
    resolver.mortality_chits = [["1"]]

    # Act
    tick(game.id, resolver)

    # Assert
    senator.refresh_from_db()
    assert senator.alive == True


@pytest.mark.django_db
def test_drawing_mob_violence_twice_escalates_to_more_mob_violence(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 3]

    # Act
    tick(game.id, resolver)
    game.refresh_from_db()
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 3, 2]
    resolver.mortality_chits = [[]]
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.MOB_VIOLENCE) == 2


@pytest.mark.django_db
def test_more_mob_violence_draws_chits_without_any_unrest(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.unrest = 0
    game.add_effect(GameEffect.MOB_VIOLENCE)
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    victim = game.senators.get(code="1")
    victim.popularity = -1
    victim.save()
    resolver.dice_rolls = [7, 3, 2]
    resolver.mortality_chits = [["1"]]

    # Act
    tick(game.id, resolver)

    # Assert
    victim.refresh_from_db()
    assert victim.alive == False


@pytest.mark.django_db
def test_more_mob_violence_kills_senators_as_popular_as_the_unrest_level(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.unrest = 3
    game.add_effect(GameEffect.MOB_VIOLENCE)
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    # More mob violence reaches one rank higher than mob violence does, so the
    # senator as popular as the unrest level is no longer safe
    victim = game.senators.get(code="1")
    victim.popularity = 3
    victim.save()
    survivor = game.senators.get(code="2")
    survivor.popularity = 4
    survivor.save()
    resolver.dice_rolls = [7, 3, 2]
    resolver.mortality_chits = [["1", "2"]]

    # Act
    tick(game.id, resolver)

    # Assert
    victim.refresh_from_db()
    survivor.refresh_from_db()
    assert victim.alive == False
    assert survivor.alive == True


@pytest.mark.django_db
def test_evil_omens_reduce_the_extra_chits_of_more_mob_violence(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.unrest = 0
    game.add_effect(GameEffect.MOB_VIOLENCE)
    for _ in range(3):
        game.add_effect(GameEffect.EVIL_OMENS)
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    senator = game.senators.get(code="1")
    senator.popularity = -1
    senator.save()
    resolver.dice_rolls = [7, 3, 3]
    resolver.mortality_chits = [["1"]]

    # Act
    tick(game.id, resolver)

    # Assert
    senator.refresh_from_db()
    assert senator.alive == True


@pytest.mark.django_db
def test_more_mob_violence_adds_the_roll_to_the_unrest_level(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.unrest = 2
    game.add_effect(GameEffect.MOB_VIOLENCE)
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    for senator in game.senators.all():
        senator.popularity = 1
        senator.save()
    resolver.dice_rolls = [7, 3, 3]

    # Five chits are drawn, for an unrest level of 2 plus a roll of 3, so the
    # sixth queued chit is left in the bag
    resolver.mortality_chits = [["1", "2", "3", "4", "5", "6"]]

    # Act
    tick(game.id, resolver)

    # Assert
    assert game.senators.filter(code="5", alive=True).count() == 0
    assert game.senators.filter(code="6", alive=True).count() == 1


@pytest.mark.django_db
def test_rolling_7_on_initiative_triggers_allied_desertion(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 5]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.ALLIED_DESERTION) == 1


@pytest.mark.django_db
def test_drawing_allied_desertion_twice_shakes_roman_troops(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.add_effect(GameEffect.ALLIED_DESERTION)
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 5]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.ALLIED_DESERTION) == 2


@pytest.mark.django_db
def test_drawing_allied_desertion_at_max_has_no_effect(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.add_effect(GameEffect.ALLIED_DESERTION)
    game.add_effect(GameEffect.ALLIED_DESERTION)
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 5]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.ALLIED_DESERTION) == 2


@pytest.mark.django_db
def test_allied_desertion_ends_before_the_next_forum_phase(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.FORUM
    game.sub_phase = Game.SubPhase.START
    game.add_effect(GameEffect.ALLIED_DESERTION)
    game.save()
    senator = Senator.objects.filter(game=game, alive=True).first()
    assert senator is not None
    senator.add_title(Senator.Title.HRAO)
    senator.save()
    resolver.dice_rolls = [6]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert not game.has_effect(GameEffect.ALLIED_DESERTION)


@pytest.mark.django_db
def test_allied_desertion_adds_the_black_die_to_war_strength_on_an_even_roll(
    land_campaign: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_campaign.game
    game.add_effect(GameEffect.ALLIED_DESERTION)
    game.save()
    for i in range(1, 11):
        Legion.objects.create(game=game, number=i, campaign=land_campaign)
    resolver.dice_rolls = [[4, 3, 3]]

    # Act
    tick(game.id, resolver)

    # Assert
    assert Log.objects.filter(
        game=game,
        text="Rome's wavering allies deserted, strengthening the 1st Gallic War by 4.",
    ).exists()
    assert War.objects.get(game=game).status == War.Status.ACTIVE


@pytest.mark.django_db
def test_allied_desertion_leaves_war_strength_alone_on_an_odd_roll(
    land_campaign: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_campaign.game
    game.add_effect(GameEffect.ALLIED_DESERTION)
    game.save()
    for i in range(1, 11):
        Legion.objects.create(game=game, number=i, campaign=land_campaign)
    resolver.dice_rolls = [[4, 3, 2]]

    # Act
    tick(game.id, resolver)

    # Assert
    assert not Log.objects.filter(game=game, text__contains="deserted").exists()
    assert Legion.objects.filter(game=game, destroyed=False).count() == 10


@pytest.mark.django_db
def test_shaken_roman_troops_add_the_white_dice_to_war_strength(
    land_campaign: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_campaign.game
    game.add_effect(GameEffect.ALLIED_DESERTION)
    game.add_effect(GameEffect.ALLIED_DESERTION)
    game.save()
    for i in range(1, 11):
        Legion.objects.create(game=game, number=i, campaign=land_campaign)
    resolver.dice_rolls = [[6, 2, 2]]

    # Act
    tick(game.id, resolver)

    # Assert
    assert Log.objects.filter(
        game=game,
        text="Rome's shaken troops deserted, strengthening the 1st Gallic War by 4.",
    ).exists()


@pytest.mark.django_db
def test_allied_desertion_strengthens_a_war_in_a_naval_battle(
    naval_campaign: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = naval_campaign.game
    game.add_effect(GameEffect.ALLIED_DESERTION)
    game.save()
    for i in range(1, 11):
        Fleet.objects.create(game=game, number=i, campaign=naval_campaign)
    resolver.dice_rolls = [[4, 3, 3]]

    # Act
    tick(game.id, resolver)

    # Assert
    assert Log.objects.filter(
        game=game,
        text="Rome's wavering allies deserted, strengthening the 1st Punic War by 4.",
    ).exists()
    war = War.objects.get(game=game)
    assert war.naval_strength == 10


@pytest.mark.django_db
def test_war_is_not_strengthened_without_allied_desertion(
    land_campaign: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_campaign.game
    for i in range(1, 11):
        Legion.objects.create(game=game, number=i, campaign=land_campaign)
    resolver.dice_rolls = [[4, 3, 3]]

    # Act
    tick(game.id, resolver)

    # Assert
    assert not Log.objects.filter(game=game, text__contains="deserted").exists()
    assert War.objects.get(game=game).status == War.Status.DEFEATED


@pytest.mark.django_db
def test_rolling_7_on_initiative_triggers_enemy_desertion(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 16]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.ENEMY_DESERTION) == 1


@pytest.mark.django_db
def test_drawing_enemy_desertion_twice_deserts_the_mercenaries(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.add_effect(GameEffect.ENEMY_DESERTION)
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 16]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.ENEMY_DESERTION) == 2


@pytest.mark.django_db
def test_drawing_enemy_desertion_at_max_has_no_effect(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.add_effect(GameEffect.ENEMY_DESERTION)
    game.add_effect(GameEffect.ENEMY_DESERTION)
    game.save()
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 16]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.ENEMY_DESERTION) == 2


@pytest.mark.django_db
def test_enemy_desertion_subtracts_the_black_die_from_war_strength_on_an_odd_roll(
    land_campaign: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_campaign.game
    game.add_effect(GameEffect.ENEMY_DESERTION)
    game.save()
    for i in range(1, 11):
        Legion.objects.create(game=game, number=i, campaign=land_campaign)
    resolver.dice_rolls = [[3, 3, 3]]

    # Act
    tick(game.id, resolver)

    # Assert
    assert Log.objects.filter(
        game=game,
        text="Enemy allies deserted, weakening the 1st Gallic War by 3.",
    ).exists()
    assert War.objects.get(game=game).status == War.Status.DEFEATED


@pytest.mark.django_db
def test_enemy_desertion_leaves_war_strength_alone_on_an_even_roll(
    land_campaign: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_campaign.game
    game.add_effect(GameEffect.ENEMY_DESERTION)
    game.save()
    for i in range(1, 11):
        Legion.objects.create(game=game, number=i, campaign=land_campaign)
    resolver.dice_rolls = [[2, 3, 3]]

    # Act
    tick(game.id, resolver)

    # Assert
    assert not Log.objects.filter(game=game, text__contains="deserted").exists()
    assert War.objects.get(game=game).status == War.Status.ACTIVE


@pytest.mark.django_db
def test_deserting_mercenaries_subtract_the_white_dice_from_war_strength(
    land_campaign: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_campaign.game
    game.add_effect(GameEffect.ENEMY_DESERTION)
    game.add_effect(GameEffect.ENEMY_DESERTION)
    game.save()
    for i in range(1, 11):
        Legion.objects.create(game=game, number=i, campaign=land_campaign)
    resolver.dice_rolls = [[1, 4, 4]]

    # Act
    tick(game.id, resolver)

    # Assert
    assert Log.objects.filter(
        game=game,
        text="Enemy mercenaries deserted, weakening the 1st Gallic War by 8.",
    ).exists()


@pytest.mark.django_db
def test_enemy_desertion_cannot_lower_war_strength_below_zero(
    land_campaign: Campaign, resolver: FakeRandomResolver
):
    # Arrange
    game = land_campaign.game
    game.add_effect(GameEffect.ENEMY_DESERTION)
    game.add_effect(GameEffect.ENEMY_DESERTION)
    game.save()
    war = land_campaign.war
    assert war is not None
    war.land_strength = 4
    war.save()
    EnemyLeader.objects.create(
        game=game,
        name="Vercingetorix",
        series_name="Gallic",
        strength=5,
        disaster_number=3,
        standoff_number=4,
        active=True,
    )
    for i in range(1, 3):
        Legion.objects.create(game=game, number=i, campaign=land_campaign)
    resolver.dice_rolls = [[1, 6, 4]]

    # Act
    tick(game.id, resolver)

    # Assert
    assert Log.objects.filter(
        game=game,
        text="Enemy mercenaries deserted, weakening the 1st Gallic War by 9.",
    ).exists()
    assert War.objects.get(game=game).status == War.Status.DEFEATED


def _create_leader(game: Game, name: str, active: bool = True) -> EnemyLeader:
    data = load_enemy_leaders()[name]
    return EnemyLeader.objects.create(game=game, name=name, active=active, **data)


def _create_punic_war(game: Game, name: str) -> War:
    war_data = {
        "1st Punic War": {"index": 0, "land_strength": 10, "naval_strength": 10, "spoils": 35},
        "2nd Punic War": {"index": 1, "land_strength": 15, "naval_strength": 0, "spoils": 25},
    }[name]
    return War.objects.create(
        game=game,
        name=name,
        series_name="Punic",
        fleet_support=5,
        location="Italia",
        status=War.Status.ACTIVE,
        **war_data,
    )


def _setup_enemy_leader_dies(game: Game, sub_phase: str, level: int) -> None:
    game.phase = Game.Phase.FORUM
    game.sub_phase = sub_phase
    for _ in range(level):
        game.add_effect(GameEffect.ENEMY_LEADER_DIES)
    game.save()
    set_hrao(game.id)


def _hrao_faction(game: Game) -> Faction:
    hrao = game.senators.get(titles__contains=[Senator.Title.HRAO.value])
    assert hrao.faction is not None
    return hrao.faction


@pytest.mark.django_db
@pytest.mark.parametrize("starting_level, expected_level", [(0, 1), (1, 2), (2, 2)])
def test_drawing_enemy_leader_dies_flips_to_enemy_sues_for_peace(
    basic_game: Game,
    resolver: FakeRandomResolver,
    starting_level: int,
    expected_level: int,
):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    for _ in range(starting_level):
        game.add_effect(GameEffect.ENEMY_LEADER_DIES)
    game.save()
    resolver.dice_rolls = [7, 17]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.ENEMY_LEADER_DIES) == expected_level


@pytest.mark.django_db
def test_enemy_leader_dies_waits_for_the_hrao_to_choose_between_leaders(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    _setup_enemy_leader_dies(game, Game.SubPhase.PUTTING_ROME_IN_ORDER, level=1)
    hamilcar = _create_leader(game, "Hamilcar")
    hannibal = _create_leader(game, "Hannibal")
    _create_punic_war(game, "1st Punic War")
    hrao_faction = _hrao_faction(game)

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.phase == Game.Phase.FORUM
    assert game.sub_phase == Game.SubPhase.ENEMY_LEADER_DIES
    actions = AvailableAction.objects.filter(
        game=game, base_name=SelectEnemyLeaderToDieAction.NAME
    )
    assert [a.faction_id for a in actions] == [hrao_faction.id]
    options = actions[0].field_descriptors[0]["options"]
    assert [o["value"] for o in options] == [hamilcar.id, hannibal.id]


@pytest.mark.django_db
def test_enemy_leader_dies_takes_the_only_leader_left_after_aging_rolls(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    _setup_enemy_leader_dies(game, Game.SubPhase.PUTTING_ROME_IN_ORDER, level=1)
    _create_leader(game, "Antiochus III", active=False)
    _create_leader(game, "Philip V", active=False)
    resolver.dice_rolls = [6, 1]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.phase == Game.Phase.POPULATION
    assert not game.has_effect(GameEffect.ENEMY_LEADER_DIES)
    assert not EnemyLeader.objects.filter(game=game, dead=False).exists()
    assert game.logs.filter(text="Enemy leader Philip V died.").exists()


@pytest.mark.django_db
def test_enemy_leader_dies_has_no_effect_without_a_leader(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    _setup_enemy_leader_dies(game, Game.SubPhase.PUTTING_ROME_IN_ORDER, level=1)

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.phase == Game.Phase.POPULATION
    assert not game.has_effect(GameEffect.ENEMY_LEADER_DIES)


@pytest.mark.django_db
def test_hrao_selecting_an_enemy_leader_discards_him(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    _setup_enemy_leader_dies(game, Game.SubPhase.ENEMY_LEADER_DIES, level=1)
    hamilcar = _create_leader(game, "Hamilcar")
    hannibal = _create_leader(game, "Hannibal")
    war = _create_punic_war(game, "1st Punic War")
    hrao_faction = _hrao_faction(game)

    # Act
    result = submit_action(
        game.id,
        hrao_faction.id,
        "Select enemy leader to die",
        {SelectEnemyLeaderToDieAction.LEADER_FIELD: str(hannibal.id)},
        resolver,
    )

    # Assert
    assert result.success
    game.refresh_from_db()
    hamilcar.refresh_from_db()
    assert game.phase == Game.Phase.POPULATION
    assert not game.has_effect(GameEffect.ENEMY_LEADER_DIES)
    assert not EnemyLeader.objects.filter(id=hannibal.id, dead=False).exists()
    assert hamilcar.active
    assert War.objects.filter(id=war.id).exists()


@pytest.mark.django_db
def test_hrao_must_select_an_enemy_leader_in_play(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    _setup_enemy_leader_dies(game, Game.SubPhase.ENEMY_LEADER_DIES, level=1)
    _create_leader(game, "Hannibal")
    hrao_faction = _hrao_faction(game)

    # Act
    result = execute_action(
        game.id,
        hrao_faction.id,
        "Select enemy leader to die",
        {SelectEnemyLeaderToDieAction.LEADER_FIELD: "Hannibal"},
        resolver,
    )

    # Assert
    assert not result.success
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.ENEMY_LEADER_DIES


@pytest.mark.django_db
def test_enemy_sues_for_peace_in_its_largest_matching_war(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    _setup_enemy_leader_dies(game, Game.SubPhase.ENEMY_LEADER_DIES, level=2)
    game.state_treasury = 100
    game.deck = [f"senator:{n}" for n in range(1, 9)]
    game.save()
    hamilcar = _create_leader(game, "Hamilcar")
    hannibal = _create_leader(game, "Hannibal")
    first_war = _create_punic_war(game, "1st Punic War")
    second_war = _create_punic_war(game, "2nd Punic War")
    hrao_faction = _hrao_faction(game)
    commander = game.senators.exclude(faction=hrao_faction).first()
    assert commander is not None
    commander.location = "Italia"
    commander.add_title(Senator.Title.PROCONSUL)
    commander.save()
    campaign = Campaign.objects.create(game=game, war=first_war, commander=commander)
    legion = Legion.objects.create(game=game, number=1, campaign=campaign)

    # Act
    result = submit_action(
        game.id,
        hrao_faction.id,
        "Select enemy leader to die",
        {SelectEnemyLeaderToDieAction.LEADER_FIELD: hannibal.id},
        resolver,
    )

    # Assert
    assert result.success
    game.refresh_from_db()
    commander.refresh_from_db()
    legion.refresh_from_db()
    hamilcar.refresh_from_db()
    assert game.state_treasury == 117
    assert "war:1st Punic War" in game.deck[:7]
    assert game.deck[7:] == ["senator:7", "senator:8"]
    assert War.objects.get(id=first_war.id).status == War.Status.DEFEATED
    assert War.objects.filter(id=second_war.id).exists()
    assert commander.location == "Rome"
    assert not commander.has_title(Senator.Title.PROCONSUL)
    assert legion.campaign is None
    assert hamilcar.active


@pytest.mark.django_db
def test_enemy_sues_for_peace_in_the_2nd_punic_war_once_the_1st_has_lost_its_fleet(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    _setup_enemy_leader_dies(game, Game.SubPhase.ENEMY_LEADER_DIES, level=2)
    _create_leader(game, "Hamilcar")
    hannibal = _create_leader(game, "Hannibal")
    first_war = _create_punic_war(game, "1st Punic War")
    first_war.naval_strength = 0
    first_war.save()
    second_war = _create_punic_war(game, "2nd Punic War")
    hrao_faction = _hrao_faction(game)

    # Act
    submit_action(
        game.id,
        hrao_faction.id,
        "Select enemy leader to die",
        {SelectEnemyLeaderToDieAction.LEADER_FIELD: hannibal.id},
        resolver,
    )

    # Assert
    assert War.objects.filter(id=first_war.id).exists()
    assert War.objects.get(id=second_war.id).status == War.Status.DEFEATED


@pytest.mark.django_db
def test_leaders_withdraw_when_peace_ends_their_last_active_war(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    _setup_enemy_leader_dies(game, Game.SubPhase.ENEMY_LEADER_DIES, level=2)
    hamilcar = _create_leader(game, "Hamilcar")
    hannibal = _create_leader(game, "Hannibal")
    _create_punic_war(game, "2nd Punic War")
    hrao_faction = _hrao_faction(game)

    # Act
    submit_action(
        game.id,
        hrao_faction.id,
        "Select enemy leader to die",
        {SelectEnemyLeaderToDieAction.LEADER_FIELD: hannibal.id},
        resolver,
    )

    # Assert
    hamilcar.refresh_from_db()
    assert not hamilcar.active
    assert game.logs.filter(text="Hamilcar withdrew following the peace.").exists()


@pytest.mark.django_db
def test_captives_of_a_war_that_sues_for_peace_are_killed(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    _setup_enemy_leader_dies(game, Game.SubPhase.ENEMY_LEADER_DIES, level=2)
    hannibal = _create_leader(game, "Hannibal")
    war = _create_punic_war(game, "1st Punic War")
    hrao_faction = _hrao_faction(game)
    captive = (
        game.senators.filter(faction__isnull=False)
        .exclude(faction=hrao_faction)
        .first()
    )
    assert captive is not None
    captive.captor = war
    captive.location = war.location
    captive.save()
    captive_name = get_display_name_with_faction(captive)

    # Act
    submit_action(
        game.id,
        hrao_faction.id,
        "Select enemy leader to die",
        {SelectEnemyLeaderToDieAction.LEADER_FIELD: hannibal.id},
        resolver,
    )

    # Assert
    captive.refresh_from_db()
    assert captive.alive == False
    assert game.logs.filter(
        text=f"{captive_name} was killed in captivity."
    ).exists()


def _setup_senate_end_with_new_alliance(game: Game, level: int = 1) -> None:
    for _ in range(level):
        game.add_effect(GameEffect.NEW_ALLIANCE)
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.END
    game.save()
    set_hrao(game.id)


@pytest.mark.django_db
def test_rolling_7_on_initiative_triggers_new_alliance(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    faction: Faction = game.factions.get(position=1)
    _setup_initiative_roll(game, faction)
    resolver.dice_rolls = [7, 14]

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.NEW_ALLIANCE) == 1


@pytest.mark.django_db
def test_new_alliance_collects_half_the_spoils_and_shuffles_the_war_into_the_deck(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.state_treasury = 100
    game.deck = [f"senator:{code}" for code in range(1, 9)]
    _setup_senate_end_with_new_alliance(game)
    war = _create_war(game, "1st Punic War", fleet_support=0)
    war.spoils = 35
    war.save()

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert War.objects.get(id=war.id).status == War.Status.DEFEATED
    assert game.state_treasury == 117
    assert "war:1st Punic War" in game.deck[:7]
    assert len(game.deck) == 9
    assert not game.has_effect(GameEffect.NEW_ALLIANCE)


@pytest.mark.django_db
def test_new_alliance_waits_for_the_hrao_to_choose_between_wars(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    _setup_senate_end_with_new_alliance(game)
    _create_war(game, "1st Punic War", fleet_support=0)
    _create_war(game, "1st Illyrian War", fleet_support=0)
    hrao = game.senators.get(titles__contains=[Senator.Title.HRAO.value])
    hrao_faction = hrao.faction
    assert hrao_faction is not None

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    hrao_faction.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.NEW_ALLIANCE
    assert hrao_faction.has_status_item(FactionStatusItem.AWAITING_DECISION)
    assert AvailableAction.objects.filter(
        game=game, faction=hrao_faction, base_name=ResolveNewAllianceAction.NAME
    ).exists()


@pytest.mark.django_db
def test_assassination_is_unavailable_while_the_hrao_chooses_a_war_for_new_alliance(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    _setup_senate_end_with_new_alliance(game)
    _create_war(game, "1st Punic War", fleet_support=0)
    _create_war(game, "1st Illyrian War", fleet_support=0)

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.NEW_ALLIANCE
    assert not AvailableAction.objects.filter(
        game=game, base_name=AttemptAssassinationAction.NAME
    ).exists()


@pytest.mark.django_db
def test_hrao_choice_of_war_returns_its_forces_and_withdraws_its_leader(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    _setup_senate_end_with_new_alliance(game)
    hrao = game.senators.get(titles__contains=[Senator.Title.HRAO.value])
    hrao_faction = hrao.faction
    assert hrao_faction is not None
    commander = game.senators.exclude(id=hrao.id).first()
    assert commander is not None
    commander.location = "Sicilia"
    commander.add_title(Senator.Title.PROCONSUL)
    commander.save()
    punic_war = _create_war(game, "1st Punic War", fleet_support=0)
    punic_war.series_name = "Punic"
    punic_war.save()
    _create_war(game, "1st Illyrian War", fleet_support=0)
    campaign = Campaign.objects.create(game=game, war=punic_war, commander=commander)
    legion = Legion.objects.create(game=game, number=1, campaign=campaign)
    hannibal = EnemyLeader.objects.create(
        game=game,
        name="Hannibal",
        series_name="Punic",
        strength=7,
        disaster_number=16,
        standoff_number=4,
        active=True,
    )
    tick(game.id, resolver)

    # Act
    result = submit_action(
        game.id,
        hrao_faction.id,
        "Resolve new alliance",
        {ResolveNewAllianceAction.WAR_FIELD: punic_war.id},
        resolver,
    )

    # Assert
    assert result.success
    game.refresh_from_db()
    commander.refresh_from_db()
    legion.refresh_from_db()
    hannibal.refresh_from_db()
    hrao_faction.refresh_from_db()
    assert game.phase != Game.Phase.SENATE
    assert commander.location == "Rome"
    assert not commander.has_title(Senator.Title.PROCONSUL)
    assert legion.campaign_id is None
    assert not hannibal.active
    assert not hrao_faction.has_status_item(FactionStatusItem.AWAITING_DECISION)


@pytest.mark.django_db
def test_another_new_alliance_collects_all_the_spoils_and_creates_provinces(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.state_treasury = 100
    game.deck = ["senator:18"]
    _setup_senate_end_with_new_alliance(game, level=2)
    war = _create_war(game, "1st Punic War", fleet_support=0)

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    war.refresh_from_db()
    assert war.status == War.Status.DEFEATED
    assert game.state_treasury == 110
    assert game.deck == ["senator:18"]
    assert Province.objects.filter(game=game).exists()


@pytest.mark.django_db
def test_new_alliance_without_a_war_has_no_effect(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    _setup_senate_end_with_new_alliance(game)

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.phase != Game.Phase.SENATE
    assert not game.has_effect(GameEffect.NEW_ALLIANCE)


@pytest.mark.django_db
def test_new_alliance_ignores_a_war_without_a_card(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    _setup_senate_end_with_new_alliance(game)
    punic_war = _create_war(game, "1st Punic War", fleet_support=0)
    civil_war = _create_war(game, "Civil War", fleet_support=0)

    # Act
    tick(game.id, resolver)

    # Assert
    civil_war.refresh_from_db()
    assert War.objects.get(id=punic_war.id).status == War.Status.DEFEATED
    assert civil_war.status == War.Status.ACTIVE


@pytest.mark.django_db
@pytest.mark.parametrize("level", [1, 2])
def test_new_alliance_kills_the_captives_of_the_war_it_ends(
    basic_game: Game, resolver: FakeRandomResolver, level: int
):
    # Arrange
    game = basic_game
    game.deck = ["senator:18"]
    _setup_senate_end_with_new_alliance(game, level=level)
    war = _create_war(game, "1st Punic War", fleet_support=0)
    hrao = game.senators.get(titles__contains=[Senator.Title.HRAO.value])
    captive = game.senators.filter(faction__isnull=False).exclude(id=hrao.id).first()
    assert captive is not None
    captive.captor = war
    captive.location = war.location
    captive.save()
    captive_name = get_display_name_with_faction(captive)

    # Act
    tick(game.id, resolver)

    # Assert
    captive.refresh_from_db()
    assert captive.alive == False
    assert game.logs.filter(
        text=f"{captive_name} was killed in captivity."
    ).exists()
