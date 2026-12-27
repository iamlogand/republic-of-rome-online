from typing import List

import pytest

from rorapp.actions.vote_nay import VoteNayAction
from rorapp.actions.vote_yea import VoteYeaAction
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.auto_close_governor_elections import (
    AutoCloseGovernorElectionsEffect,
)
from rorapp.engine import submit_action, tick
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.cold.kill_senator import kill_senator
from rorapp.helpers.cold.provinces import province_static_fields
from rorapp.game_state.game_state_projection import GameStateProjection
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.measures.elect_governor import ElectGovernorMeasure
from rorapp.models import AvailableAction, Faction, Game, Measure, Motion, Province, Senator
from tests.helpers import create_test_motion


@pytest.fixture
def election_game(basic_game: Game) -> Game:
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.sub_phase = Game.SubPhase.GOVERNOR_ELECTIONS
    game.save()
    presiding = Senator.objects.filter(game=game, alive=True).order_by("id").first()
    assert presiding is not None
    presiding.add_title(Senator.Title.ROME_CONSUL)
    presiding.add_title(Senator.Title.HRAO)
    presiding.add_title(Senator.Title.PRESIDING_MAGISTRATE)
    presiding.save()
    return game


def _add_province(game: Game, name: str) -> Province:
    return Province.objects.create(
        game=game, name=name, developed=False, **province_static_fields(name)
    )


def _presiding_faction(game: Game) -> Faction:
    senator = Senator.objects.get(
        game=game, titles__contains=Senator.Title.PRESIDING_MAGISTRATE.value
    )
    assert senator.faction is not None
    return senator.faction


def _candidates(game: Game, faction: Faction) -> List[Senator]:
    return [
        s
        for s in Senator.objects.filter(game=game, faction=faction, alive=True)
        if not s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
    ]


def _option_ids(available_actions: List[AvailableAction], field_name: str) -> List[int]:
    ids: List[int] = []
    for available_action in available_actions:
        for field in available_action.field_descriptors:
            if field["name"] == field_name:
                ids.extend(option["id"] for option in field["options"])
    return ids


def _setup_all_factions_done(game: Game) -> None:
    for faction in Faction.objects.filter(game=game):
        faction.add_status_item(FactionStatusItem.DONE)
        faction.save()


