import pytest
from rorapp.actions.close_senate import CloseSenateAction
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import (
    execute_action,
    rebuild_motion_measures,
    submit_action,
    submit_motion_for_voting,
    tick,
)
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Faction, Game, Log, Measure, Motion, Senator

from tests.helpers import complete_voting, create_test_motion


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
    result = submit_action(
        game.id, other_faction.id, "Propose with Tribune", {}, resolver
    )

    # Assert
    assert result.success
    assert Motion.objects.filter(
        game=game,
        owner=other_faction,
        status=Motion.Status.BUILDING,
        proposed_via_tribune=True,
    ).exists()
    other_faction.refresh_from_db()
    assert "tribune" not in other_faction.cards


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
    Motion.objects.create(
        game=game,
        turn=game.turn,
        owner=non_pm_faction,
        status=Motion.Status.PENDING,
        proposed_via_tribune=True,
    )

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
    free_tribune_senator = Senator.objects.filter(
        game=game, faction=other_faction
    ).first()
    assert free_tribune_senator is not None
    free_tribune_senator.add_status_item(Senator.StatusItem.FREE_TRIBUNE)
    free_tribune_senator.save()

    # Act
    result = submit_action(
        game.id, other_faction.id, "Propose with Tribune", {}, resolver
    )

    # Assert
    assert result.success
    free_tribune_senator.refresh_from_db()
    assert not free_tribune_senator.has_status_item(Senator.StatusItem.FREE_TRIBUNE)
    other_faction.refresh_from_db()
    assert "tribune" in other_faction.cards


