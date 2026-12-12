from pydantic import BaseModel, ConfigDict


class ParameterSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class MotionBase:
    parameter_schema: type[ParameterSchema] = ParameterSchema

    @classmethod
    def validate_parameters(cls, parameters: dict) -> None:
        cls.parameter_schema.model_validate(parameters)
