import pytest

from rorapp.actions.veto_with_tribune import VetoWithTribuneAction
from rorapp.classes.concession import Concession
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import (
    rebuild_motion_measures,
    submit_action,
    submit_motion_for_voting,
    tick,
)
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import (
    get_defeated_measures,
    get_voting_motion,
    has_active_proposal,
)
from rorapp.helpers.hot.active_motion import (
    any_faction_called_to_vote,
    faction_is_done_voting,
    senator_is_named_in_active_motion,
)
from rorapp.models import Faction, Game, Legion, Measure, Motion, Senator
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
    non_pm_faction.save()
    motion = Motion.objects.get(game=game, status=Motion.Status.VOTING)
    motion.faction_abstain(non_pm_faction.id, [])
    motion.save(update_fields=["faction_voting_states"])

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
    non_pm_faction = next(f for f in factions if f.id != pm_faction.id)
    non_pm_faction.cards = ["tribune"]
    non_pm_faction.save()
    motion = Motion.objects.get(game=game, status=Motion.Status.VOTING)
    motion.faction_abstain(pm_faction.id, [])
    motion.call_faction_to_vote(non_pm_faction.id)
    motion.save(update_fields=["faction_voting_states"])

    # Act
    submit_action(
        game.id, non_pm_faction.id, "Veto with tribune", {}, resolver
    )

    # Assert
    motion.refresh_from_db()
    assert motion.status == Motion.Status.VETOED
    assert not faction_is_done_voting([motion], pm_faction.id)
    assert not any_faction_called_to_vote([motion])


@pytest.mark.django_db
def test_faction_can_veto_while_called_to_vote(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    motion = create_test_motion(game)
    non_pm_faction = next(
        f
        for f in Faction.objects.filter(game=game)
        if not any(
            s.has_title(Senator.Title.PRESIDING_MAGISTRATE) for s in f.senators.all()
        )
    )
    non_pm_faction.cards = ["tribune"]
    non_pm_faction.save()
    motion.call_faction_to_vote(non_pm_faction.id)
    motion.save(update_fields=["faction_voting_states"])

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
    motion = Motion.objects.get(game=game, status=Motion.Status.VOTING)
    motion.add_senator_role(named_senator.id, Motion.SenatorRole.NAMED_IN_PROPOSAL)
    motion.save(update_fields=["senator_roles"])

    # Act
    submit_action(
        game.id, non_pm_faction.id, "Veto with tribune", {}, resolver
    )

    # Assert
    motion.refresh_from_db()
    assert motion.status == Motion.Status.VETOED
    assert not senator_is_named_in_active_motion([motion], named_senator.id)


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


def _put_to_vote(game: Game, entries: list[dict]) -> bool:
    tick(game.id)
    draft = Motion.objects.get(game=game, status=Motion.Status.BUILDING)
    assert rebuild_motion_measures(game.id, draft.id, entries, draft.owner)
    draft.refresh_from_db()
    return submit_motion_for_voting(game.id, draft, draft.owner)[0]


def _veto(game: Game, resolver: FakeRandomResolver) -> None:
    faction = Faction.objects.get(game=game, position=3)
    faction.cards = ["tribune"]
    faction.save()
    assert submit_action(
        game.id, faction.id, "Veto with tribune", {}, resolver
    ).success


@pytest.mark.django_db
def test_vetoed_forces_motion_can_be_proposed_again(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    legion = Legion.objects.create(game=game, number=1, recently_raised=False)
    entries = [
        {
            "type": Measure.Type.RAISE_FORCES,
            "parameters": {"legion_count": 1, "fleet_count": 0},
        },
        {
            "type": Measure.Type.DISBAND_FORCES,
            "parameters": {"legion_ids": [legion.id], "fleet_ids": []},
        },
    ]
    assert _put_to_vote(game, entries)
    _veto(game, resolver)

    # Act
    submitted = _put_to_vote(game, entries)

    # Assert
    assert submitted


@pytest.mark.django_db
def test_every_concession_in_vetoed_motion_can_be_proposed_again(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.add_concession(Concession.MINING)
    game.add_concession(Concession.HARBOR_FEES)
    game.save()
    senator = Senator.objects.get(game=game, family_name="Julius")
    entries = [
        {
            "type": Measure.Type.AWARD_CONCESSION,
            "parameters": {"concession": c.value, "senator": senator.id},
        }
        for c in (Concession.MINING, Concession.HARBOR_FEES)
    ]
    assert _put_to_vote(game, entries)
    _veto(game, resolver)

    # Act
    submitted = _put_to_vote(game, entries)

    # Assert
    assert submitted


@pytest.mark.django_db
def test_vetoed_land_bill_type_cannot_be_proposed_again(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    sponsors = Senator.objects.filter(game=game, faction__position=1)
    entries = [
        {
            "type": Measure.Type.PASS_LAND_BILL,
            "parameters": {
                "bill_type": "I",
                "sponsor": sponsors[0].id,
                "cosponsor": sponsors[1].id,
            },
        }
    ]
    assert _put_to_vote(game, entries)
    _veto(game, resolver)

    # Act
    submitted = _put_to_vote(game, entries)

    # Assert
    assert not submitted


@pytest.mark.django_db
def test_vetoed_consular_slate_cannot_be_nominated_again(
    senate_consular_election_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_consular_election_game
    senators = list(
        Senator.objects.filter(game=game).exclude(titles__contains="Rome Consul")
    )
    slate = [senators[0].id, senators[1].id]
    entries = [
        {
            "type": Measure.Type.ELECT_CONSULS,
            "parameters": {"consul_1": slate[0], "consul_2": slate[1]},
        }
    ]
    assert _put_to_vote(game, entries)
    _veto(game, resolver)
    entries[0]["parameters"] = {"consul_1": slate[1], "consul_2": slate[0]}

    # Act
    submitted = _put_to_vote(game, entries)

    # Assert
    assert not submitted
