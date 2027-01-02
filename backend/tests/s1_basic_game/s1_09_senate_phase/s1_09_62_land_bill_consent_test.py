import pytest
from rest_framework.test import APIRequestFactory, force_authenticate

from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import (
    rebuild_motion_measures,
    run_measure_pipeline,
    submit_action,
    submit_motion_for_voting,
    tick,
)
from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.helpers.hot.active_motion import has_pm_submittable_motion
from rorapp.helpers.hot.consent import requestable
from rorapp.measures.pass_land_bill import PassLandBillMeasure
from rorapp.models import AvailableAction, Faction, Game, Measure, Motion, Senator
from rorapp.serializers.measure import MeasureSerializer
from rorapp.views.submit_action import SubmitActionViewSet


def _get_pm_faction(game: Game) -> Faction:
    return next(
        f
        for f in Faction.objects.filter(game=game)
        if any(
            s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
            for s in f.senators.all()
        )
    )


def _senators_from_different_factions(game: Game) -> tuple:
    """Return (sponsor, cosponsor, pm_faction) where sponsor is in the PM's faction
    and cosponsor is in a different faction."""
    pm_faction = _get_pm_faction(game)
    sponsor = Senator.objects.filter(
        game=game, alive=True, faction=pm_faction, location="Rome"
    ).exclude(
        titles__contains=Senator.Title.PRESIDING_MAGISTRATE.value
    ).first()
    if sponsor is None:
        sponsor = Senator.objects.filter(
            game=game, alive=True, faction=pm_faction, location="Rome"
        ).first()
    assert sponsor is not None

    cosponsor = (
        Senator.objects.filter(game=game, alive=True, location="Rome")
        .exclude(faction=pm_faction)
        .first()
    )
    assert cosponsor is not None
    return sponsor, cosponsor, pm_faction


def _create_land_bill_motion(game: Game, sponsor, cosponsor, pm_faction) -> Motion:
    """Create a BUILDING motion with a land bill measure and run the pipeline."""
    motion = Motion.objects.create(
        game=game,
        status=Motion.Status.BUILDING,
        turn=game.turn,
        owner=pm_faction,
    )
    Measure.objects.create(
        motion=motion,
        type=Measure.Type.PASS_LAND_BILL,
        parameters={
            "bill_type": "II",
            "sponsor": sponsor.id,
            "cosponsor": cosponsor.id,
        },
    )
    run_measure_pipeline(motion)
    return motion


@pytest.mark.django_db
def test_out_of_faction_cosponsor_requires_consent(senate_game: Game):
    """When the cosponsor is outside the PM's faction, the measure should
    require consent and point at the cosponsor."""
    sponsor, cosponsor, pm_faction = _senators_from_different_factions(senate_game)

    motion = _create_land_bill_motion(senate_game, sponsor, cosponsor, pm_faction)

    measure = Measure.objects.get(motion=motion)
    assert GameStateSnapshot(motion.game_id).consent_requirements[measure.id] == (cosponsor.id,)


@pytest.mark.django_db
def test_both_in_faction_senators_need_no_consent(senate_game: Game):
    """When both sponsor and cosponsor are in the PM's faction, no consent is needed."""
    pm_faction = _get_pm_faction(senate_game)
    same_faction_senators = list(
        Senator.objects.filter(
            game=senate_game, alive=True, faction=pm_faction, location="Rome"
        )[:2]
    )
    assert len(same_faction_senators) >= 2
    sponsor, cosponsor = same_faction_senators[0], same_faction_senators[1]

    motion = _create_land_bill_motion(senate_game, sponsor, cosponsor, pm_faction)

    measure = Measure.objects.get(motion=motion)
    assert not GameStateSnapshot(motion.game_id).consent_requirements[measure.id]


@pytest.mark.django_db
def test_both_out_of_faction_senators_require_consent(senate_game: Game):
    """When both sponsor and cosponsor are outside the PM's faction, consent is required."""
    pm_faction = _get_pm_faction(senate_game)
    other_senators = list(
        Senator.objects.filter(game=senate_game, alive=True, location="Rome")
        .exclude(faction=pm_faction)
        .order_by("id")[:2]
    )
    assert len(other_senators) >= 2
    sponsor, cosponsor = other_senators[0], other_senators[1]

    motion = _create_land_bill_motion(senate_game, sponsor, cosponsor, pm_faction)

    measure = Measure.objects.get(motion=motion)
    assert GameStateSnapshot(motion.game_id).consent_requirements[measure.id]


@pytest.mark.django_db
def test_submit_motion_blocked_when_consent_not_granted(senate_game: Game):
    """submit_motion_for_voting rejects a motion whose measure still needs consent."""
    sponsor, cosponsor, pm_faction = _senators_from_different_factions(senate_game)

    motion = _create_land_bill_motion(senate_game, sponsor, cosponsor, pm_faction)
    measure = Measure.objects.get(motion=motion)
    assert GameStateSnapshot(motion.game_id).consent_requirements[measure.id]
    assert measure.consents == {}

    success, error = submit_motion_for_voting(senate_game.id, motion, pm_faction)
    assert success is False
    assert "consent" in error.lower()


