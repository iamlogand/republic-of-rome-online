import pytest
from rorapp.actions.veto_with_tribune import VetoWithTribuneAction
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import submit_action, tick
from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import get_defeated_measures
from rorapp.measures.elect_dictator import ElectDictatorMeasure
from rorapp.models import Faction, Game, Measure, Motion, Senator

from tests.helpers import create_test_motion


def _setup_election_game(basic_game: Game) -> tuple:
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.DICTATOR_ELECTION
    game.save()
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    cornelius.add_title(Senator.Title.ROME_CONSUL)
    cornelius.add_title(Senator.Title.PRESIDING_MAGISTRATE)
    cornelius.add_title(Senator.Title.HRAO)
    cornelius.save()
    return game, cornelius, cornelius.faction


@pytest.mark.django_db
def test_dictator_election_passed_appoints_dictator(basic_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game, cornelius, _ = _setup_election_game(basic_game)
    julius = Senator.objects.get(game=game, family_name="Julius")
    create_test_motion(
        game,
        votes_yea=15,
        measure_type=Measure.Type.ELECT_DICTATOR,
        parameters={"senator": julius.id},
    )
    motion = Motion.objects.get(game=game, status=Motion.Status.VOTING)
    for faction in game.factions.all():
        motion.faction_abstain(faction.id, [])
    motion.save(update_fields=["faction_voting_states"])

    # Act
    tick(game.id, resolver)

    # Assert
    julius.refresh_from_db()
    assert julius.has_title(Senator.Title.DICTATOR)


@pytest.mark.django_db
def test_dictator_election_failed_adds_to_defeated_proposals(basic_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game, cornelius, _ = _setup_election_game(basic_game)
    julius = Senator.objects.get(game=game, family_name="Julius")
    create_test_motion(
        game,
        votes_nay=15,
        measure_type=Measure.Type.ELECT_DICTATOR,
        parameters={"senator": julius.id},
    )
    motion = Motion.objects.get(game=game, status=Motion.Status.VOTING)
    for faction in game.factions.all():
        motion.faction_abstain(faction.id, [])
    motion.save(update_fields=["faction_voting_states"])

    # Act
    tick(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert len(get_defeated_measures(game)) > 0


@pytest.mark.django_db
def test_pm_can_skip_to_censor_election(basic_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game, cornelius, pm_faction = _setup_election_game(basic_game)

    # Act
    submit_action(game.id, pm_faction.id, "Skip", {}, resolver)

    # Assert
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.CENSOR_ELECTION


@pytest.mark.django_db
def test_dictator_proposals_cannot_be_vetoed_by_tribune(basic_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.OTHER_BUSINESS
    game.save()
    julius = Senator.objects.get(game=game, family_name="Julius")
    julius.add_title(Senator.Title.DICTATOR)
    julius.add_title(Senator.Title.PRESIDING_MAGISTRATE)
    julius.add_title(Senator.Title.HRAO)
    julius.save()
    create_test_motion(game)
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    faction_1 = claudius.faction
    assert faction_1 is not None
    faction_1.cards = ["tribune"]
    faction_1.save()
    snapshot = GameStateSnapshot(game.id)

    # Act
    allowed = VetoWithTribuneAction.is_allowed(snapshot, faction_1.id)

    # Assert
    assert allowed is None


@pytest.mark.django_db
def test_tribune_raised_proposal_can_be_vetoed(basic_game: Game, resolver: FakeRandomResolver):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.OTHER_BUSINESS
    game.save()
    julius = Senator.objects.get(game=game, family_name="Julius")
    julius.add_title(Senator.Title.DICTATOR)
    julius.add_title(Senator.Title.PRESIDING_MAGISTRATE)
    julius.add_title(Senator.Title.HRAO)
    julius.save()
    create_test_motion(game)
    furius = Senator.objects.get(game=game, family_name="Furius")
    faction_2 = furius.faction
    assert faction_2 is not None
    faction_2.add_status_item(FactionStatusItem.PROPOSED_VIA_TRIBUNE)
    faction_2.save()
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    faction_1 = claudius.faction
    assert faction_1 is not None
    faction_1.cards = ["tribune"]
    faction_1.save()
    snapshot = GameStateSnapshot(game.id)

    # Act
    allowed = VetoWithTribuneAction.is_allowed(snapshot, faction_1.id)

    # Assert
    assert allowed is not None


@pytest.mark.django_db
def test_presiding_magistrate_can_nominate_dictator(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game, cornelius, pm_faction = _setup_election_game(basic_game)
    projection = GameStateProjection(GameStateSnapshot(game.id))

    # Act
    available, reasons = ElectDictatorMeasure.is_available(projection)

    # Assert
    assert available


@pytest.mark.django_db
def test_tribune_can_propose_dictator_election(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game, cornelius, pm_faction = _setup_election_game(basic_game)
    non_pm_faction = next(
        f for f in Faction.objects.filter(game=game) if f.id != pm_faction.id
    )
    non_pm_faction.cards = ["tribune"]
    non_pm_faction.save()

    # Act
    result = submit_action(
        game.id, non_pm_faction.id, "Propose with Tribune", {}, resolver
    )

    # Assert
    assert result.success
    assert Motion.objects.filter(
        game=game,
        owner=non_pm_faction,
        status=Motion.Status.BUILDING,
        proposed_via_tribune=True,
    ).exists()
    assert not submit_action(game.id, pm_faction.id, "Skip", {}, resolver).success
    assert game.pending_decisions.get().faction == non_pm_faction
