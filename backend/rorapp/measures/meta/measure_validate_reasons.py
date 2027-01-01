# Elect consuls

FIRST_CONSUL_REQUIRED = "First Consul is required"
INVALID_FIRST_CONSUL = "Invalid first Consul selected"
SECOND_CONSUL_REQUIRED = "Second Consul is required"
INVALID_SECOND_CONSUL = "Invalid second Consul selected"
CONSULS_MUST_DIFFER = "Both Consuls must be different senators"

# Elect censor

CENSOR_CANDIDATE_REQUIRED = "Censor candidate is required"
INVALID_CENSOR_CANDIDATE = "Invalid Censor candidate selected"

# Elect dictator

DICTATOR_CANDIDATE_REQUIRED = "Dictator candidate is required"
INVALID_DICTATOR_CANDIDATE = "Invalid Dictator candidate selected"

# Elect governor

PROVINCE_REQUIRED = "Province is required"
INVALID_PROVINCE = "Invalid province selected"
INVALID_GOVERNOR_CANDIDATE = "Invalid Governor candidate selected"
SENATOR_NOT_ELIGIBLE_FOR_PROVINCE = (
    "Senator is not an eligible candidate for this province"
)


def governor_candidate_required(province_name: str) -> str:
    return f"Governor candidate is required for {province_name}"


# Award concession

CONCESSION_REQUIRED = "Concession is required"
INVALID_CONCESSION = "Invalid Concession selected"
SENATOR_REQUIRED = "Senator is required"
INVALID_SENATOR = "Invalid senator selected"

# Prosecution (shared)

ACCUSED_REQUIRED = "Accused senator is required"
INVALID_ACCUSED = "Invalid accused senator selected"
PROSECUTOR_REQUIRED = "Prosecutor is required"
INVALID_PROSECUTOR = "Invalid Prosecutor selected"

# Major prosecution

ACCUSED_CANNOT_SELF_PROSECUTE = "The accused cannot serve as their own Prosecutor"

# Minor prosecution

PROSECUTION_REASON_REQUIRED = "Prosecution reason is required"
INVALID_PROSECUTION_REASON = "Selected reason is not valid for the accused senator"
ACCUSED_PROSECUTOR_MUST_DIFFER = "Accused and Prosecutor must be different senators"

# Pass land bill

LAND_BILL_TYPE_REQUIRED = "Land Bill type is required"
INVALID_LAND_BILL_TYPE = "Invalid Land Bill type selected"
SPONSOR_REQUIRED = "Sponsor is required"
INVALID_SPONSOR = "Invalid sponsor selected"
COSPONSOR_REQUIRED = "Co-sponsor is required"
INVALID_COSPONSOR = "Invalid Co-sponsor selected"
SPONSOR_COSPONSOR_MUST_DIFFER = "Sponsor and Co-sponsor must be different senators"

# Repeal land bill


def sponsor_needs_popularity(min_pop: int, bill_type: str) -> str:
    return f"Sponsor requires at least {min_pop} Popularity to repeal a Type {bill_type} Land Bill"


# Consul for Life

CONSUL_FOR_LIFE_CANDIDATE_REQUIRED = "Consul for Life candidate is required"
INVALID_CANDIDATE = "Invalid candidate selected"

# Deploy forces

COMMANDER_REQUIRED = "Commander is required"
INVALID_COMMANDER = "Invalid commander selected"
TARGET_WAR_REQUIRED = "Target war is required"
INVALID_WAR = "Invalid war selected"
AT_LEAST_ONE_FORCE_REQUIRED = "At least one Legion or Fleet must be selected"


def legion_not_available(legion_id: int, action: str) -> str:
    return f"Legion {legion_id} is not available for {action}"


def fleet_not_available(fleet_id: int, action: str) -> str:
    return f"Fleet {fleet_id} is not available for {action}"


# Raise forces

AT_LEAST_ONE_FORCE_TO_RAISE = "At least one Legion or Fleet must be raised"
LEGION_COUNT_NEGATIVE = "Legion count cannot be negative"
FLEET_COUNT_NEGATIVE = "Fleet count cannot be negative"
NOT_ENOUGH_LEGIONS = "Not enough Legion numbers available"
NOT_ENOUGH_FLEETS = "Not enough Fleet numbers available"
STATE_CANNOT_AFFORD = "The State cannot afford to recruit this many forces"

# Recall forces

CAMPAIGN_REQUIRED = "Campaign is required"
INVALID_CAMPAIGN = "Invalid Campaign selected"
AT_LEAST_SOME_FORCES_OR_COMMANDER = (
    "At least some forces or the commander must be recalled"
)
ALL_LEGIONS_MUST_BE_RECALLED = (
    "All Legions must be recalled when recalling the commander"
)
ALL_FLEETS_MUST_BE_RECALLED = "All Fleets must be recalled when recalling the commander"


def legion_not_in_campaign(legion_id: int) -> str:
    return f"Legion {legion_id} is not in the selected Campaign"


def fleet_not_in_campaign(fleet_id: int) -> str:
    return f"Fleet {fleet_id} is not in the selected Campaign"


# Reinforce proconsul


def legion_not_available_for_reinforcement(legion_id: int) -> str:
    return f"Legion {legion_id} is not available for reinforcement"


def fleet_not_available_for_reinforcement(fleet_id: int) -> str:
    return f"Fleet {fleet_id} is not available for reinforcement"


# Replace proconsul

REPLACEMENT_COMMANDER_REQUIRED = "Replacement commander is required"
INVALID_REPLACEMENT_COMMANDER = "Invalid replacement commander selected"
