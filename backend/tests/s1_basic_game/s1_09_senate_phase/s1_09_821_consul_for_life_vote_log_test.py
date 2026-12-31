import pytest

from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import execute_action
from rorapp.models import Game, Log, Measure, Motion, Senator
from tests.helpers import create_test_motion


def _make_candidate(game: Game) -> Senator:
    candidate = next(
        s
        for s in Senator.objects.filter(game=game, alive=True)
        if not s.has_title(Senator.Title.PRESIDING_MAGISTRATE)
    )
    candidate.influence = 21
    candidate.save()
    return candidate


@pytest.mark.django_db
def test_nominee_influence_is_merged_into_advanced_vote_log(
    senate_game: Game, resolver: FakeRandomResolver
):
    game = senate_game
    candidate = _make_candidate(game)
    faction = candidate.faction
    assert faction is not None
    motion = create_test_motion(
        game,
        measure_type=Measure.Type.NOMINATE_CONSUL_FOR_LIFE,
        parameters={"candidate": candidate.id},
    )
    motion.add_senator_role(candidate.id, Motion.SenatorRole.NAMED_IN_PROPOSAL)
    motion.call_faction_to_vote(faction.id)
    motion.save(update_fields=["senator_roles", "faction_voting_states"])
    faction_senators = list(Senator.objects.filter(game=game, faction=faction))
    selection = {
        "senator_votes": {
            str(s.id): {
                "decision": "nay" if s.id == candidate.id else "abstain",
                "bought_votes": 0,
            }
            for s in faction_senators
        }
    }

    execute_action(game.id, faction.id, "Advanced vote", selection, resolver)

    bonus_logs = [
        log.text
        for log in Log.objects.filter(game=game)
        if "Consul for Life nominee" in log.text
    ]
    assert len(bonus_logs) == 1
    assert f"Senators in {faction.display_name} split their vote." in bonus_logs[0]
    assert (
        f"{candidate.display_name} added {candidate.influence} Votes to his own total "
        "from his Influence as the Consul for Life nominee."
        in bonus_logs[0]
    )
