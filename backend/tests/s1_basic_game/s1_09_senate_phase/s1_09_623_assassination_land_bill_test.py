import pytest
from rorapp.actions.attempt_assassination import AttemptAssassinationAction
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.game_effect_item import GameEffect
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.meta.effect_executor import execute_effects_and_manage_actions
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.active_motion import has_active_proposal, get_current_description
from rorapp.helpers.suspended_proposal import suspend_proposal
from rorapp.models import Game, Measure, Senator
from tests.helpers import create_test_motion


def _setup_land_bill_assassination(
    game: Game,
    assassin: Senator,
    target: Senator,
    roll_result: int,
    caught: bool = False,
    sponsor: Senator | None = None,
):
    sponsor = sponsor or target
    cosponsor = Senator.objects.get(game=game, family_name="Manlius")
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.ASSASSINATION_RESOLUTION
    game.assassination_roll_result = roll_result
    game.assassination_roll_modifier = 0
    game.bodyguard_rerolls_remaining = 0
    game.interrupted_sub_phase = Game.SubPhase.OTHER_BUSINESS
    game.save()
    create_test_motion(
        game,
        measure_type=Measure.Type.PASS_LAND_BILL,
        parameters={
            "bill_type": "II",
            "sponsor": sponsor.id,
            "cosponsor": cosponsor.id,
        },
        senator_roles={
            str(sponsor.id): ["named_in_proposal"],
            str(cosponsor.id): ["named_in_proposal"],
        },
    )
    assassin.add_status_item(Senator.StatusItem.ASSASSIN)
    if caught:
        assassin.add_status_item(Senator.StatusItem.CAUGHT)
    assassin.save()
    target.add_status_item(Senator.StatusItem.ASSASSINATION_TARGET)
    target.save()
    sponsor.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
    sponsor.save()
    cosponsor.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
    cosponsor.save()


def _propose_land_bill(game: Game, sponsor: Senator, cosponsor: Senator) -> None:
    create_test_motion(
        game,
        measure_type=Measure.Type.PASS_LAND_BILL,
        parameters={
            "bill_type": "II",
            "sponsor": sponsor.id,
            "cosponsor": cosponsor.id,
        },
        senator_roles={
            str(sponsor.id): ["named_in_proposal"],
            str(cosponsor.id): ["named_in_proposal"],
        },
    )
    for senator in (sponsor, cosponsor):
        senator.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
        senator.save()


