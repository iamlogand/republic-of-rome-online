import pytest

from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.effects.helpers.cold.unanimous_defeat import handle_unanimous_defeat
from rorapp.engine import submit_action, tick
from rorapp.models import Game, Measure, Senator
from tests.helpers import create_test_motion


@pytest.mark.django_db
def test_tribune_proposal_unanimous_defeat_does_not_penalize_pm(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    senators = list(Senator.objects.filter(game=game, alive=True))
    pm_senator = next(
        s for s in senators if s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
    )
    pm_faction = pm_senator.faction
    assert pm_faction is not None
    pm_faction.add_status_item(FactionStatusItem.PROPOSED_VIA_TRIBUNE)
    pm_faction.save()

    motion = create_test_motion(game)
    for faction in game.factions.exclude(id=pm_faction.id):
        motion.faction_vote_nay(
            faction.id, {s.id: s.votes for s in senators if s.faction_id == faction.id}
        )
    motion.save(update_fields=["senator_votes", "faction_voting_states"])

    # Act
    handle_unanimous_defeat(game.id, motion)

    # Assert
    pm_senator.refresh_from_db()
    assert not pm_senator.has_status_item(Senator.StatusItem.UNANIMOUSLY_DEFEATED)


@pytest.mark.django_db
def test_pm_with_zero_influence_auto_steps_down_on_unanimous_defeat(
    senate_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_game
    senators = list(Senator.objects.filter(game=game, alive=True))
    pm_senator = next(
        s for s in senators if s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
    )
    pm_senator.influence = 0
    pm_senator.save()
    pm_faction = pm_senator.faction
    assert pm_faction is not None
    pm_faction.save()

    motion = create_test_motion(game)
    for faction in game.factions.exclude(id=pm_faction.id):
        motion.faction_vote_nay(
            faction.id, {s.id: s.votes for s in senators if s.faction_id == faction.id}
        )
    motion.save(update_fields=["senator_votes", "faction_voting_states"])

    # Act
    handle_unanimous_defeat(game.id, motion)

    # Assert
    pm_senator.refresh_from_db()
    assert not pm_senator.has_title(Senator.Title.PRESIDING_MAGISTRATE)
    assert pm_senator.has_status_item(Senator.StatusItem.STEPPED_DOWN)
    new_pm = next(
        (
            s
            for s in Senator.objects.filter(game=game)
            if s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
        ),
        None,
    )
    assert new_pm is not None
    assert new_pm.id != pm_senator.id


@pytest.mark.django_db
def test_late_step_down_keeps_censor_as_only_presiding_magistrate(
    senate_censor_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = senate_censor_game
    senators = list(Senator.objects.filter(game=game, alive=True))
    former_pm = next(
        s for s in senators if s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
    )
    other_senators = [s for s in senators if s.id != former_pm.id]
    nominee, censor, field_consul = other_senators[:3]
    nominee.add_title(Senator.Title.PRIOR_CONSUL)
    nominee.add_status_item(Senator.StatusItem.MAJOR_CORRUPT)
    censor.add_title(Senator.Title.PRIOR_CONSUL)
    field_consul.add_title(Senator.Title.FIELD_CONSUL)

    assert former_pm.faction_id is not None
    motion = create_test_motion(
        game,
        measure_type=Measure.Type.ELECT_CENSOR,
        parameters={"senator": nominee.id},
    )
    Senator.objects.bulk_update(
        [nominee, censor, field_consul], ["titles", "status_items"]
    )
    for faction in game.factions.all():
        motion.faction_vote_nay(
            faction.id, {s.id: s.votes for s in senators if s.faction_id == faction.id}
        )
    motion.save(update_fields=["senator_votes", "faction_voting_states"])
    tick(game.id, resolver)

    # Act
    submit_action(
        game.id, former_pm.faction_id, "Step down as Presiding Magistrate", {}, resolver
    )

    # Assert
    presiding_magistrates = [
        s.id
        for s in Senator.objects.filter(game=game, alive=True)
        if s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
    ]
    assert presiding_magistrates == [censor.id]
    former_pm.refresh_from_db()
    assert not former_pm.has_status_item(Senator.StatusItem.UNANIMOUSLY_DEFEATED)
    assert former_pm.has_status_item(Senator.StatusItem.STEPPED_DOWN)
