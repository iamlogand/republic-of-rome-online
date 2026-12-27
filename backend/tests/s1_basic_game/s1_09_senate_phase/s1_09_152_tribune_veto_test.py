import pytest
from rorapp.actions.veto_with_tribune import VetoWithTribuneAction
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import submit_action
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import has_active_proposal, get_voting_motion, get_defeated_measures
from rorapp.models import Faction, Fleet, Game, Legion, Measure, Motion, Senator, War
from tests.helpers import create_test_motion


@pytest.mark.django_db
def test_proposer_faction_can_veto_own_proposal(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    create_test_motion(game)
    pm_faction = next(
        f
        for f in Faction.objects.filter(game=game)
        if any(
            s.has_title(Senator.Title.PRESIDING_MAGISTRATE) for s in f.senators.all()
        )
    )
    pm_faction.cards = ["tribune"]
    pm_faction.save()

    from rorapp.game_state.game_state_snapshot import GameStateSnapshot

    snapshot = GameStateSnapshot(game.id)

    # Act
    allowed = VetoWithTribuneAction.is_allowed(snapshot, pm_faction.id)

    # Assert
    assert allowed is not None


@pytest.mark.django_db
def test_pm_faction_can_veto_tribune_proposal(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    create_test_motion(game)
    factions = list(Faction.objects.filter(game=game))
    pm_faction = next(
        f
        for f in factions
        if any(
            s.has_title(Senator.Title.PRESIDING_MAGISTRATE) for s in f.senators.all()
        )
    )
    pm_faction.cards = ["tribune"]
    pm_faction.save()

    from rorapp.game_state.game_state_snapshot import GameStateSnapshot

    snapshot = GameStateSnapshot(game.id)

    # Act
    allowed = VetoWithTribuneAction.is_allowed(snapshot, pm_faction.id)

    # Assert
    assert allowed is not None


@pytest.mark.django_db
def test_faction_with_tribune_can_veto_proposal(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    create_test_motion(game)
    non_pm_faction = next(
        f
        for f in Faction.objects.filter(game=game)
        if not any(
            s.has_title(Senator.Title.PRESIDING_MAGISTRATE) for s in f.senators.all()
        )
    )
    non_pm_faction.cards = ["tribune"]
    non_pm_faction.save()

    # Act
    result = submit_action(
        game.id, non_pm_faction.id, "Veto with tribune", {}, resolver
    )

    # Assert
    assert result.success
    assert not has_active_proposal(game)
    motion = get_voting_motion(game)
    assert motion is None


@pytest.mark.django_db
def test_faction_without_tribune_cannot_veto(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    create_test_motion(game)
    non_pm_faction = next(
        f
        for f in Faction.objects.filter(game=game)
        if not any(
            s.has_title(Senator.Title.PRESIDING_MAGISTRATE) for s in f.senators.all()
        )
    )
    non_pm_faction.cards = []
    non_pm_faction.save()

    from rorapp.game_state.game_state_snapshot import GameStateSnapshot

    snapshot = GameStateSnapshot(game.id)

    # Act
    allowed = VetoWithTribuneAction.is_allowed(snapshot, non_pm_faction.id)

    # Assert
    assert allowed is None


@pytest.mark.django_db
def test_faction_that_is_done_cannot_veto(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    create_test_motion(game)
    non_pm_faction = next(
        f
        for f in Faction.objects.filter(game=game)
        if not any(
            s.has_title(Senator.Title.PRESIDING_MAGISTRATE) for s in f.senators.all()
        )
    )
    non_pm_faction.cards = ["tribune"]
    non_pm_faction.add_status_item(FactionStatusItem.DONE)
    non_pm_faction.save()

    from rorapp.game_state.game_state_snapshot import GameStateSnapshot

    snapshot = GameStateSnapshot(game.id)

    # Act
    allowed = VetoWithTribuneAction.is_allowed(snapshot, non_pm_faction.id)

    # Assert
    assert allowed is None


@pytest.mark.django_db
def test_veto_adds_proposal_to_defeated_proposals(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    senators = list(Senator.objects.filter(game=game, alive=True))
    create_test_motion(
        game,
        measure_type=Measure.Type.ELECT_CONSULS,
        parameters={"consul_1": senators[0].id, "consul_2": senators[1].id},
    )
    non_pm_faction = next(
        f
        for f in Faction.objects.filter(game=game)
        if not any(
            s.has_title(Senator.Title.PRESIDING_MAGISTRATE) for s in f.senators.all()
        )
    )
    non_pm_faction.cards = ["tribune"]
    non_pm_faction.save()

    # Act
    result = submit_action(
        game.id, non_pm_faction.id, "Veto with tribune", {}, resolver
    )

    # Assert
    assert result.success
    assert len(get_defeated_measures(game)) > 0


@pytest.mark.django_db
def test_veto_removes_tribune_from_hand(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    create_test_motion(game)
    non_pm_faction = next(
        f
        for f in Faction.objects.filter(game=game)
        if not any(
            s.has_title(Senator.Title.PRESIDING_MAGISTRATE) for s in f.senators.all()
        )
    )
    non_pm_faction.cards = ["tribune"]
    non_pm_faction.save()

    # Act
    submit_action(
        game.id, non_pm_faction.id, "Veto with tribune", {}, resolver
    )

    # Assert
    non_pm_faction.refresh_from_db()
    assert "tribune" not in non_pm_faction.cards


@pytest.mark.django_db
def test_veto_clears_faction_done_and_called_to_vote_statuses(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    create_test_motion(game, votes_yea=5)
    factions = list(Faction.objects.filter(game=game))
    pm_faction = next(
        f
        for f in factions
        if any(
            s.has_title(Senator.Title.PRESIDING_MAGISTRATE) for s in f.senators.all()
        )
    )
    pm_faction.add_status_item(FactionStatusItem.DONE)
    pm_faction.save()
    non_pm_faction = next(f for f in factions if f.id != pm_faction.id)
    non_pm_faction.cards = ["tribune"]
    non_pm_faction.add_status_item(FactionStatusItem.CALLED_TO_VOTE)
    non_pm_faction.save()

    # Act
    submit_action(
        game.id, non_pm_faction.id, "Veto with tribune", {}, resolver
    )

    # Assert
    pm_faction.refresh_from_db()
    non_pm_faction.refresh_from_db()
    assert not pm_faction.has_status_item(FactionStatusItem.DONE)
    assert not non_pm_faction.has_status_item(FactionStatusItem.CALLED_TO_VOTE)


@pytest.mark.django_db
def test_faction_can_veto_while_called_to_vote(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    create_test_motion(game)
    non_pm_faction = next(
        f
        for f in Faction.objects.filter(game=game)
        if not any(
            s.has_title(Senator.Title.PRESIDING_MAGISTRATE) for s in f.senators.all()
        )
    )
    non_pm_faction.cards = ["tribune"]
    non_pm_faction.add_status_item(FactionStatusItem.CALLED_TO_VOTE)
    non_pm_faction.save()

    from rorapp.game_state.game_state_snapshot import GameStateSnapshot

    snapshot = GameStateSnapshot(game.id)

    # Act
    allowed = VetoWithTribuneAction.is_allowed(snapshot, non_pm_faction.id)

    # Assert
    assert allowed is not None


@pytest.mark.django_db
def test_veto_clears_named_in_proposal_status(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    create_test_motion(game)
    factions = list(Faction.objects.filter(game=game))
    non_pm_faction = next(
        f
        for f in factions
        if not any(
            s.has_title(Senator.Title.PRESIDING_MAGISTRATE) for s in f.senators.all()
        )
    )
    non_pm_faction.cards = ["tribune"]
    non_pm_faction.save()
    named_senator = Senator.objects.filter(game=game).first()
    assert named_senator is not None
    named_senator.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
    named_senator.save()

    # Act
    submit_action(
        game.id, non_pm_faction.id, "Veto with tribune", {}, resolver
    )

    # Assert
    named_senator.refresh_from_db()
    assert not named_senator.has_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)


@pytest.mark.django_db
def test_veto_with_free_tribune_removes_status_not_card(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    create_test_motion(game)
    faction = Faction.objects.filter(game=game).first()
    assert faction is not None
    free_tribune_senator = Senator.objects.filter(game=game, faction=faction).first()
    assert free_tribune_senator is not None
    free_tribune_senator.add_status_item(Senator.StatusItem.FREE_TRIBUNE)
    free_tribune_senator.save()

    # Act
    result = submit_action(
        game.id, faction.id, "Veto with tribune", {}, resolver
    )

    # Assert
    assert result.success
    free_tribune_senator.refresh_from_db()
    assert not free_tribune_senator.has_status_item(Senator.StatusItem.FREE_TRIBUNE)
    faction.refresh_from_db()
    assert "tribune" not in faction.cards


@pytest.mark.django_db
def test_faction_cannot_veto_while_commander_consent_is_pending(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    senators = list(Senator.objects.filter(game=game, alive=True))
    commander = senators[1]
    commander.add_status_item(Senator.StatusItem.CONSENT_REQUIRED)
    commander.save()
    motion = create_test_motion(
        game,
        measure_type=Measure.Type.DEPLOY_FORCES,
        senator_roles={str(commander.id): ["consent_required"]},
    )
    non_pm_faction = next(
        f
        for f in Faction.objects.filter(game=game)
        if not any(
            s.has_title(Senator.Title.PRESIDING_MAGISTRATE) for s in f.senators.all()
        )
    )
    non_pm_faction.cards = ["tribune"]
    non_pm_faction.save()

    snapshot = GameStateSnapshot(game.id)

    # Act
    allowed = VetoWithTribuneAction.is_allowed(snapshot, non_pm_faction.id)

    # Assert
    assert allowed is None


