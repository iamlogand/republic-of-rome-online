import pytest
from rorapp.actions.accept_land_bill_sponsorship import AcceptLandBillSponsorshipAction
from rorapp.actions.advanced_vote import AdvancedVoteAction
from rorapp.actions.propose_repealing_land_bill import ProposeRepealingLandBillAction
from rorapp.actions.refuse_land_bill_sponsorship import RefuseLandBillSponsorshipAction
from rorapp.actions.veto_with_tribune import VetoWithTribuneAction
from rorapp.actions.vote_call_faction import CallFactionToVoteAction
from rorapp.actions.vote_yea import VoteYeaAction
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.game_effect_item import GameEffect
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.meta.effect_executor import execute_effects_and_manage_actions
from rorapp.models import AvailableAction, Faction, Game, Log, Senator


def _setup_repeal_vote(game: Game, bill_type: str, yea: int, nay: int) -> Senator:
    senator = next(
        s
        for s in Senator.objects.filter(game=game, alive=True)
        if s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
    )
    game.current_proposal = (
        f"Repeal type {bill_type} land bill sponsored by {senator.display_name}"
    )
    game.votes_yea = yea
    game.votes_nay = nay
    game.save()
    for faction in game.factions.all():
        faction.add_status_item(FactionStatusItem.DONE)
        faction.save()
    return senator


def _setup_repeal_sponsor(game: Game, own_sponsor: bool = True) -> tuple[Faction, Senator]:
    senators = list(
        Senator.objects.filter(game=game, alive=True, location="Rome")
        .exclude(faction__isnull=True)
        .order_by("id")
    )
    proposer = next(
        s for s in senators if s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
    )
    sponsor = (
        proposer
        if own_sponsor
        else next(s for s in senators if s.faction_id != proposer.faction_id)
    )
    sponsor.popularity = 6
    sponsor.save()
    game.add_effect(GameEffect.LAND_BILL_2)
    game.save()
    faction = proposer.faction
    assert faction is not None
    return faction, sponsor


def _propose_repeal(
    game: Game, resolver: FakeRandomResolver, own_sponsor: bool = True
) -> tuple[Faction, Senator]:
    faction, sponsor = _setup_repeal_sponsor(game, own_sponsor)
    ProposeRepealingLandBillAction().execute(
        game.id,
        faction.id,
        {"Bill type": "II", "Sponsor": sponsor.id},
        resolver,
    )
    execute_effects_and_manage_actions(game.id, resolver)
    return faction, sponsor


@pytest.mark.django_db
def test_land_bill_repeal_pass_removes_effect_marker(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.add_effect(GameEffect.LAND_BILL_2)
    game.save()
    _setup_repeal_vote(game, "II", 15, 0)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.LAND_BILL_2) == 0


