import pytest
from rorapp.actions.accept_land_bill_sponsorship import AcceptLandBillSponsorshipAction
from rorapp.actions.propose_passing_land_bill import ProposePassingLandBillAction
from rorapp.actions.refuse_land_bill_sponsorship import RefuseLandBillSponsorshipAction
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.active_motion import has_active_proposal, get_current_description
from rorapp.models import Game, Senator
from rorapp.engine import GameEngine


def _senators_from_different_factions(game: Game) -> tuple:
    """Return (sponsor, cosponsor) where sponsor holds the presiding magistrate title."""
    senators = list(
        Senator.objects.filter(game=game, alive=True, location="Rome")
        .exclude(faction__isnull=True)
        .select_related("faction")
        .order_by("id")
    )
    presiding_magistrate = next(
        (s for s in senators if s.has_title(Senator.Title.PRESIDING_MAGISTRATE)),
        None,
    )
    if presiding_magistrate is None:
        raise ValueError("No presiding magistrate found among senators in Rome")
    cosponsor = next(
        (s for s in senators if s.faction_id != presiding_magistrate.faction_id),
        None,
    )
    if cosponsor is None:
        raise ValueError("Could not find a senator from a different faction to cosponsor")
    return presiding_magistrate, cosponsor


def _propose_land_bill(game: Game, resolver: FakeRandomResolver) -> tuple:
    sponsor, cosponsor = _senators_from_different_factions(game)
    faction = sponsor.faction
    snapshot = GameStateSnapshot(game.id)
    ProposePassingLandBillAction.execute(
        game_id=game.id,
        faction_id=faction.id,
        snapshot=snapshot,
        selection={
            "Bill type": "II",
            "Sponsor": sponsor.id,
            "Co-sponsor": cosponsor.id,
        },
        random_resolver=resolver,
    )
    sponsor.refresh_from_db()
    cosponsor.refresh_from_db()
    return sponsor, cosponsor


@pytest.mark.django_db
def test_propose_land_bill_sets_consent_required_on_out_of_faction_cosponsor(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Act
    sponsor, cosponsor = _propose_land_bill(senate_game, resolver)

    # Assert
    assert not sponsor.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)
    assert cosponsor.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)


@pytest.mark.django_db
def test_propose_land_bill_sets_proposal_string(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Act
    _propose_land_bill(senate_game, resolver)

    # Assert
    senate_game.refresh_from_db()
    desc = get_current_description(senate_game)
    assert desc is not None
    assert desc.startswith("Pass type II land bill")


@pytest.mark.django_db
def test_partial_consent_preserves_proposal(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    sponsor, cosponsor = _propose_land_bill(senate_game, resolver)
    sponsor_faction = sponsor.faction
    assert sponsor_faction is not None

    # Act
    GameEngine.execute_action(
        game_id=senate_game.id,
        faction_id=sponsor_faction.id,
        action_base_name="Accept land bill sponsorship",
        selection={},
        random_resolver=resolver,
    )

    # Assert
    senate_game.refresh_from_db()
    assert has_active_proposal(senate_game)
    cosponsor.refresh_from_db()
    assert cosponsor.has_status_item(Senator.StatusItem.CONSENT_REQUIRED)


@pytest.mark.django_db
def test_both_accept_clears_consent_required(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    sponsor, cosponsor = _propose_land_bill(senate_game, resolver)
    sponsor_faction = sponsor.faction
    cosponsor_faction = cosponsor.faction
    assert sponsor_faction is not None
    assert cosponsor_faction is not None

    # Act
    GameEngine.execute_action(
        game_id=senate_game.id,
        faction_id=sponsor_faction.id,
        action_base_name="Accept land bill sponsorship",
        selection={},
        random_resolver=resolver,
    )
    GameEngine.execute_action(
        game_id=senate_game.id,
        faction_id=cosponsor_faction.id,
        action_base_name="Accept land bill sponsorship",
        selection={},
        random_resolver=resolver,
    )

    # Assert
    senate_game.refresh_from_db()
    assert has_active_proposal(senate_game)
    assert not Senator.objects.filter(
        game=senate_game, status_items__contains="consent required"
    ).exists()


@pytest.mark.django_db
def test_sponsor_refuse_clears_proposal(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange — propose from a non-PM faction (via tribune) so the PM sponsor needs consent
    game = senate_game
    sponsor, cosponsor = _senators_from_different_factions(game)
    proposing_faction = cosponsor.faction
    assert proposing_faction is not None
    proposing_faction.add_status_item(FactionStatusItem.PLAYED_TRIBUNE)
    proposing_faction.save()
    snapshot = GameStateSnapshot(game.id)
    ProposePassingLandBillAction.execute(
        game_id=game.id,
        faction_id=proposing_faction.id,
        snapshot=snapshot,
        selection={
            "Bill type": "II",
            "Sponsor": sponsor.id,
            "Co-sponsor": cosponsor.id,
        },
        random_resolver=resolver,
    )
    sponsor.refresh_from_db()
    sponsor_faction = sponsor.faction
    assert sponsor_faction is not None

    # Act
    GameEngine.execute_action(
        game_id=game.id,
        faction_id=sponsor_faction.id,
        action_base_name="Refuse land bill sponsorship",
        selection={},
        random_resolver=resolver,
    )

    # Assert
    game.refresh_from_db()
    assert not has_active_proposal(game)
    assert not Senator.objects.filter(
        game=game, status_items__contains="consent required"
    ).exists()


@pytest.mark.django_db
def test_cosponsor_refuse_clears_proposal(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    sponsor, cosponsor = _propose_land_bill(senate_game, resolver)
    cosponsor_faction = cosponsor.faction
    assert cosponsor_faction is not None

    GameEngine.execute_action(
        game_id=senate_game.id,
        faction_id=sponsor.faction.id,
        action_base_name="Accept land bill sponsorship",
        selection={},
        random_resolver=resolver,
    )

    # Act
    GameEngine.execute_action(
        game_id=senate_game.id,
        faction_id=cosponsor_faction.id,
        action_base_name="Refuse land bill sponsorship",
        selection={},
        random_resolver=resolver,
    )

    # Assert
    senate_game.refresh_from_db()
    assert not has_active_proposal(senate_game)
    assert not Senator.objects.filter(
        game=senate_game, status_items__contains="consent required"
    ).exists()
