import pytest
from rorapp.classes.random_resolver import FakeRandomResolver
from rorapp.models import Campaign, Game, Legion, Log, Senator, War
from rorapp.engine import tick


def _setup_land_campaign(basic_game: Game, extra_matching_war: bool) -> Campaign:
    game = basic_game
    game.phase = Game.Phase.COMBAT
    game.sub_phase = Game.SubPhase.START
    game.save()

    war = War.objects.create(
        game=game,
        name="1st Gallic War",
        series_name="Gallic",
        index=0,
        land_strength=3,
        fleet_support=0,
        naval_strength=0,
        disaster_numbers=[],
        standoff_numbers=[],
        spoils=20,
        location="Cisalpine Gaul",
        status=War.Status.ACTIVE,
    )

    if extra_matching_war:
        War.objects.create(
            game=game,
            name="2nd Gallic War",
            series_name="Gallic",
            index=1,
            land_strength=3,
            fleet_support=0,
            naval_strength=0,
            disaster_numbers=[],
            standoff_numbers=[],
            spoils=20,
            location="Transalpine Gaul",
            status=War.Status.ACTIVE,
        )

    commander = Senator.objects.get(game=game, family_name="Cornelius")
    commander.add_title(Senator.Title.FIELD_CONSUL)
    commander.location = war.location
    commander.save()

    return Campaign.objects.create(game=game, war=war, commander=commander)


def _setup_naval_campaign(basic_game: Game, extra_matching_war: bool) -> Campaign:
    game = basic_game
    game.phase = Game.Phase.COMBAT
    game.sub_phase = Game.SubPhase.START
    game.save()

    war = War.objects.create(
        game=game,
        name="1st Punic War",
        series_name="Punic",
        index=0,
        land_strength=3,
        fleet_support=0,
        naval_strength=3,
        disaster_numbers=[],
        standoff_numbers=[],
        spoils=35,
        location="Sicilia",
        status=War.Status.ACTIVE,
    )

    if extra_matching_war:
        War.objects.create(
            game=game,
            name="2nd Punic War",
            series_name="Punic",
            index=1,
            land_strength=3,
            fleet_support=0,
            naval_strength=3,
            disaster_numbers=[],
            standoff_numbers=[],
            spoils=35,
            location="Africa",
            status=War.Status.ACTIVE,
        )

    commander = Senator.objects.get(game=game, family_name="Cornelius")
    commander.add_title(Senator.Title.FIELD_CONSUL)
    commander.location = war.location
    commander.save()

    return Campaign.objects.create(game=game, war=war, commander=commander)


@pytest.mark.django_db
def test_single_active_war_uses_base_land_strength(basic_game: Game):
    # Arrange
    campaign = _setup_land_campaign(basic_game, extra_matching_war=False)
    game = campaign.game
    for i in range(1, 11):
        Legion.objects.create(game=game, number=i, campaign=campaign)
    resolver = FakeRandomResolver()
    resolver.dice_rolls = [3]

    # Act
    tick(game.id, resolver)

    # Assert
    assert (
        not War.objects.filter(game=game, series_name="Gallic")
        .exclude(status=War.Status.DEFEATED)
        .exists()
    )


@pytest.mark.django_db
def test_two_matching_active_wars_double_land_strength(basic_game: Game):
    # Arrange
    campaign = _setup_land_campaign(basic_game, extra_matching_war=True)
    game = campaign.game
    for i in range(1, 11):
        Legion.objects.create(game=game, number=i, campaign=campaign)
    resolver = FakeRandomResolver()
    resolver.dice_rolls = [3]

    # Act
    tick(game.id, resolver)

    # Assert
    assert War.objects.filter(game=game, name="1st Gallic War").exists()


@pytest.mark.django_db
def test_single_active_war_uses_base_naval_strength(basic_game: Game):
    # Arrange
    campaign = _setup_naval_campaign(basic_game, extra_matching_war=False)
    game = campaign.game
    for i in range(1, 11):
        from rorapp.models.fleet import Fleet

        Fleet.objects.create(game=game, number=i, campaign=campaign)
    resolver = FakeRandomResolver()
    resolver.dice_rolls = [3]

    # Act
    tick(game.id, resolver)

    # Assert
    assert War.objects.filter(
        game=game, name="1st Punic War", naval_strength=0
    ).exists()


@pytest.mark.django_db
def test_two_matching_active_wars_double_naval_strength(basic_game: Game):
    # Arrange
    campaign = _setup_naval_campaign(basic_game, extra_matching_war=True)
    game = campaign.game
    for i in range(1, 11):
        from rorapp.models.fleet import Fleet

        Fleet.objects.create(game=game, number=i, campaign=campaign)
    resolver = FakeRandomResolver()
    resolver.dice_rolls = [3]

    # Act
    tick(game.id, resolver)

    # Assert
    assert War.objects.filter(
        game=game, name="1st Punic War", naval_strength=3
    ).exists()


