from rorapp.helpers.cold.unanimous_defeat import do_step_down
from rorapp.models import Log, Senator


def step_down_by_choice(game_id: int, senator_id: int) -> None:
    senators = list(Senator.objects.filter(game=game_id))
    senator = next(s for s in senators if s.id == senator_id)

    Log.create_object(
        game_id,
        f"{senator.display_name} decided to step down as Presiding Magistrate.",
    )

    do_step_down(game_id, senator, senators)