@pytest.mark.django_db
def test_consent_requested_resets_on_refusal(senate_game: Game):
    """When consent is refused, consent_requested resets to False so it can be re-requested."""
    sponsor, cosponsor, pm_faction = _senators_from_different_factions(senate_game)

    motion = _create_land_bill_motion(senate_game, sponsor, cosponsor, pm_faction)
    measure = Measure.objects.get(motion=motion)
    assert GameStateSnapshot(motion.game_id).consent_requirements[measure.id] == (cosponsor.id,)

    # Simulate that consent has been requested
    measure.request_consent(cosponsor.id)
    measure.save(update_fields=["consents"])

    # Refuse consent as the cosponsor's faction
    assert cosponsor.faction is not None
    resolver = FakeRandomResolver()
    result = submit_action(
        senate_game.id,
        cosponsor.faction.id,
        "Refuse consent",
        {},
        resolver,
    )

    assert result.success
    measure.refresh_from_db()
    assert measure.consents == {}


@pytest.mark.django_db
def test_describe_land_bill(senate_game: Game):
    """get_description returns a human-readable string with sponsor/cosponsor names."""
    sponsor, cosponsor, pm_faction = _senators_from_different_factions(senate_game)

    motion = _create_land_bill_motion(senate_game, sponsor, cosponsor, pm_faction)
    measure = Measure.objects.get(motion=motion)
    description = PassLandBillMeasure.get_description(
        senate_game.id, dict(measure.parameters)
    )

    assert description.startswith("Pass Type II Land Bill")
    assert sponsor.display_name in description
    assert cosponsor.display_name in description


@pytest.mark.django_db
def test_two_external_sponsors_must_each_consent(senate_game, django_assert_num_queries):
    game = senate_game
    owner = _get_pm_faction(game)
    first, second = [
        faction.senators.first() for faction in game.factions.exclude(id=owner.id)
    ]
    motion = _create_land_bill_motion(game, first, second, owner)
    measure = motion.measures.get()
    draft = [{"type": measure.type, "parameters": measure.parameters}]
    resolver = FakeRandomResolver()

    def request(senator):
        return submit_action(
            game.id, owner.id, "Request consent", {"Senator": senator.id}, resolver
        ).success

    def respond(senator, action):
        return submit_action(game.id, senator.faction_id, action, {}, resolver).success

    def serialized():
        return MeasureSerializer.for_game(motion.measures.all(), [motion], game.id).data[0]

    snapshot = GameStateSnapshot(game.id)
    with django_assert_num_queries(0):
        assert set(requestable(snapshot, owner.id)) == {first.id, second.id}
        assert not has_pm_submittable_motion(snapshot, owner.id)

    # Ask the second sponsor first. Only their faction can respond.
    assert request(second)
    assert not request(first)
    assert not respond(first, "Accept consent")
    assert serialized()["consent_senator"] == second.id
    assert rebuild_motion_measures(game.id, motion.id, draft, owner) is None
    assert respond(second, "Accept consent")
    assert motion.measures.get().consents == {str(second.id): "granted"}
    assert not serialized()["consent_granted"]
    assert not submit_motion_for_voting(game.id, motion, owner)[0]
    assert not request(second)

    assert request(first)
    assert respond(first, "Refuse consent")
    assert rebuild_motion_measures(game.id, motion.id, draft, owner)
    assert motion.measures.get().consents == {str(second.id): "granted"}
    assert not has_pm_submittable_motion(GameStateSnapshot(game.id), owner.id)
    assert request(first)
    assert respond(first, "Accept consent")
    assert serialized()["consent_granted"]
    assert has_pm_submittable_motion(GameStateSnapshot(game.id), owner.id)
    assert submit_motion_for_voting(game.id, motion, owner)[0]


@pytest.mark.django_db
def test_editing_land_bill_discards_grant(senate_game):
    sponsor, cosponsor, owner = _senators_from_different_factions(senate_game)
    motion = _create_land_bill_motion(senate_game, sponsor, cosponsor, owner)
    measure = motion.measures.get()
    measure.request_consent(cosponsor.id)
    measure.grant_consent(cosponsor.id)
    measure.save(update_fields=["consents"])
    draft = [{"type": measure.type, "parameters": {**measure.parameters, "bill_type": "I"}}]
    assert rebuild_motion_measures(senate_game.id, motion.id, draft, owner)
    assert motion.measures.get().consents == {}
    assert cosponsor.id in requestable(GameStateSnapshot(senate_game.id), owner.id)


@pytest.mark.django_db
def test_request_consent_accepts_browser_select_value(senate_game):
    sponsor, cosponsor, owner = _senators_from_different_factions(senate_game)
    motion = _create_land_bill_motion(senate_game, sponsor, cosponsor, owner)
    tick(senate_game.id)
    action = AvailableAction.objects.get(faction=owner, base_name="Request consent")
    option = action.field_descriptors[0]["options"][0]
    assert option["value"] == cosponsor.id

    # Native select elements send the selected option as a string.
    request = APIRequestFactory().post(
        f"/api/games/{senate_game.id}/submit-action/{action.id}",
        {"Senator": str(option["value"])},
        format="json",
    )
    force_authenticate(request, user=owner.player)
    view = SubmitActionViewSet.as_view({"post": "submit_action"})
    response = view(request, game_id=senate_game.id, action_id=action.id)

    assert response.status_code == 200, response.data
    assert motion.measures.get().is_consent_requested(cosponsor.id)