def _setup_gallic_wars(basic_game: Game, statuses: list[str]) -> list[War]:
    game = basic_game
    game.phase = Game.Phase.COMBAT
    game.sub_phase = Game.SubPhase.START
    game.save()
    names = ["1st Gallic War", "2nd Gallic War", "3rd Gallic War"]
    return [
        War.objects.create(
            game=game,
            name=names[index],
            series_name="Gallic",
            index=index,
            land_strength=3,
            fleet_support=0,
            naval_strength=0,
            spoils=20,
            location="Transalpine Gaul",
            status=status,
        )
        for index, status in enumerate(statuses)
    ]


def _send_army(war: War, family_name: str, title: Senator.Title) -> Campaign:
    commander = Senator.objects.get(game=war.game, family_name=family_name)
    commander.add_title(title)
    commander.location = war.location
    commander.save()
    campaign = Campaign.objects.create(game=war.game, war=war, commander=commander)
    first_number = Legion.objects.filter(game=war.game).count() + 1
    for number in range(first_number, first_number + 5):
        Legion.objects.create(game=war.game, number=number, campaign=campaign)
    return campaign


@pytest.mark.django_db
def test_army_on_later_war_does_not_fight_while_earlier_war_has_no_commander(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    first, second = _setup_gallic_wars(game, [War.Status.ACTIVE] * 2)
    campaign = _send_army(second, "Cornelius", Senator.Title.FIELD_CONSUL)

    # Act
    tick(game.id, resolver)

    # Assert
    for war in (first, second):
        war.refresh_from_db()
        assert war.status == War.Status.ACTIVE
        assert war.unprosecuted
    campaign.refresh_from_db()
    commander = campaign.commander
    assert commander is not None
    assert commander.location == second.location
    assert commander.has_title(Senator.Title.PROCONSUL)
    assert campaign.legions.filter(destroyed=False).count() == 5
    logs = list(Log.objects.filter(game=game).values_list("text", flat=True))
    assert (
        "Cornelius could not attack the 2nd Gallic War because Rome did not prosecute the 1st Gallic War."
        in logs
    )
    assert (
        "Rome has allowed the 1st Gallic War and the 2nd Gallic War to be unprosecuted."
        in logs
    )


@pytest.mark.django_db
@pytest.mark.parametrize("first_roll", [3, 18])
def test_army_on_later_war_fights_after_the_battle_for_the_earlier_war(
    basic_game: Game, resolver: FakeRandomResolver, first_roll: int
):
    # Arrange
    game = basic_game
    first, second = _setup_gallic_wars(game, [War.Status.ACTIVE] * 2)
    _send_army(first, "Cornelius", Senator.Title.FIELD_CONSUL)
    _send_army(second, "Julius", Senator.Title.ROME_CONSUL)
    resolver.dice_rolls = [first_roll, 18]

    # Act
    tick(game.id, resolver)

    # Assert
    first.refresh_from_db()
    second.refresh_from_db()
    assert (first.status == War.Status.DEFEATED) == (first_roll == 18)
    assert second.status == War.Status.DEFEATED


@pytest.mark.django_db
def test_any_earlier_war_without_a_commander_holds_back_the_latest(
    basic_game: Game, resolver: FakeRandomResolver
):
    # Arrange
    game = basic_game
    first, _, third = _setup_gallic_wars(game, [War.Status.ACTIVE] * 3)
    _send_army(first, "Cornelius", Senator.Title.FIELD_CONSUL)
    _send_army(third, "Julius", Senator.Title.ROME_CONSUL)
    resolver.dice_rolls = [18]

    # Act
    tick(game.id, resolver)

    # Assert
    first.refresh_from_db()
    third.refresh_from_db()
    assert first.status == War.Status.DEFEATED
    assert third.status == War.Status.ACTIVE
    assert Log.objects.filter(
        game=game,
        text="Julius could not attack the 3rd Gallic War because Rome did not prosecute the 2nd Gallic War.",
    ).exists()


@pytest.mark.django_db
@pytest.mark.parametrize(
    "earlier_status",
    [War.Status.INACTIVE, War.Status.IMMINENT, War.Status.DEFEATED],
)
def test_earlier_war_that_is_not_active_does_not_hold_back_the_later(
    basic_game: Game, resolver: FakeRandomResolver, earlier_status: str
):
    # Arrange
    game = basic_game
    _, second = _setup_gallic_wars(game, [earlier_status, War.Status.ACTIVE])
    _send_army(second, "Cornelius", Senator.Title.FIELD_CONSUL)
    resolver.dice_rolls = [18]

    # Act
    tick(game.id, resolver)

    # Assert
    second.refresh_from_db()
    assert second.status == War.Status.DEFEATED
