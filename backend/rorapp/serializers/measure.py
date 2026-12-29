from rest_framework import serializers

from rorapp.game_state.game_state_snapshot import GameStateSnapshot
from rorapp.models import Measure, Motion


class MeasureSerializer(serializers.ModelSerializer):
    class Meta:
        model = Measure
        fields = [
            "id",
            "motion",
            "type",
            "position",
            "parameters",
            "parameter_options",
            "validation_errors",
        ]

    @classmethod
    def for_game(cls, measures, motions, game_id):
        requirements = {}
        draft_ids = {m.id for m in motions if m.status == Motion.Status.BUILDING}
        if draft_ids and any(m.motion_id in draft_ids for m in measures):
            requirements = GameStateSnapshot(game_id).consent_requirements
        return cls(measures, many=True, context={"requirements": requirements})

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if "requirements" not in self.context:
            self.context["requirements"] = GameStateSnapshot(
                instance.motion.game_id
            ).consent_requirements
        required = self.context["requirements"].get(instance.id, ())
        outstanding = instance.outstanding_consents(required)
        requested = next(
            (sid for sid in outstanding if instance.is_consent_requested(sid)), None
        )
        data.update(
            consent_required=bool(required),
            consent_requested=requested is not None,
            consent_granted=bool(required) and not outstanding,
            consent_senator=requested or next(iter(outstanding), None),
        )
        return data
