from rorapp.motions.meta.motion_base import MotionBase, ParameterSchema


class AwardConcessionMotion(MotionBase):

    class parameter_schema(ParameterSchema):
        concession: str | None = None
        senator: int | None = None
