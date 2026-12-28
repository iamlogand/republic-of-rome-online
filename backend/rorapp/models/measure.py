from django.core.validators import MinValueValidator
from django.db import models

from rorapp.models.motion import Motion


class Measure(models.Model):

    class Type(models.TextChoices):
        ELECT_CONSULS = "elect consuls", "elect consuls"
        ELECT_CENSOR = "elect censor", "elect censor"
        ELECT_DICTATOR = "elect dictator", "elect dictator"
        ELECT_GOVERNOR = "elect governor", "elect governor"
        NOMINATE_CONSUL_FOR_LIFE = (
            "nominate consul for life",
            "nominate consul for life",
        )
        MAJOR_PROSECUTION = "major prosecution", "major prosecution"
        MINOR_PROSECUTION = "minor prosecution", "minor prosecution"
        SPECIAL_MAJOR_PROSECUTION = (
            "special major prosecution",
            "special major prosecution",
        )
        DEPLOY_FORCES = "deploy forces", "deploy forces"
        AWARD_CONCESSION = "award concession", "award concession"
        RAISE_FORCES = "raise forces", "raise forces"
        DISBAND_FORCES = "disband forces", "disband forces"
        RECALL_FORCES = "recall forces", "recall forces"
        REINFORCE_PROCONSUL = "reinforce proconsul", "reinforce proconsul"
        REPLACE_PROCONSUL = "replace proconsul", "replace proconsul"
        PASS_LAND_BILL = "pass land bill", "pass land bill"
        REPEAL_LAND_BILL = "repeal land bill", "repeal land bill"
        REJECT_RHODIAN_ALLIANCE = (
            "reject Rhodian alliance",
            "reject Rhodian alliance",
        )

    motion = models.ForeignKey(
        Motion, related_name="measures", on_delete=models.CASCADE
    )
    type = models.CharField(max_length=30, choices=Type.choices)
    position = models.IntegerField(default=0, validators=[MinValueValidator(0)])
    parameters = models.JSONField(default=dict, blank=True)
    parameter_options = models.JSONField(default=dict, blank=True)
    validation_errors = models.JSONField(default=list, blank=True)
    consent_required = models.BooleanField(default=False)
    consent_requested = models.BooleanField(default=False)
    consent_granted = models.BooleanField(default=False)
    consent_senator = models.ForeignKey(
        "Senator", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="consent_measures",
    )
    consented_senator_ids = models.JSONField(default=list, blank=True)
