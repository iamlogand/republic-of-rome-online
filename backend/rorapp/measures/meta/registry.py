from typing import Type

from rorapp.models.measure import Measure
from rorapp.measures import *
from rorapp.measures.meta.measure_base import MeasureBase

measure_registry: dict[str, Type[MeasureBase]] = {
    Measure.Type.ELECT_CONSULS: ElectConsulsMeasure,
    Measure.Type.ELECT_CENSOR: ElectCensorMeasure,
    Measure.Type.ELECT_DICTATOR: ElectDictatorMeasure,
    Measure.Type.ELECT_GOVERNOR: ElectGovernorMeasure,
    Measure.Type.NOMINATE_CONSUL_FOR_LIFE: NominateConsulForLifeMeasure,
    Measure.Type.MAJOR_PROSECUTION: MajorProsecutionMeasure,
    Measure.Type.MINOR_PROSECUTION: MinorProsecutionMeasure,
    Measure.Type.SPECIAL_MAJOR_PROSECUTION: SpecialMajorProsecutionMeasure,
    Measure.Type.DEPLOY_FORCES: DeployForcesMeasure,
    Measure.Type.AWARD_CONCESSION: AwardConcessionMeasure,
    Measure.Type.RAISE_FORCES: RaiseForcesMeasure,
    Measure.Type.DISBAND_FORCES: DisbandForcesMeasure,
    Measure.Type.RECALL_FORCES: RecallForcesMeasure,
    Measure.Type.REINFORCE_PROCONSUL: ReinforceProconsulMeasure,
    Measure.Type.REPLACE_PROCONSUL: ReplaceProconsulMeasure,
    Measure.Type.PASS_LAND_BILL: PassLandBillMeasure,
    Measure.Type.REPEAL_LAND_BILL: RepealLandBillMeasure,
    Measure.Type.REJECT_RHODIAN_ALLIANCE: RejectRhodianAllianceMeasure,
}