@pytest.mark.django_db
def test_pm_can_close_elections_when_no_vacant_provinces_remain(
    election_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = election_game
    faction = _presiding_faction(game)

    # Act
    result = submit_action(
        game.id, faction.id, "Close governor elections", {}, resolver
    )

    # Assert
    assert result.success
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.OTHER_BUSINESS


@pytest.mark.django_db
def test_a_won_motion_sends_the_governor_out_of_rome(
    election_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = election_game
    province = _add_province(game, "Sicilia")
    tick(game.id)
    faction = _presiding_faction(game)
    candidate = _candidates(game, faction)[0]

    create_test_motion(
        game,
        votes_yea=15,
        measure_type=Measure.Type.ELECT_GOVERNOR,
        parameters={"province": province.id, "senator": candidate.id},
    )
    _setup_all_factions_done(game)

    # Act
    tick(game.id, resolver)

    # Assert
    province.refresh_from_db()
    candidate.refresh_from_db()
    assert province.governor_id == candidate.id
    assert candidate.location == "Sicilia"


@pytest.mark.django_db
def test_the_last_remaining_candidate_is_appointed_automatically(
    election_game: Game
):
    # Arrange
    game = election_game
    province = _add_province(game, "Sicilia")
    faction = _presiding_faction(game)
    sole = _candidates(game, faction)[0]
    for senator in Senator.objects.filter(game=game, alive=True).exclude(id=sole.id):
        if not senator.has_title(Senator.Title.PRESIDING_MAGISTRATE):
            senator.add_title(Senator.Title.CENSOR)
            senator.save()

    # Act
    tick(game.id)

    # Assert
    province.refresh_from_db()
    sole.refresh_from_db()
    assert province.governor_id == sole.id
    assert sole.location == "Sicilia"
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.OTHER_BUSINESS


@pytest.mark.django_db
def test_the_sole_candidate_for_two_provinces_still_needs_a_vote(
    election_game: Game
):
    # Arrange
    game = election_game
    _add_province(game, "Sicilia")
    _add_province(game, "Macedonia")
    faction = _presiding_faction(game)
    sole = _candidates(game, faction)[0]
    for senator in Senator.objects.filter(game=game, alive=True).exclude(id=sole.id):
        if not senator.has_title(Senator.Title.PRESIDING_MAGISTRATE):
            senator.add_title(Senator.Title.CENSOR)
            senator.save()

    # Act
    tick(game.id)

    # Assert
    assert not Province.objects.filter(game=game, governor__isnull=False).exists()
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.GOVERNOR_ELECTIONS


@pytest.mark.django_db
def test_elections_close_when_no_candidate_remains(
    election_game: Game
):
    # Arrange
    game = election_game
    _add_province(game, "Sicilia")
    game.sub_phase = Game.SubPhase.GOVERNOR_ELECTIONS
    game.save()
    for senator in Senator.objects.filter(game=game, alive=True):
        if not senator.has_title(Senator.Title.PRESIDING_MAGISTRATE):
            senator.add_title(Senator.Title.CENSOR)
            senator.save()

    # Act
    valid = AutoCloseGovernorElectionsEffect.validate(GameStateSnapshot(game.id))
    tick(game.id)

    # Assert
    assert valid is True
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.OTHER_BUSINESS


@pytest.mark.django_db
def test_an_elected_governor_hands_on_his_titles(
    election_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = election_game
    province = _add_province(game, "Sicilia")
    tick(game.id)
    faction = _presiding_faction(game)
    candidate = _candidates(game, faction)[0]
    candidate.add_title(Senator.Title.HRAO)
    presiding = Senator.objects.get(
        game=game, titles__contains=Senator.Title.PRESIDING_MAGISTRATE.value
    )
    presiding.remove_title(Senator.Title.HRAO)
    presiding.save()
    candidate.save()

    create_test_motion(
        game,
        votes_yea=15,
        measure_type=Measure.Type.ELECT_GOVERNOR,
        parameters={"province": province.id, "senator": candidate.id},
    )
    _setup_all_factions_done(game)

    # Act
    tick(game.id, resolver)

    # Assert
    candidate.refresh_from_db()
    assert not candidate.has_title(Senator.Title.HRAO)
    assert Senator.objects.filter(
        game=game, alive=True, titles__contains=Senator.Title.HRAO.value
    ).exists()


@pytest.mark.django_db
def test_a_governors_death_reopens_the_election(
    election_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = election_game
    province = _add_province(game, "Sicilia")
    tick(game.id)
    faction = _presiding_faction(game)
    candidate = _candidates(game, faction)[0]
    create_test_motion(
        game,
        votes_yea=15,
        measure_type=Measure.Type.ELECT_GOVERNOR,
        parameters={"province": province.id, "senator": candidate.id},
    )
    _setup_all_factions_done(game)
    tick(game.id, resolver)

    # Act
    candidate.refresh_from_db()
    kill_senator(candidate)
    tick(game.id)

    # Assert
    province.refresh_from_db()
    assert province.governor_id is None
    game.refresh_from_db()
    assert game.sub_phase == Game.SubPhase.GOVERNOR_ELECTIONS


@pytest.mark.django_db
def test_elections_open_when_a_province_is_vacant(
    election_game: Game,
):
    # Arrange
    game = election_game
    _add_province(game, "Sicilia")

    # Act
    projection = GameStateProjection(GameStateSnapshot(game.id))
    available, reasons = ElectGovernorMeasure.is_available(projection)

    # Assert
    assert available


@pytest.mark.django_db
def test_a_defeated_pairing_may_not_be_proposed_again(
    election_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = election_game
    province = _add_province(game, "Sicilia")
    tick(game.id)
    faction = _presiding_faction(game)
    candidate = _candidates(game, faction)[0]

    # Defeat the motion
    create_test_motion(
        game,
        votes_nay=15,
        measure_type=Measure.Type.ELECT_GOVERNOR,
        parameters={"province": province.id, "senator": candidate.id},
    )
    _setup_all_factions_done(game)
    tick(game.id, resolver)

    # Act
    projection = GameStateProjection(GameStateSnapshot(game.id))
    errors = ElectGovernorMeasure.validate(
        projection,
        {"province": province.id, "senator": candidate.id},
    )

    # Assert
    assert len(errors) > 0


@pytest.mark.django_db
def test_a_major_office_holder_is_not_a_candidate(
    election_game: Game,
):
    # Arrange
    game = election_game
    _add_province(game, "Sicilia")
    faction = _presiding_faction(game)
    candidates = _candidates(game, faction)
    # Give a candidate a major office
    office_holder = candidates[0]
    office_holder.add_title(Senator.Title.FIELD_CONSUL)
    office_holder.save()

    # Act
    projection = GameStateProjection(GameStateSnapshot(game.id))
    options = ElectGovernorMeasure.get_options(projection)
    available_ids = {o["id"] for o in options.get("senator", []) if o.get("available", True)}

    # Assert
    assert office_holder.id not in available_ids


@pytest.mark.django_db
def test_an_unaligned_senator_may_be_elected(
    election_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = election_game
    province = _add_province(game, "Sicilia")
    unaligned = Senator.objects.create(
        family_name="Testonius",
        game=game,
        code="TST",
        military=1,
        oratory=2,
        loyalty=3,
        influence=4,
    )
    tick(game.id)

    # Create a motion to elect the unaligned senator
    create_test_motion(
        game,
        votes_yea=15,
        measure_type=Measure.Type.ELECT_GOVERNOR,
        parameters={"province": province.id, "senator": unaligned.id},
    )
    _setup_all_factions_done(game)

    # Act
    tick(game.id, resolver)

    # Assert
    province.refresh_from_db()
    unaligned.refresh_from_db()
    assert province.governor_id == unaligned.id
    assert unaligned.location == "Sicilia"


@pytest.mark.django_db
def test_a_governor_may_not_be_recalled_the_turn_he_was_elected(
    election_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = election_game
    province = _add_province(game, "Sicilia")
    tick(game.id)
    faction = _presiding_faction(game)
    candidate = _candidates(game, faction)[0]
    create_test_motion(
        game,
        votes_yea=15,
        measure_type=Measure.Type.ELECT_GOVERNOR,
        parameters={"province": province.id, "senator": candidate.id},
    )
    _setup_all_factions_done(game)
    tick(game.id, resolver)

    province.refresh_from_db()
    assert province.recently_elected

    # Act
    projection = GameStateProjection(GameStateSnapshot(game.id))
    options = ElectGovernorMeasure.get_options(projection)
    available_province_ids = {
        o["id"] for o in options.get("province", []) if o.get("available", True)
    }

    # Assert
    assert province.id not in available_province_ids


@pytest.mark.django_db
def test_the_sitting_governor_is_not_offered_as_his_own_replacement(
    election_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = election_game
    province = _add_province(game, "Sicilia")
    tick(game.id)
    faction = _presiding_faction(game)
    candidate = _candidates(game, faction)[0]
    create_test_motion(
        game,
        votes_yea=15,
        measure_type=Measure.Type.ELECT_GOVERNOR,
        parameters={"province": province.id, "senator": candidate.id},
    )
    _setup_all_factions_done(game)
    tick(game.id, resolver)

    # Make the province recallable (clear recently_elected)
    province.refresh_from_db()
    province.recently_elected = False
    province.save()

    # Act
    projection = GameStateProjection(GameStateSnapshot(game.id))
    options = ElectGovernorMeasure.get_options(projection)
    available_senator_ids = {
        o["id"] for o in options.get("senator", []) if o.get("available", True)
    }

    # Assert
    candidate.refresh_from_db()
    assert candidate.location != "Rome"
    assert candidate.id not in available_senator_ids


