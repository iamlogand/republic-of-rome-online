from rorapp.motions.meta.motion_base import MotionBase, ParameterSchema


class RepealLandBillMotion(MotionBase):

    class parameter_schema(ParameterSchema):
        bill_type: str | None = None
        sponsor: int | None = None