@pytest.mark.django_db
def test_tribune_active_blocks_pm_proposal_actions(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.OTHER_BUSINESS
    game.save()
    senators = list(Senator.objects.filter(game=game, alive=True))
    senators[0].add_title(Senator.Title.HRAO)
    senators[0].add_title(Senator.Title.ROME_CONSUL)
    senators[0].add_title(Senator.Title.PRESIDING_MAGISTRATE)
    senators[0].save()
    pm_faction = senators[0].faction
    assert pm_faction is not None
    other_faction = next(
        f for f in Faction.objects.filter(game=game) if f.id != pm_faction.id
    )
    Motion.objects.create(
        game=game,
        turn=game.turn,
        owner=other_faction,
        status=Motion.Status.PENDING,
        proposed_via_tribune=True,
    )

    # Act
    result = submit_action(game.id, pm_faction.id, "Submit motion", {}, resolver)

    # Assert
    assert not result.success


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
    senators[0].add_title(Senator.Title.HRAO)
    senators[0].add_title(Senator.Title.ROME_CONSUL)
    senators[0].add_title(Senator.Title.PRESIDING_MAGISTRATE)
    senators[0].save()
    other_faction = next(
        f for f in Faction.objects.filter(game=game) if f.id != senators[0].faction_id
    )
    other_faction.cards = ["tribune"]
    other_faction.save()

    # Act
    result = submit_action(
        game.id, other_faction.id, "Propose with Tribune", {}, resolver
    )

    # Assert
    assert result.success
    assert Motion.objects.filter(
        game=game,
        owner=other_faction,
        status=Motion.Status.BUILDING,
        proposed_via_tribune=True,
    ).exists()


@pytest.mark.django_db
def test_submission_marks_tribune_proposer(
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
    motion = Motion.objects.create(
        game=game,
        status=Motion.Status.BUILDING,
        turn=game.turn,
        owner=other_faction,
        proposed_via_tribune=True,
    )
    Measure.objects.create(
        motion=motion,
        type=Measure.Type.ELECT_CONSULS,
        parameters={"consul_1": senators[0].id, "consul_2": senators[1].id},
    )

    # Act
    success, _ = submit_motion_for_voting(game.id, motion, other_faction)

    # Assert
    assert success
    other_faction.refresh_from_db()
    assert other_faction.has_status_item(FactionStatusItem.PROPOSED_VIA_TRIBUNE)


def _give_tribune(game, pm_id):
    faction = game.factions.exclude(id=pm_id).first()
    faction.cards = ["tribune", "tribune"]
    faction.save()
    return faction


@pytest.mark.django_db
def test_takeover_replaces_pm_draft_and_transfers_editing(
    senate_consular_election_game, resolver
):
    game = senate_consular_election_game
    tick(game.id, resolver)
    draft = game.motions.get(status=Motion.Status.BUILDING)
    pm = draft.owner
    player = _give_tribune(game, pm.id)
    Measure.objects.create(
        motion=draft,
        type=Measure.Type.ELECT_CONSULS,
        consents={str(pm.senators.first().id): "requested"},
    )

    assert submit_action(
        game.id, player.id, "Propose with Tribune", {}, resolver
    ).success
    draft.refresh_from_db()
    assert draft.owner == player and draft.proposed_via_tribune
    assert not draft.measures.exists()
    assert draft.available_measure_types
    assert game.pending_decisions.get().faction == player
    assert not submit_action(
        game.id, player.id, "Propose with Tribune", {}, resolver
    ).success
    player.refresh_from_db()
    assert player.cards == ["tribune"]
    assert rebuild_motion_measures(game.id, draft.id, [], pm) is None
    senators = list(game.senators.filter(alive=True).exclude(family_name="Cornelius"))
    entries = [
        {
            "type": Measure.Type.ELECT_CONSULS,
            "parameters": {"consul_1": senators[0].id, "consul_2": senators[1].id},
        }
    ]
    assert rebuild_motion_measures(game.id, draft.id, entries, player)
    assert submit_action(game.id, player.id, "Submit motion", {}, resolver).success
    draft.refresh_from_db()
    assert draft.status == Motion.Status.VOTING
    # Submission frees the faction's slot even while the vote is ongoing.
    assert submit_action(
        game.id, player.id, "Propose with Tribune", {}, resolver
    ).success
    assert game.motions.get(status=Motion.Status.PENDING).owner == player


@pytest.mark.django_db
def test_cancel_returns_clean_draft_to_pm(senate_consular_election_game, resolver):
    game = senate_consular_election_game
    tick(game.id, resolver)
    draft = game.motions.get(status=Motion.Status.BUILDING)
    pm = draft.owner
    player = _give_tribune(game, pm.id)
    assert submit_action(
        game.id, player.id, "Propose with Tribune", {}, resolver
    ).success
    Measure.objects.create(motion=draft, type=Measure.Type.ELECT_CONSULS)
    assert not submit_action(game.id, pm.id, "Cancel Tribune", {}, resolver).success
    assert submit_action(game.id, player.id, "Cancel Tribune", {}, resolver).success
    draft.refresh_from_db()
    assert draft.owner == pm and not draft.proposed_via_tribune
    assert not draft.measures.exists()
    assert game.pending_decisions.get().faction == pm
    player.refresh_from_db()
    assert player.cards == ["tribune"]


@pytest.mark.django_db
def test_queued_motion_waits_for_vote_before_becoming_editable(
    senate_consular_election_game, resolver
):
    game = senate_consular_election_game
    vote = create_test_motion(game, votes_yea=1, votes_nay=2)
    player = _give_tribune(game, vote.owner_id)
    assert submit_action(
        game.id, player.id, "Propose with Tribune", {}, resolver
    ).success
    pending = game.motions.get(status=Motion.Status.PENDING)
    assert pending.owner == player and pending.proposed_via_tribune
    assert not pending.available_measure_types
    assert not pending.measures.exists()
    assert rebuild_motion_measures(game.id, pending.id, [], player) is None
    assert not submit_motion_for_voting(game.id, pending, player)[0]
    assert not submit_action(
        game.id, player.id, "Propose with Tribune", {}, resolver
    ).success
    vote.refresh_from_db()
    assert vote.status == Motion.Status.VOTING
    complete_voting(game)
    tick(game.id, resolver)
    pending.refresh_from_db()
    assert pending.status == Motion.Status.BUILDING
    assert pending.owner == player and pending.proposed_via_tribune
    assert pending.available_measure_types
    assert game.motions.count() == 2


@pytest.mark.django_db
def test_queued_tribune_waits_through_prosecutions(senate_prosecution_game, resolver):
    from rorapp.effects.create_motion import CreateMotionEffect
    from rorapp.helpers.cold.end_prosecutions import end_prosecutions

    game = senate_prosecution_game
    pending = game.motions.create(
        owner=game.factions.first(),
        turn=game.turn,
        status=Motion.Status.PENDING,
        proposed_via_tribune=True,
    )
    snapshot = GameStateSnapshot(game.id)
    assert CreateMotionEffect.validate(snapshot)
    CreateMotionEffect.execute(game.id, snapshot, resolver)
    draft = game.motions.get(status=Motion.Status.BUILDING)
    assert not draft.proposed_via_tribune
    pending.refresh_from_db()
    assert pending.status == Motion.Status.PENDING
    end_prosecutions(game.id)
    tick(game.id, resolver)
    pending.refresh_from_db()
    assert pending.status == Motion.Status.BUILDING
    assert pending.available_measure_types


@pytest.mark.django_db
def test_unactivated_tribune_expires_at_senate_end(
    senate_consular_election_game, resolver
):
    from rorapp.effects.senate_phase_end import SenatePhaseEndEffect

    game = senate_consular_election_game
    player = _give_tribune(game, game.factions.first().id)
    assert execute_action(
        game.id, player.id, "Propose with Tribune", {}, resolver
    ).success
    assert game.motions.get().status == Motion.Status.PENDING
    game.sub_phase = Game.SubPhase.END
    game.save()
    SenatePhaseEndEffect.execute(game.id, GameStateSnapshot(game.id), resolver)
    assert not game.motions.filter(status=Motion.Status.PENDING).exists()


@pytest.mark.django_db
@pytest.mark.parametrize("outcome", ["vote", "cancel_draft", "cancel_queue"])
def test_queue_behind_tribune_draft(senate_consular_election_game, resolver, outcome):
    game = senate_consular_election_game
    tick(game.id, resolver)
    draft = game.motions.get(status=Motion.Status.BUILDING)
    pm = draft.owner
    first, second = game.factions.exclude(id=pm.id)
    for faction in (first, second, pm):
        faction.cards = ["tribune"]
        faction.save()

    def play(faction, action="Propose with Tribune"):
        return submit_action(game.id, faction.id, action, {}, resolver).success

    assert play(first)
    senators = list(game.senators.filter(alive=True).exclude(family_name="Cornelius"))
    entries = [
        {
            "type": Measure.Type.ELECT_CONSULS,
            "parameters": {"consul_1": senators[0].id, "consul_2": senators[1].id},
        }
    ]
    assert rebuild_motion_measures(game.id, draft.id, entries, first)
    measure = draft.measures.get()
    assert play(second)
    draft.refresh_from_db()
    assert draft.owner == first and draft.status == Motion.Status.BUILDING
    assert draft.measures.get() == measure
    assert game.pending_decisions.get().faction == first
    pending = game.motions.get(status=Motion.Status.PENDING)
    assert pending.owner == second and pending.proposed_via_tribune
    assert rebuild_motion_measures(game.id, pending.id, [], second) is None

    if outcome == "cancel_queue":
        assert play(second, "Cancel Tribune")
        assert not game.motions.filter(status=Motion.Status.PENDING).exists()
        draft.refresh_from_db()
        assert draft.owner == first and draft.measures.get() == measure
        return
    if outcome == "cancel_draft":
        assert play(first, "Cancel Tribune")
    else:
        assert play(first, "Submit motion")
        pending.refresh_from_db()
        assert pending.status == Motion.Status.PENDING
        complete_voting(game)
        tick(game.id, resolver)
    pending.refresh_from_db()
    assert pending.status == Motion.Status.BUILDING and pending.owner == second
    assert game.pending_decisions.get().faction == second


@pytest.mark.django_db
@pytest.mark.parametrize("cancel_first_queued", [True, False])
def test_one_unsubmitted_tribune_per_faction_in_play_order(
    senate_consular_election_game, resolver, cancel_first_queued
):
    game = senate_consular_election_game
    tick(game.id, resolver)
    draft = game.motions.get(status=Motion.Status.BUILDING)
    pm = draft.owner
    first, second = game.factions.exclude(id=pm.id)

    def play(faction, action="Propose with Tribune"):
        return submit_action(game.id, faction.id, action, {}, resolver).success

    for faction in (first, second, pm):
        faction.cards = ["tribune", "tribune"]
        faction.save()
        assert play(faction)
        assert not play(faction)
        faction.refresh_from_db()
        assert faction.cards == ["tribune"]
        assert (
            game.actions.filter(faction=faction, base_name="Cancel Tribune").count()
            == 1
        )

    queued = list(game.motions.filter(status=Motion.Status.PENDING).order_by("id"))
    assert [m.owner for m in queued] == [second, pm]
    if cancel_first_queued:
        assert play(second, "Cancel Tribune")
        assert game.motions.get(status=Motion.Status.BUILDING) == draft
        assert game.motions.get(status=Motion.Status.PENDING) == queued[1]
    assert play(first, "Cancel Tribune")
    if not cancel_first_queued:
        assert game.motions.get(status=Motion.Status.BUILDING) == queued[0]
        assert play(second, "Cancel Tribune")
    assert game.motions.get(status=Motion.Status.BUILDING) == queued[1]
    assert not game.motions.filter(status=Motion.Status.PENDING).exists()


@pytest.mark.django_db
@pytest.mark.parametrize("free", [True, False])
@pytest.mark.parametrize(
    "status, action",
    [
        (Motion.Status.BUILDING, "take over the current motion"),
        (Motion.Status.VOTING, "queue a motion"),
    ],
)
def test_tribune_play_logs_provider_in_same_entry(
    senate_consular_election_game, resolver, free, status, action
):
    game = senate_consular_election_game
    motion = create_test_motion(game, status=status)
    player = _give_tribune(game, motion.owner_id)
    if free:
        provider = player.senators.first()
        provider.statesman_name = "M. Porcius Cato the Elder"
        provider.add_status_item(Senator.StatusItem.FREE_TRIBUNE)
        provider.save()

    result = execute_action(game.id, player.id, "Propose with Tribune", {}, resolver)

    assert result.success
    expected = f"{player.display_name} played a Tribune to {action}."
    if free:
        expected += " This used M. Porcius Cato the Elder's free Tribune."
    assert Log.objects.get(game=game).text == expected


@pytest.mark.django_db
@pytest.mark.parametrize(
    "sub_phase, measure_type",
    [
        (Game.SubPhase.CENSOR_ELECTION, Measure.Type.ELECT_CENSOR),
        (Game.SubPhase.DICTATOR_ELECTION, Measure.Type.ELECT_DICTATOR),
        (Game.SubPhase.GOVERNOR_ELECTIONS, Measure.Type.ELECT_GOVERNOR),
    ],
)
def test_tribune_can_be_queued_while_a_faction_is_called_to_vote(
    senate_game: Game,
    resolver: FakeRandomResolver,
    sub_phase: Game.SubPhase,
    measure_type: Measure.Type,
):
    # Arrange
    senate_game.sub_phase = sub_phase
    senate_game.save()
    senate_game.provinces.create(name="Sicilia")
    motion = create_test_motion(senate_game, measure_type=measure_type)
    called, tribune_holder = Faction.objects.filter(
        game=senate_game, position__in=[2, 3]
    ).order_by("position")
    motion.call_faction_to_vote(called.id)
    motion.save(update_fields=["faction_voting_states"])
    tribune_holder.cards = ["tribune"]
    tribune_holder.save()

    # Act
    result = submit_action(
        senate_game.id, tribune_holder.id, "Propose with Tribune", {}, resolver
    )

    # Assert
    assert result.success
    motion.refresh_from_db()
    assert motion.status == Motion.Status.VOTING
    assert Motion.objects.get(status=Motion.Status.PENDING).owner == tribune_holder
