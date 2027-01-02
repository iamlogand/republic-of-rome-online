from rorapp.helpers.hot.text import pluralize, possessive
from rorapp.models import Game, Log, Motion, Senator


def prepare_prosecution_for_voting(
    game: Game, motion: Motion, parameters: dict
) -> None:
    """Shared setup for major and minor prosecution measures before voting.

    Record both roles and the accused's influence on the motion.
    """
    senators = list(Senator.objects.filter(game=game, alive=True))
    accused_id = parameters.get("accused")
    prosecutor_id = parameters.get("prosecutor")

    accused = next((s for s in senators if s.id == accused_id), None)
    prosecutor = next((s for s in senators if s.id == prosecutor_id), None)
    if not accused or not prosecutor:
        return

    motion.add_senator_role(accused.id, Motion.SenatorRole.ACCUSED)
    motion.add_senator_role(prosecutor.id, Motion.SenatorRole.PROSECUTOR)
    motion.vote_modifiers["accused_influence_nay"] = accused.influence
    motion.save(update_fields=["senator_roles", "vote_modifiers"])

    if accused.influence > 0:
        Log.create_object(
            game.id,
            f"{possessive(accused.display_name)} Influence adds "
            f"{pluralize(accused.influence, 'Vote')} against the conviction.",
        )