@pytest.mark.django_db
def test_land_bill_repeal_pass_increases_unrest(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.unrest = 1
    game.add_effect(GameEffect.LAND_BILL_2)
    game.save()
    _setup_repeal_vote(game, "II", 15, 0)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.unrest == 3


@pytest.mark.django_db
@pytest.mark.parametrize("yea,nay", [(15, 0), (15, 16)])
@pytest.mark.parametrize(
    "bill_type,effect,initial_pop,expected_pop",
    [("II", GameEffect.LAND_BILL_2, 5, 3), ("III", GameEffect.LAND_BILL_3, 7, 3)],
)
def test_land_bill_repeal_sponsorship_cost_applies_regardless_of_outcome(
    senate_game: Game,
    resolver: FakeRandomResolver,
    bill_type: str,
    effect: GameEffect,
    initial_pop: int,
    expected_pop: int,
    yea: int,
    nay: int,
):
    # Arrange
    game = senate_game
    game.add_effect(effect)
    game.save()
    sponsor = _setup_repeal_vote(game, bill_type, yea, nay)
    sponsor.popularity = initial_pop
    sponsor.save()

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    sponsor.refresh_from_db()
    assert sponsor.popularity == expected_pop


@pytest.mark.django_db
def test_land_bill_repeal_pass_voted_yea_non_sponsor_loses_popularity(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    senators = list(Senator.objects.filter(game=game, alive=True))
    sponsor = senators[0]
    game.current_proposal = (
        f"Repeal type II land bill sponsored by {sponsor.display_name}"
    )
    game.save()
    faction = game.factions.first()
    assert faction is not None
    faction.add_status_item(FactionStatusItem.CALLED_TO_VOTE)
    faction.save()
    voter = faction.senators.first()
    assert voter is not None
    initial_pop = voter.popularity

    # Act
    VoteYeaAction().execute(game.id, faction.id, {}, resolver)

    # Assert
    voter.refresh_from_db()
    assert voter.popularity == initial_pop - 1


@pytest.mark.django_db
def test_land_bill_repeal_pass_only_removes_one_marker(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.add_effect(GameEffect.LAND_BILL_2)
    game.add_effect(GameEffect.LAND_BILL_2)
    game.save()
    _setup_repeal_vote(game, "II", 15, 0)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.LAND_BILL_2) == 1


@pytest.mark.django_db
def test_land_bill_repeal_pass_blocks_second_repeal(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.add_effect(GameEffect.LAND_BILL_2)
    game.save()
    _setup_repeal_vote(game, "II", 15, 0)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.has_unavailable_proposal("repeal type II land bill")


@pytest.mark.django_db
def test_land_bill_repeal_fail_blocks_second_repeal(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.add_effect(GameEffect.LAND_BILL_2)
    game.save()
    _setup_repeal_vote(game, "II", 0, 15)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.has_unavailable_proposal("repeal type II land bill")


@pytest.mark.django_db
def test_land_bill_repeal_veto_blocks_second_repeal(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.add_effect(GameEffect.LAND_BILL_2)
    sponsor = Senator.objects.filter(game=game, alive=True).first()
    assert sponsor is not None
    sponsor.popularity = 3
    sponsor.save()
    game.current_proposal = (
        f"Repeal type II land bill sponsored by {sponsor.display_name}"
    )
    game.save()
    non_pm_faction = next(
        f
        for f in game.factions.all()
        if not any(
            s.has_title(Senator.Title.PRESIDING_MAGISTRATE) for s in f.senators.all()
        )
    )
    non_pm_faction.cards = ["tribune"]
    non_pm_faction.save()

    # Act
    VetoWithTribuneAction().execute(game.id, non_pm_faction.id, {}, resolver)

    # Assert
    game.refresh_from_db()
    assert game.has_unavailable_proposal("repeal type II land bill")


@pytest.mark.django_db
def test_land_bill_repeal_fail_keeps_effect_marker(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    game.add_effect(GameEffect.LAND_BILL_2)
    game.save()
    _setup_repeal_vote(game, "II", 0, 15)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.count_effect(GameEffect.LAND_BILL_2) == 1


@pytest.mark.django_db
@pytest.mark.parametrize("own_sponsor", [True, False])
def test_repeal_requires_consent_only_from_another_factions_sponsor(
    senate_game: Game, resolver: FakeRandomResolver, own_sponsor: bool
):
    # Arrange
    game = senate_game
    proposing_faction, sponsor = _setup_repeal_sponsor(game, own_sponsor)

    # Act
    ProposeRepealingLandBillAction().execute(
        game.id,
        proposing_faction.id,
        {"Bill type": "II", "Sponsor": sponsor.id},
        resolver,
    )
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    sponsor.refresh_from_db()
    assert sponsor.has_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
    assert sponsor.has_status_item(Senator.StatusItem.CONSENT_REQUIRED) is not own_sponsor
    assert sponsor.faction_id is not None
    actions = set(
        AvailableAction.objects.filter(game=game, faction_id=sponsor.faction_id).values_list(
            "base_name", flat=True
        )
    )
    assert ("Accept land bill sponsorship" in actions) is not own_sponsor
    assert ("Refuse land bill sponsorship" in actions) is not own_sponsor
    assert "Accept risky command" not in actions
    assert "Refuse risky command" not in actions
    assert ("Vote yea" in actions) is own_sponsor
    if not own_sponsor:
        assert not AvailableAction.objects.filter(
            game=game,
            base_name__in=["Vote yea", "Vote nay", "Advanced vote", "Call faction to vote"],
        ).exists()


@pytest.mark.django_db
def test_accepting_repeal_sponsorship_opens_voting(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    proposing_faction, sponsor = _propose_repeal(game, resolver, own_sponsor=False)
    sponsor_faction = sponsor.faction
    assert sponsor_faction is not None

    # Act
    AcceptLandBillSponsorshipAction().execute(game.id, sponsor_faction.id, {}, resolver)
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    sponsor.refresh_from_db()
    assert not sponsor.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
    assert AvailableAction.objects.filter(
        game=game, faction_id=proposing_faction.id, base_name="Vote yea"
    ).exists()
    assert Log.objects.filter(
        game=game, text=f"{sponsor.display_name} agreed to sponsor the land bill repeal."
    ).exists()


@pytest.mark.django_db
def test_refusing_repeal_sponsorship_allows_another_proposal(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    proposing_faction, sponsor = _propose_repeal(game, resolver, own_sponsor=False)
    sponsor_faction = sponsor.faction
    assert sponsor_faction is not None

    # Act
    RefuseLandBillSponsorshipAction().execute(game.id, sponsor_faction.id, {}, resolver)
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    sponsor.refresh_from_db()
    assert not game.current_proposal
    assert not sponsor.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
    assert not sponsor.has_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
    assert not game.has_unavailable_proposal("repeal type II land bill")
    assert AvailableAction.objects.filter(
        game=game,
        faction_id=proposing_faction.id,
        base_name="Propose repealing land bill",
    ).exists()
    assert Log.objects.filter(
        game=game, text=f"{sponsor.display_name} declined to sponsor the land bill repeal."
    ).exists()


@pytest.mark.django_db
@pytest.mark.parametrize("sponsor_called", [True, False])
def test_vote_nay_excluded_only_for_repeal_sponsors_faction(
    senate_game: Game, resolver: FakeRandomResolver, sponsor_called: bool
):
    # Arrange
    game = senate_game
    proposing_faction, sponsor = _propose_repeal(game, resolver, own_sponsor=False)
    sponsor_faction = sponsor.faction
    assert sponsor_faction is not None
    AcceptLandBillSponsorshipAction().execute(game.id, sponsor_faction.id, {}, resolver)
    faction = sponsor_faction if sponsor_called else proposing_faction
    if sponsor_called:
        CallFactionToVoteAction().execute(
            game.id,
            proposing_faction.id,
            {"target_faction_id": sponsor_faction.id},
            resolver,
        )

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    assert AvailableAction.objects.filter(
        game=game, faction=faction, base_name="Vote nay"
    ).exists() is not sponsor_called


@pytest.mark.django_db
@pytest.mark.parametrize("sponsor_decision", ["yea", "nay"])
def test_advanced_vote_requires_repeal_sponsor_yea_but_allows_other_senators_nay(
    senate_game: Game, resolver: FakeRandomResolver, sponsor_decision: str
):
    # Arrange
    game = senate_game
    _, sponsor = _propose_repeal(game, resolver)
    faction = sponsor.faction
    assert faction is not None
    votes = {
        str(s.id): {
            "decision": sponsor_decision if s.id == sponsor.id else "nay",
            "bought_votes": 0,
        }
        for s in Senator.objects.filter(game=game, faction=faction, alive=True)
    }

    # Act
    result = AdvancedVoteAction().execute(
        game.id, faction.id, {"senator_votes": votes}, resolver
    )

    # Assert
    assert result.success is (sponsor_decision == "yea")
    if sponsor_decision == "nay":
        assert result.message == "The land bill repeal sponsor must vote yea."


@pytest.mark.django_db
@pytest.mark.parametrize("unaligned", [True, False])
def test_repeal_rejects_sponsor_without_faction_or_outside_rome(
    senate_game: Game, resolver: FakeRandomResolver, unaligned: bool
):
    # Arrange
    game = senate_game
    proposing_faction, sponsor = _setup_repeal_sponsor(game, own_sponsor=False)
    if unaligned:
        sponsor.faction = None
    else:
        sponsor.location = "Sicilia"
    sponsor.save()

    # Act
    result = ProposeRepealingLandBillAction().execute(
        game.id,
        proposing_faction.id,
        {"Bill type": "II", "Sponsor": sponsor.id},
        resolver,
    )

    # Assert
    assert not result.success
    assert result.message == "Sponsor must be in Rome and belong to a faction."
