import roman
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator

from rorapp.models.campaign import Campaign
from rorapp.models.game import Game


class Fleet(models.Model):
    game = models.ForeignKey(Game, related_name="fleets", on_delete=models.CASCADE)
    number = models.IntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(25)]
    )
    campaign = models.ForeignKey(
        Campaign,
        related_name="fleets",
        blank=True,
        null=True,
        on_delete=models.SET_NULL,
    )

    # Senate phase states
    recently_raised = models.BooleanField(default=True)

    destroyed = models.BooleanField(default=False)

    @property
    def name(self):
        return roman.toRoman(self.number)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["game", "number"],
                condition=models.Q(destroyed=False),
                name="unique_fleet_game_number",
            )
        ]
