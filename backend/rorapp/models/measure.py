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
    consents = models.JSONField(default=dict, blank=True)

    class ConsentStatus(models.TextChoices):
        REQUESTED = "requested"
        GRANTED = "granted"

    def outstanding_consents(self, required: tuple[int, ...]) -> list[int]:
        return [
            sid for sid in required
            if self.consents.get(str(sid)) != self.ConsentStatus.GRANTED
        ]

    def is_consent_requested(self, senator_id: int) -> bool:
        return self.consents.get(str(senator_id)) == self.ConsentStatus.REQUESTED

    def request_consent(self, senator_id: int) -> None:
        if str(senator_id) in self.consents:
            raise ValueError("Consent already requested or granted")
        self.consents[str(senator_id)] = self.ConsentStatus.REQUESTED

    def grant_consent(self, senator_id: int) -> None:
        if not self.is_consent_requested(senator_id):
            raise ValueError("No pending consent request")
        self.consents[str(senator_id)] = self.ConsentStatus.GRANTED

    def refuse_consent(self, senator_id: int) -> None:
        if not self.is_consent_requested(senator_id):
            raise ValueError("No pending consent request")
        del self.consents[str(senator_id)]

    def retain_consents(self, required: tuple[int, ...]) -> None:
        self.consents = {
            str(sid): self.consents[str(sid)] for sid in required
            if str(sid) in self.consents
        }
