from rorapp.models import Measure

_GOVERN = (
    "must consent to govern again",
    "{name} agreed to govern again.",
    "{name} refused to govern again.",
)
_LAND_BILL = (
    "must consent to sponsor the Land Bill",
    "{name} agreed to sponsor the Land Bill.",
    "{name} declined to sponsor the Land Bill.",
)
_PROSECUTOR = (
    "must consent to serve as Prosecutor",
    "{name} accepted the role of Prosecutor.",
    "{name} refused the role of Prosecutor.",
)
_RISKY_COMMAND = (
    "must consent to the risky command",
    "{name} accepted the risky command.",
    "{name} refused the risky command.",
)

_CONSENT_PHRASES: dict[str, tuple[str, str, str]] = {
    Measure.Type.ELECT_GOVERNOR: _GOVERN,
    Measure.Type.PASS_LAND_BILL: _LAND_BILL,
    Measure.Type.MAJOR_PROSECUTION: _PROSECUTOR,
    Measure.Type.MINOR_PROSECUTION: _PROSECUTOR,
    Measure.Type.SPECIAL_MAJOR_PROSECUTION: _PROSECUTOR,
    Measure.Type.DEPLOY_FORCES: _RISKY_COMMAND,
    Measure.Type.RECALL_FORCES: _RISKY_COMMAND,
    Measure.Type.REINFORCE_PROCONSUL: _RISKY_COMMAND,
    Measure.Type.REPLACE_PROCONSUL: _RISKY_COMMAND,
}

_DEFAULT_PHRASES = (
    "has been asked to consent",
    "{name} consented.",
    "{name} refused consent.",
)


def consent_request_text(name: str, measure_type: str) -> str:
    phrase = _CONSENT_PHRASES.get(measure_type, _DEFAULT_PHRASES)[0]
    return f"{name} {phrase}."


def consent_accept_text(name: str, measure_type: str) -> str:
    phrase = _CONSENT_PHRASES.get(measure_type, _DEFAULT_PHRASES)[1]
    return phrase.format(name=name)


def consent_refuse_text(name: str, measure_type: str) -> str:
    phrase = _CONSENT_PHRASES.get(measure_type, _DEFAULT_PHRASES)[2]
    return phrase.format(name=name)
