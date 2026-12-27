import pytest
from rorapp.actions.veto_with_tribune import VetoWithTribuneAction
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import execute_action, tick
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import (
    get_voting_motion,
    is_consul_for_life_proposed,
)
from rorapp.models import Faction, Game, Log, Measure, Motion, Senator
from rorapp.serializers.helpers.cold.game_properties import get_votes_pending
from tests.helpers import create_test_motion


def _presiding_magistrate(game: Game) -> Senator:
    return next(
        s
        for s in Senator.objects.filter(game=game, alive=True)
        if s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
    )


def _make_candidate(game: Game, influence: int = 21) -> Senator:
    senator = next(
        s
        for s in Senator.objects.filter(game=game, alive=True)
        if not s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
    )
    senator.influence = influence
    senator.save()
    return senator


@pytest.mark.django_db
def test_passed_vote_grants_consul_for_life(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    candidate = _make_candidate(game)
    create_test_motion(
        game,
        votes_yea=20,
        votes_nay=0,
        measure_type=Measure.Type.NOMINATE_CONSUL_FOR_LIFE,
        parameters={"senator": candidate.id},
    )
    for faction in game.factions.all():
        faction.add_status_item(FactionStatusItem.DONE)
        faction.save()

    # Act
    tick(game.id, resolver)

    # Assert
    candidate.refresh_from_db()
    assert candidate.has_title(Senator.Title.CONSUL_FOR_LIFE)


@pytest.mark.django_db
def test_consul_for_life_gains_no_influence_and_no_offices(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    candidate = _make_candidate(game)
    previous_hrao = _presiding_magistrate(game)
    create_test_motion(
        game,
        votes_yea=20,
        votes_nay=0,
        measure_type=Measure.Type.NOMINATE_CONSUL_FOR_LIFE,
        parameters={"senator": candidate.id},
    )
    for faction in game.factions.all():
        faction.add_status_item(FactionStatusItem.DONE)
        faction.save()

    # Act
    tick(game.id, resolver)

    # Assert
    candidate.refresh_from_db()
    previous_hrao.refresh_from_db()
    assert candidate.influence == 21
    assert not candidate.has_title(Senator.Title.PRESIDING_MAGISTRATE)
    assert not candidate.has_title(Senator.Title.HRAO)
    assert previous_hrao.has_title(Senator.Title.HRAO)


@pytest.mark.django_db
def test_failed_vote_does_not_grant_consul_for_life(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    candidate = _make_candidate(game)
    create_test_motion(
        game,
        votes_yea=0,
        votes_nay=20,
        measure_type=Measure.Type.NOMINATE_CONSUL_FOR_LIFE,
        parameters={"senator": candidate.id},
    )
    for faction in game.factions.all():
        faction.add_status_item(FactionStatusItem.DONE)
        faction.save()

    # Act
    tick(game.id, resolver)

    # Assert
    candidate.refresh_from_db()
    assert not candidate.has_title(Senator.Title.CONSUL_FOR_LIFE)


@pytest.mark.django_db
def test_nominee_adds_his_influence_to_his_vote_total(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    candidate = _make_candidate(game)
    faction = candidate.faction
    assert faction is not None
    create_test_motion(
        game,
        measure_type=Measure.Type.NOMINATE_CONSUL_FOR_LIFE,
        parameters={"senator": candidate.id},
    )
    faction.add_status_item(FactionStatusItem.CALLED_TO_VOTE)
    faction.save()
    candidate.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
    candidate.save()
    base_votes = sum(
        s.votes for s in Senator.objects.filter(game=game, faction=faction)
    )

    # Act
    execute_action(game.id, faction.id, "Vote yea", {}, resolver)

    # Assert
    motion = get_voting_motion(game)
    assert motion is not None
    assert motion.votes_yea == base_votes + candidate.influence


@pytest.mark.django_db
def test_nominee_adds_his_influence_when_voting_nay_by_advanced_vote(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    candidate = _make_candidate(game)
    faction = candidate.faction
    assert faction is not None
    create_test_motion(
        game,
        measure_type=Measure.Type.NOMINATE_CONSUL_FOR_LIFE,
        parameters={"senator": candidate.id},
    )
    faction.add_status_item(FactionStatusItem.CALLED_TO_VOTE)
    faction.save()
    candidate.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
    candidate.save()
    faction_senators = list(Senator.objects.filter(game=game, faction=faction))
    selection = {
        "senator_votes": {
            str(s.id): {
                "decision": "nay" if s.id == candidate.id else "abstain",
                "bought_votes": 0,
            }
            for s in faction_senators
        }
    }

    # Act
    execute_action(game.id, faction.id, "Advanced vote", selection, resolver)

    # Assert
    motion = get_voting_motion(game)
    assert motion is not None
    assert motion.votes_nay == candidate.votes + candidate.influence


@pytest.mark.django_db
def test_nomination_lock_is_released_at_the_end_of_the_senate_phase(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.END
    game.save()
    some_senator = Senator.objects.filter(game=game, alive=True).first()
    assert some_senator is not None
    create_test_motion(
        game,
        status=Motion.Status.REJECTED,
        measure_type=Measure.Type.NOMINATE_CONSUL_FOR_LIFE,
        parameters={"senator": some_senator.id},
    )

    # Act
    tick(game.id, resolver)

    # Assert
    assert not is_consul_for_life_proposed(game)


@pytest.mark.django_db
def test_nomination_cannot_be_vetoed(senate_game: Game):
    # Arrange
    game = senate_game
    candidate = _make_candidate(game)
    create_test_motion(
        game,
        measure_type=Measure.Type.NOMINATE_CONSUL_FOR_LIFE,
        parameters={"senator": candidate.id},
    )
    pm_faction = _presiding_magistrate(game).faction
    assert pm_faction is not None
    other_faction = game.factions.exclude(id=pm_faction.id).first()
    assert other_faction is not None
    tribune_senator = Senator.objects.filter(game=game, faction=other_faction).first()
    assert tribune_senator is not None
    tribune_senator.add_status_item(Senator.StatusItem.FREE_TRIBUNE)
    tribune_senator.save()

    # Act
    allowed = VetoWithTribuneAction.is_allowed(
        GameStateSnapshot(game.id), other_faction.id
    )

    # Assert
    assert allowed is None


@pytest.mark.django_db
def test_pending_vote_count_includes_the_nominee_influence(senate_game: Game):
    # Arrange
    game = senate_game
    candidate = _make_candidate(game)
    base_pending = get_votes_pending(game)
    create_test_motion(
        game,
        measure_type=Measure.Type.NOMINATE_CONSUL_FOR_LIFE,
        parameters={"senator": candidate.id},
    )
    candidate.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
    candidate.save()

    # Act
    pending = get_votes_pending(game)

    # Assert
    assert pending == base_pending + candidate.influence


@pytest.mark.django_db
def test_nominee_influence_bonus_is_logged_when_he_votes(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    candidate = _make_candidate(game)
    faction = candidate.faction
    assert faction is not None
    create_test_motion(
        game,
        measure_type=Measure.Type.NOMINATE_CONSUL_FOR_LIFE,
        parameters={"senator": candidate.id},
    )
    faction.add_status_item(FactionStatusItem.CALLED_TO_VOTE)
    faction.save()
    candidate.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
    candidate.save()

    # Act
    execute_action(game.id, faction.id, "Vote yea", {}, resolver)

    # Assert
    logs = Log.objects.filter(game=game)
    assert any(
        f"{candidate.display_name} added {candidate.influence} votes to his own "
        "total from his influence as the Consul for Life nominee." in log.text
        for log in logs
    )


@pytest.mark.django_db
def test_nominee_influence_bonus_is_not_logged_when_he_abstains(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    candidate = _make_candidate(game)
    faction = candidate.faction
    assert faction is not None
    create_test_motion(
        game,
        measure_type=Measure.Type.NOMINATE_CONSUL_FOR_LIFE,
        parameters={"senator": candidate.id},
    )
    faction.add_status_item(FactionStatusItem.CALLED_TO_VOTE)
    faction.save()
    candidate.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
    candidate.save()
    faction_senators = list(Senator.objects.filter(game=game, faction=faction))
    selection = {
        "senator_votes": {
            str(s.id): {"decision": "abstain", "bought_votes": 0}
            for s in faction_senators
        }
    }

    # Act
    execute_action(game.id, faction.id, "Advanced vote", selection, resolver)

    # Assert
    logs = Log.objects.filter(game=game)
    assert not any("Consul for Life nominee" in log.text for log in logs)
