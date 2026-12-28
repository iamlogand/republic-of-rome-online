from rorapp.helpers.hot.text import pluralize, possessive
from rorapp.models import Game, Log, Motion, Senator


def prepare_prosecution_for_voting(
    game: Game, motion: Motion, parameters: dict
) -> None:
    """Shared setup for major and minor prosecution measures before voting.

    Sets ACCUSED status on the accused senator, adds senator roles to
    the motion, and sets the accused's influence as nay vote modifier.
    """
    senators = list(Senator.objects.filter(game=game, alive=True))
    accused_id = parameters.get("accused")
    prosecutor_id = parameters.get("prosecutor")

    accused = next((s for s in senators if s.id == accused_id), None)
    prosecutor = next((s for s in senators if s.id == prosecutor_id), None)
    if not accused or not prosecutor:
        return

    accused.add_status_item(Senator.StatusItem.ACCUSED)
    accused.save()

    motion.add_senator_role(accused.id, Motion.SenatorRole.ACCUSED)
    motion.add_senator_role(prosecutor.id, Motion.SenatorRole.PROSECUTOR)
    motion.save(update_fields=["senator_roles"])

    motion.vote_modifiers["accused_influence_nay"] = accused.influence
    motion.save(update_fields=["vote_modifiers"])

    if accused.influence > 0:
        Log.create_object(
            game.id,
            f"{possessive(accused.display_name)} influence adds "
            f"{pluralize(accused.influence, 'vote')} against the conviction.",
        )
