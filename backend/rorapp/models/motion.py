from django.db import models
from django.utils.timezone import now

from rorapp.models.faction import Faction
from rorapp.models.game import Game


class Motion(models.Model):

    class Status(models.TextChoices):
        BUILDING = "building", "building"
        VOTING = "voting", "voting"
        PASSED = "passed", "passed"
        REJECTED = "rejected", "rejected"
        VETOED = "vetoed", "vetoed"
        UNANIMOUSLY_DEFEATED = "unanimously defeated", "unanimously defeated"
        SUSPENDED = "suspended", "suspended"
        INVALIDATED = "invalidated", "invalidated"
        ACCUSED_FREED = "accused freed", "accused freed"
        ACCUSED_KILLED = "accused killed", "accused killed"

    class GroupType(models.TextChoices):
        NONE = "none", "none"
        CONCESSIONS = "concessions", "concessions"
        RECRUITMENT = "recruitment", "recruitment"
        DEPLOYMENT = "deployment", "deployment"

    game = models.ForeignKey(Game, related_name="motions", on_delete=models.CASCADE)
    status = models.CharField(max_length=25, choices=Status.choices)
    group_type = models.CharField(
        max_length=20, choices=GroupType.choices, blank=True, null=True
    )
    faction = models.ForeignKey(
        Faction, related_name="motions", on_delete=models.CASCADE
    )
    created_on = models.DateTimeField(default=now)
