import pytest
from rorapp.actions.close_senate import CloseSenateAction
from rorapp.actions.nominate_consuls import NominateConsulsAction
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import GameEngine
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import has_active_proposal
from rorapp.models import Faction, Game, Measure, Senator
from tests.helpers import create_test_motion


@pytest.mark.django_db
def test_non_pm_faction_with_tribune_can_play_it(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.CONSULAR_ELECTION
    game.save()
    senators = list(Senator.objects.filter(game=game, alive=True))
    senators[0].add_title(Senator.Title.HRAO)
    senators[0].add_title(Senator.Title.ROME_CONSUL)
    senators[0].add_title(Senator.Title.PRESIDING_MAGISTRATE)
    senators[0].save()
    non_pm_faction = senators[0].faction
    assert non_pm_faction is not None
    other_faction = next(
        f for f in Faction.objects.filter(game=game) if f.id != non_pm_faction.id
    )
    other_faction.cards = ["tribune"]
    other_faction.save()

    # Act
    result = GameEngine.submit_action(
        game.id, other_faction.id, "Propose with tribune", {}, resolver
    )

    # Assert
    assert result.success
    other_faction.refresh_from_db()
    assert other_faction.has_status_item(FactionStatusItem.PLAYED_TRIBUNE)
    assert "tribune" not in other_faction.cards


@pytest.mark.django_db
def test_tribune_active_blocks_pm_proposal_actions(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.CONSULAR_ELECTION
    game.save()
    senators = list(Senator.objects.filter(game=game, alive=True))
    senators[0].add_title(Senator.Title.PRESIDING_MAGISTRATE)
    senators[0].add_title(Senator.Title.HRAO)
    senators[0].add_title(Senator.Title.ROME_CONSUL)
    senators[0].save()
    pm_faction = senators[0].faction
    assert pm_faction is not None
    other_faction = next(
        f for f in Faction.objects.filter(game=game) if f.id != pm_faction.id
    )
    other_faction.add_status_item(FactionStatusItem.PLAYED_TRIBUNE)
    other_faction.save()

    snapshot = GameStateSnapshot(game.id)

    # Act
    allowed = NominateConsulsAction.is_allowed(snapshot, pm_faction.id)

    # Assert
    assert allowed is None


@pytest.mark.django_db
def test_faction_with_tribune_active_can_make_consular_proposal(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.CONSULAR_ELECTION
    game.save()
    senators = list(Senator.objects.filter(game=game, alive=True))
    senators[0].add_title(Senator.Title.PRESIDING_MAGISTRATE)
    senators[0].add_title(Senator.Title.HRAO)
    senators[0].add_title(Senator.Title.ROME_CONSUL)
    senators[0].save()
    pm_faction = senators[0].faction
    assert pm_faction is not None
    other_faction = next(
        f for f in Faction.objects.filter(game=game) if f.id != pm_faction.id
    )
    other_faction.add_status_item(FactionStatusItem.PLAYED_TRIBUNE)
    other_faction.save()

    snapshot = GameStateSnapshot(game.id)

    # Act
    allowed = NominateConsulsAction.is_allowed(snapshot, other_faction.id)

    # Assert
    assert allowed is not None


@pytest.mark.django_db
def test_tribune_active_cleared_after_making_proposal(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.CONSULAR_ELECTION
    game.save()
    senators = list(Senator.objects.filter(game=game, alive=True))
    senators[0].add_title(Senator.Title.PRESIDING_MAGISTRATE)
    senators[0].add_title(Senator.Title.HRAO)
    senators[0].add_title(Senator.Title.ROME_CONSUL)
    senators[0].save()
    pm_faction = senators[0].faction
    assert pm_faction is not None
    other_faction = next(
        f for f in Faction.objects.filter(game=game) if f.id != pm_faction.id
    )
    other_faction.add_status_item(FactionStatusItem.PLAYED_TRIBUNE)
    other_faction.save()
    candidate_senators = [
        s for s in senators if not s.has_title(Senator.Title.ROME_CONSUL)
    ]

    # Act
    snapshot = GameStateSnapshot(game.id)
    result = NominateConsulsAction.execute(
        game.id,
        other_faction.id,
        snapshot,
        {"Consul 1": candidate_senators[0].id, "Consul 2": candidate_senators[1].id},
        resolver,
    )

    # Assert
    assert result.success
    other_faction.refresh_from_db()
    assert not other_faction.has_status_item(FactionStatusItem.PLAYED_TRIBUNE)
    game.refresh_from_db()
    assert has_active_proposal(game)


@pytest.mark.django_db
def test_close_senate_blocked_when_tribune_active(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    factions = list(Faction.objects.filter(game=game))
    pm_faction = next(
        f
        for f in factions
        if any(
            s.has_title(Senator.Title.PRESIDING_MAGISTRATE) for s in f.senators.all()
        )
    )
    non_pm_faction = next(f for f in factions if f.id != pm_faction.id)
    non_pm_faction.add_status_item(FactionStatusItem.PLAYED_TRIBUNE)
    non_pm_faction.save()

    snapshot = GameStateSnapshot(game.id)

    # Act
    allowed = CloseSenateAction.is_allowed(snapshot, pm_faction.id)

    # Assert
    assert allowed is None


@pytest.mark.django_db
def test_propose_with_both_free_tribune_and_card_spends_free_tribune_first(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.CONSULAR_ELECTION
    game.save()
    senators = list(Senator.objects.filter(game=game, alive=True))
    senators[0].add_title(Senator.Title.HRAO)
    senators[0].add_title(Senator.Title.ROME_CONSUL)
    senators[0].add_title(Senator.Title.PRESIDING_MAGISTRATE)
    senators[0].save()
    other_faction = next(
        f for f in Faction.objects.filter(game=game) if f.id != senators[0].faction_id
    )
    other_faction.cards = ["tribune"]
    other_faction.save()
    free_tribune_senator = Senator.objects.filter(game=game, faction=other_faction).first()
    assert free_tribune_senator is not None
    free_tribune_senator.add_status_item(Senator.StatusItem.FREE_TRIBUNE)
    free_tribune_senator.save()

    # Act
    result = GameEngine.submit_action(
        game.id, other_faction.id, "Propose with tribune", {}, resolver
    )

    # Assert
    assert result.success
    free_tribune_senator.refresh_from_db()
    assert not free_tribune_senator.has_status_item(Senator.StatusItem.FREE_TRIBUNE)
    other_faction.refresh_from_db()
    assert "tribune" in other_faction.cards