@pytest.mark.django_db
def test_caught_during_land_bill_only_kills_assassin(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    _setup_land_bill_assassination(
        game, cornelius, claudius, roll_result=1, caught=True
    )

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    cornelius.refresh_from_db()
    claudius.refresh_from_db()
    assert not cornelius.alive
    assert claudius.alive


@pytest.mark.django_db
def test_land_bill_vote_continues_when_sponsor_killed(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    _setup_land_bill_assassination(game, cornelius, claudius, roll_result=5)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    desc = get_current_description(game)
    assert desc is not None
    assert "land bill" in desc.lower()


@pytest.mark.django_db
def test_land_bill_vote_continues_after_no_effect_roll(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    _setup_land_bill_assassination(game, cornelius, claudius, roll_result=4)

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.OTHER_BUSINESS
    assert has_active_proposal(game)
    desc = get_current_description(game)
    assert desc is not None
    assert "land bill" in desc.lower()


@pytest.mark.django_db
def test_third_party_faction_may_assassinate_the_sponsor(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    manlius = Senator.objects.get(game=game, family_name="Manlius")
    furius = Senator.objects.get(game=game, family_name="Furius")
    _propose_land_bill(game, claudius, manlius)
    assert furius.faction_id is not None

    # Act
    result = AttemptAssassinationAction().execute(
        game.id,
        furius.faction_id,
        {"Assassin": furius.id, "Target": claudius.id},
        resolver,
    )

    # Assert
    assert result.success


@pytest.mark.django_db
def test_sponsor_faction_may_assassinate_outside_the_land_bill(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    manlius = Senator.objects.get(game=game, family_name="Manlius")
    fulvius = Senator.objects.get(game=game, family_name="Fulvius")
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    _propose_land_bill(game, claudius, manlius)
    assert fulvius.faction_id is not None

    # Act
    result = AttemptAssassinationAction().execute(
        game.id,
        fulvius.faction_id,
        {"Assassin": fulvius.id, "Target": cornelius.id},
        resolver,
    )

    # Assert
    assert result.success
    cornelius.refresh_from_db()
    assert cornelius.has_status_item(Senator.StatusItem.ASSASSINATION_TARGET)


@pytest.mark.django_db
def test_assassination_still_offered_when_sponsor_faction_already_targeted(
    senate_game: Game,
):
    # Arrange
    game = senate_game
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    manlius = Senator.objects.get(game=game, family_name="Manlius")
    furius = Senator.objects.get(game=game, family_name="Furius")
    _propose_land_bill(game, claudius, manlius)
    sponsor_faction = claudius.faction
    assert sponsor_faction is not None
    sponsor_faction.add_status_item(FactionStatusItem.ASSASSINATION_TARGETED)
    sponsor_faction.save()
    assert furius.faction_id is not None

    # Act
    schema = AttemptAssassinationAction().get_schema(
        GameStateSnapshot(game.id), furius.faction_id
    )

    # Assert
    assert len(schema) > 0


@pytest.mark.django_db
def test_third_party_faction_may_assassinate_a_non_sponsor(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    manlius = Senator.objects.get(game=game, family_name="Manlius")
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    furius = Senator.objects.get(game=game, family_name="Furius")
    _propose_land_bill(game, claudius, manlius)
    assert cornelius.faction_id is not None

    # Act
    result = AttemptAssassinationAction().execute(
        game.id,
        cornelius.faction_id,
        {"Assassin": cornelius.id, "Target": furius.id},
        resolver,
    )

    # Assert
    assert result.success
    furius.refresh_from_db()
    assert furius.has_status_item(Senator.StatusItem.ASSASSINATION_TARGET)


@pytest.mark.django_db
def test_caught_during_land_bill_spares_the_faction_of_the_assassin(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    valerius = Senator.objects.get(game=game, family_name="Valerius")
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    valerius.add_title(Senator.Title.FACTION_LEADER)
    valerius.save()
    _setup_land_bill_assassination(
        game, cornelius, claudius, roll_result=1, caught=True
    )
    influence_before = valerius.influence

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    valerius.refresh_from_db()
    assert valerius.influence == influence_before
    assert not valerius.has_status_item(Senator.StatusItem.ACCUSED)
    assert game.sub_phase == Game.SubPhase.OTHER_BUSINESS


@pytest.mark.django_db
def test_caught_targeting_a_non_sponsor_punishes_the_faction_of_the_assassin(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    valerius = Senator.objects.get(game=game, family_name="Valerius")
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    furius = Senator.objects.get(game=game, family_name="Furius")
    valerius.add_title(Senator.Title.FACTION_LEADER)
    valerius.save()
    # Furius sponsors nothing, so the attempt on him is an ordinary one (1.09.7)
    _setup_land_bill_assassination(
        game, cornelius, furius, roll_result=1, caught=True, sponsor=claudius
    )
    influence_before = valerius.influence
    resolver.dice_rolls = [3, 3]

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    valerius.refresh_from_db()
    assert valerius.influence == influence_before - 5
    assert game.sub_phase == Game.SubPhase.SPECIAL_MAJOR_PROSECUTION


@pytest.mark.django_db
def test_caught_during_a_suspended_land_bill_spares_the_faction_of_the_assassin(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    valerius = Senator.objects.get(game=game, family_name="Valerius")
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    manlius = Senator.objects.get(game=game, family_name="Manlius")
    valerius.add_title(Senator.Title.FACTION_LEADER)
    valerius.save()
    _propose_land_bill(game, claudius, manlius)
    # A special major prosecution stashes the bill, which is still on the table
    suspend_proposal(game.id)
    game.refresh_from_db()
    cornelius.refresh_from_db()
    claudius.refresh_from_db()
    game.sub_phase = Game.SubPhase.ASSASSINATION_RESOLUTION
    game.assassination_roll_result = 1
    game.assassination_roll_modifier = 0
    game.bodyguard_rerolls_remaining = 0
    game.interrupted_sub_phase = Game.SubPhase.OTHER_BUSINESS
    game.save()
    cornelius.add_status_item(Senator.StatusItem.ASSASSIN)
    cornelius.add_status_item(Senator.StatusItem.CAUGHT)
    cornelius.save()
    claudius.add_status_item(Senator.StatusItem.ASSASSINATION_TARGET)
    claudius.save()
    influence_before = valerius.influence
    # Only wanted if the exemption is missed and the punishment goes ahead
    resolver.dice_rolls = [3, 3]

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    cornelius.refresh_from_db()
    valerius.refresh_from_db()
    assert not cornelius.alive
    assert valerius.influence == influence_before
    assert not valerius.has_status_item(Senator.StatusItem.ACCUSED)


@pytest.mark.django_db
def test_land_bill_pass_applies_after_sponsor_is_assassinated(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    manlius = Senator.objects.get(game=game, family_name="Manlius")
    _setup_land_bill_assassination(game, cornelius, claudius, roll_result=5)
    game.unrest = 5
    game.save()
    from rorapp.helpers.active_motion import get_voting_motion
    motion = get_voting_motion(game)
    assert motion is not None
    motion.vote_modifiers = {"popular_appeal_yea": 15}
    motion.save()
    for faction in game.factions.all():
        faction.add_status_item(FactionStatusItem.DONE)
        faction.save()
    popularity_before = manlius.popularity

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    claudius.refresh_from_db()
    manlius.refresh_from_db()
    assert not claudius.alive
    assert game.count_effect(GameEffect.LAND_BILL_2) == 1
    assert game.unrest == 3
    assert manlius.popularity == popularity_before + 1


@pytest.mark.django_db
def test_land_bill_repeal_applies_after_sponsor_is_assassinated(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    cornelius = Senator.objects.get(game=game, family_name="Cornelius")
    claudius = Senator.objects.get(game=game, family_name="Claudius")
    claudius.popularity = 3
    claudius.save()
    _setup_land_bill_assassination(game, cornelius, claudius, roll_result=5)
    manlius = Senator.objects.get(game=game, family_name="Manlius")
    manlius.remove_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)
    manlius.save()
    from rorapp.models import Motion
    from rorapp.helpers.active_motion import get_voting_motion as _get_voting_motion
    existing_motion = _get_voting_motion(game)
    if existing_motion:
        existing_motion.status = Motion.Status.INVALIDATED
        existing_motion.save()
    create_test_motion(
        game,
        votes_yea=15,
        votes_nay=0,
        measure_type=Measure.Type.REPEAL_LAND_BILL,
        parameters={
            "bill_type": "II",
            "sponsor": claudius.id,
        },
        senator_roles={"named": [claudius.id]},
    )
    game.add_effect(GameEffect.LAND_BILL_2)
    game.unrest = 1
    game.save()
    for faction in game.factions.all():
        faction.add_status_item(FactionStatusItem.DONE)
        faction.save()

    # Act
    execute_effects_and_manage_actions(game.id, resolver)

    # Assert
    game.refresh_from_db()
    claudius.refresh_from_db()
    assert not claudius.alive
    assert game.count_effect(GameEffect.LAND_BILL_2) == 0
    assert game.unrest == 3
