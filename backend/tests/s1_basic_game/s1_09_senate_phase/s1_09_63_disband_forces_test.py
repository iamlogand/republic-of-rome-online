from typing import Any, Dict, List
import pytest
from rorapp.actions.propose_disbanding_forces import ProposeDisbandingForcesAction
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import GameEngine
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import get_current_description, get_disbanded_numbers, has_defeated_measure, get_defeated_measures
from rorapp.models import Campaign, Faction, Fleet, Game, Legion, Measure, Senator
from tests.helpers import create_test_motion


def _pass_motion(
    game: Game,
    resolver: FakeRandomResolver,
    measure_type: str,
    parameters: Dict[str, Any],
    yea: int = 15,
    nay: int = 0,
):
    game.refresh_from_db()
    create_test_motion(
        game,
        votes_yea=yea,
        votes_nay=nay,
        measure_type=measure_type,
        parameters=parameters,
    )
    for faction in game.factions.all():
        faction.add_status_item(FactionStatusItem.DONE)
        faction.save()
    GameEngine.tick(game.id, resolver)


def _create_reserve_legions(game: Game, numbers: List[int]) -> List[Legion]:
    return [
        Legion.objects.create(game=game, number=n, recently_raised=False)
        for n in numbers
    ]


def _presiding_magistrate_faction(game: Game) -> Faction:
    senator = next(
        s
        for s in Senator.objects.filter(game=game)
        if s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
    )
    assert senator.faction is not None
    return senator.faction


