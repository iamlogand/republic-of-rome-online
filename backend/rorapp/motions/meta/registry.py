from typing import Type

from rorapp.models.sub_motion import SubMotion
from rorapp.motions import *
from rorapp.motions.meta.motion_base import MotionBase

motion_registry: dict[str, Type[MotionBase]] = {
    SubMotion.Type.ELECT_CONSULS: ElectConsulsMotion,
    SubMotion.Type.ELECT_CENSOR: ElectCensorMotion,
    SubMotion.Type.ELECT_DICTATOR: ElectDictatorMotion,
    SubMotion.Type.ELECT_GOVERNOR: ElectGovernorMotion,
    SubMotion.Type.NOMINATE_CONSUL_FOR_LIFE: NominateConsulForLifeMotion,
    SubMotion.Type.MAJOR_PROSECUTION: MajorProsecutionMotion,
    SubMotion.Type.MINOR_PROSECUTION: MinorProsecutionMotion,
    SubMotion.Type.SPECIAL_MAJOR_PROSECUTION: SpecialMajorProsecutionMotion,
    SubMotion.Type.DEPLOY_FORCES: DeployForcesMotion,
    SubMotion.Type.AWARD_CONCESSION: AwardConcessionMotion,
    SubMotion.Type.RAISE_FORCES: RaiseForcesMotion,
    SubMotion.Type.DISBAND_FORCES: DisbandForcesMotion,
    SubMotion.Type.RECALL_FORCES: RecallForcesMotion,
    SubMotion.Type.REINFORCE_PROCONSUL: ReinforceProconsulMotion,
    SubMotion.Type.REPLACE_PROCONSUL: ReplaceProconsulMotion,
    SubMotion.Type.PASS_LAND_BILL: PassLandBillMotion,
    SubMotion.Type.REPEAL_LAND_BILL: RepealLandBillMotion,
    SubMotion.Type.REJECT_RHODIAN_ALLIANCE: RejectRhodianAllianceMotion,
}
