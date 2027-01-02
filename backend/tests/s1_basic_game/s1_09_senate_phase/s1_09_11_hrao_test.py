import pytest
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.engine import tick
from rorapp.helpers.cold.hrao import set_hrao
from rorapp.helpers.cold.kill_senator import CauseOfDeath, kill_senator
from rorapp.models import Game, Senator


# The order of officials given in 1.09.11, most senior first. A senator holding
# no office at all comes last, ranked only by influence.
HRAO_ORDER = [
    Senator.Title.DICTATOR,
    Senator.Title.ROME_CONSUL,
    Senator.Title.FIELD_CONSUL,
    Senator.Title.CENSOR,
    Senator.Title.MASTER_OF_HORSE,
    None,
]


@pytest.mark.django_db
@pytest.mark.parametrize(
    "senior_title, junior_title", list(zip(HRAO_ORDER, HRAO_ORDER[1:]))
)
def test_hrao_follows_the_order_of_offices(
    basic_game: Game,
    resolver: FakeRandomResolver,
    senior_title: Senator.Title,
    junior_title: Senator.Title | None,
):
    # Arrange
    game = basic_game
    game.phase = Game.Phase.MORTALITY
    game.sub_phase = Game.SubPhase.START
    game.save()

    senior = Senator.objects.get(game=game, family_name="Aurelius")
    senior.add_title(senior_title)
    senior.save()

    junior = Senator.objects.get(game=game, family_name="Junius")
    if junior_title:
        junior.add_title(junior_title)
    junior.influence = 20
    junior.save()

    # A sacrificial HRAO whose death triggers set_hrao
    victim = Senator.objects.get(game=game, family_name="Fabius")
    victim.add_title(Senator.Title.HRAO)
    victim.save()
    resolver.mortality_chits = [[victim.code]]

    # Act
    tick(game.id, resolver)

    # Assert
    senior.refresh_from_db()
    assert senior.has_title(Senator.Title.HRAO)


@pytest.mark.django_db
@pytest.mark.parametrize(
    "was_hrao, was_pm, announcement",
    [
        (True, True, "Cornelius of Faction 1 became HRAO and Presiding Magistrate."),
        (True, False, "Cornelius of Faction 1 became HRAO."),
        (False, True, "Cornelius became the new Presiding Magistrate."),
    ],
)
def test_assassination_announces_only_titles_gained(
    basic_game: Game, was_hrao: bool, was_pm: bool, announcement: str
):
    game = basic_game
    game.phase = Game.Phase.SENATE
    game.save()
    victim = game.senators.get(family_name="Fabius")
    successor = game.senators.get(family_name="Cornelius")
    other = game.senators.get(family_name="Valerius")
    successor.add_title(Senator.Title.ROME_CONSUL)
    hrao = victim if was_hrao else successor
    pm = victim if was_pm else other
    hrao.add_title(Senator.Title.HRAO)
    pm.add_title(Senator.Title.PRESIDING_MAGISTRATE)
    for senator in (victim, successor, other):
        senator.save()

    kill_senator(victim, CauseOfDeath.ASSASSINATION)

    assert game.senators.get(titles__contains=[Senator.Title.HRAO.value]) == successor
    assert game.senators.get(titles__contains=[Senator.Title.PRESIDING_MAGISTRATE.value]) == (
        successor if was_pm else other
    )
    assert list(game.logs.order_by("id").values_list("text", flat=True)) == [
        "Fabius of Faction 1 was assassinated.",
        announcement,
    ]


@pytest.mark.django_db
def test_unchanged_hrao_and_presiding_magistrate_are_not_announced(basic_game: Game):
    senator = basic_game.senators.get(family_name="Cornelius")
    senator.add_title(Senator.Title.ROME_CONSUL)
    senator.add_title(Senator.Title.HRAO)
    senator.add_title(Senator.Title.PRESIDING_MAGISTRATE)
    senator.save()

    set_hrao(basic_game.id, transfer_presiding_magistrate=True)

    assert not basic_game.logs.exists()