@pytest.mark.django_db
def test_legions_and_fleets_are_removed_when_proposal_passes(senate_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = senate_game
    _create_reserve_legions(game, [1, 2, 3])
    Fleet.objects.create(game=game, number=1, recently_raised=False)

    fleet = Fleet.objects.get(game=game)
    legion_ids = list(Legion.objects.filter(game=game, number__in=[1, 2]).values_list("id", flat=True))

    # Act
    _pass_motion(game, resolver, Measure.Type.DISBAND_FORCES, {
        "legion_ids": legion_ids,
        "fleet_ids": [fleet.id],
    })

    # Assert
    assert list(Legion.objects.filter(game=game, destroyed=False).values_list("number", flat=True)) == [3]
    assert Fleet.objects.filter(game=game, destroyed=False).count() == 0


@pytest.mark.django_db
def test_forces_survive_when_proposal_is_defeated(senate_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = senate_game
    _create_reserve_legions(game, [1, 2])

    legions = list(Legion.objects.filter(game=game).order_by("number"))
    legion_ids = [l.id for l in legions]

    # Act
    _pass_motion(game, resolver, Measure.Type.DISBAND_FORCES, {
        "legion_ids": legion_ids,
        "fleet_ids": [],
    }, yea=0, nay=15)

    # Assert
    game.refresh_from_db()
    assert Legion.objects.filter(game=game).count() == 2
    assert has_defeated_measure(
        get_defeated_measures(game),
        Measure.Type.DISBAND_FORCES,
        {"legion_ids": legion_ids, "fleet_ids": []},
    )


@pytest.mark.django_db
def test_disbanded_legions_cannot_be_rebuilt_in_the_same_senate_phase(senate_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = senate_game
    game.state_treasury = 100
    game.save()
    _create_reserve_legions(game, [1, 2])
    legion_ids = list(Legion.objects.filter(game=game, number__in=[1, 2]).values_list("id", flat=True))
    _pass_motion(game, resolver, Measure.Type.DISBAND_FORCES, {
        "legion_ids": legion_ids,
        "fleet_ids": [],
    })

    # Act
    _pass_motion(game, resolver, Measure.Type.RAISE_FORCES, {
        "legion_count": 2,
        "fleet_count": 0,
    })

    # Assert
    assert list(Legion.objects.filter(game=game, destroyed=False).values_list("number", flat=True)) == [3, 4]


@pytest.mark.django_db
def test_forces_raised_this_senate_phase_cannot_be_disbanded(senate_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = senate_game
    game.state_treasury = 100
    game.save()
    _pass_motion(game, resolver, Measure.Type.RAISE_FORCES, {
        "legion_count": 1,
        "fleet_count": 0,
    })
    legion = Legion.objects.get(game=game)
    faction = game.factions.first()
    assert faction is not None

    # Act
    snapshot = GameStateSnapshot(game.id)
    result = ProposeDisbandingForcesAction.execute(
        game.id, faction.id, snapshot, {"Legions": [legion.id], "Fleets": []}, resolver
    )

    # Assert
    assert result.success is False
    assert Legion.objects.filter(game=game).count() == 1


@pytest.mark.django_db
def test_deployed_forces_cannot_be_disbanded(proconsul_campaign: Game, resolver: FakeRandomResolver):
    # Arrange
    game = proconsul_campaign
    legion = Legion.objects.create(game=game, number=1)
    legion.campaign = Campaign.objects.get(game=game)
    legion.save()
    faction = game.factions.first()
    assert faction is not None

    # Act
    snapshot = GameStateSnapshot(game.id)
    result = ProposeDisbandingForcesAction.execute(
        game.id, faction.id, snapshot, {"Legions": [legion.id], "Fleets": []}, resolver
    )

    # Assert
    assert result.success is False
    assert Legion.objects.filter(game=game).count() == 1


@pytest.mark.django_db
def test_proposal_names_the_selected_forces(senate_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = senate_game
    legions = _create_reserve_legions(game, [1, 2, 3])
    fleet = Fleet.objects.create(game=game, number=4, recently_raised=False)
    faction = _presiding_magistrate_faction(game)

    # Act
    snapshot = GameStateSnapshot(game.id)
    ProposeDisbandingForcesAction.execute(
        game.id,
        faction.id,
        snapshot,
        {"Legions": [l.id for l in legions], "Fleets": [fleet.id]},
        resolver,
    )

    # Assert
    game.refresh_from_db()
    assert get_current_description(game) == "Disband 3 legions (I–III) and 1 fleet (IV)"


@pytest.mark.django_db
def test_only_reserve_forces_are_offered_for_disbandment(proconsul_campaign: Game):
    # Arrange
    game = proconsul_campaign
    reserve_legion = Legion.objects.create(game=game, number=1, recently_raised=False)
    deployed_legion = Legion.objects.create(game=game, number=2)
    deployed_legion.campaign = Campaign.objects.get(game=game)
    deployed_legion.save()
    faction = _presiding_magistrate_faction(game)

    # Act
    actions = ProposeDisbandingForcesAction.get_schema(
        GameStateSnapshot(game.id), faction
    )

    # Assert
    legion_options = actions[0].field_descriptors[0]["options"]
    assert [option["id"] for option in legion_options] == [reserve_legion.id]


@pytest.mark.django_db
def test_disbanding_forces_is_unavailable_without_reserve_forces(proconsul_campaign: Game):
    # Arrange
    game = proconsul_campaign
    deployed_legion = Legion.objects.create(game=game, number=1)
    deployed_legion.campaign = Campaign.objects.get(game=game)
    deployed_legion.save()
    faction = _presiding_magistrate_faction(game)

    # Act
    allowed = ProposeDisbandingForcesAction.is_allowed(
        GameStateSnapshot(game.id), faction.id
    )

    # Assert
    assert allowed is None


@pytest.mark.django_db
def test_recruitment_restrictions_are_lifted_when_the_senate_phase_ends(senate_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = senate_game
    game.state_treasury = 100
    game.save()
    _create_reserve_legions(game, [1])
    legion_ids = list(Legion.objects.filter(game=game, number=1).values_list("id", flat=True))
    _pass_motion(game, resolver, Measure.Type.DISBAND_FORCES, {
        "legion_ids": legion_ids,
        "fleet_ids": [],
    })
    _pass_motion(game, resolver, Measure.Type.RAISE_FORCES, {
        "legion_count": 1,
        "fleet_count": 0,
    })

    # Act
    game.refresh_from_db()
    game.sub_phase = Game.SubPhase.END
    game.save()
    GameEngine.tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    legion_nums, _ = get_disbanded_numbers(game)
    assert legion_nums == []
    assert not Legion.objects.filter(game=game, recently_raised=True).exists()
