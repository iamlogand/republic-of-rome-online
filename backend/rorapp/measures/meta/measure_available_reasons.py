# Pipeline

STANDALONE_MEASURE_EXISTS = "Motion already has a standalone measure"


ALREADY_IN_MOTION = "Already included in this motion"


def incompatible_motion_type(motion_type: str) -> str:
    return f"Incompatible with current motion type ({motion_type})"


# Sub-phase guards

ONLY_CONSULAR_ELECTION = "Only available during consular election"
ONLY_CENSOR_ELECTION = "Only available during censor election"
ONLY_DICTATOR_ELECTION = "Only available during dictator election"
ONLY_GOVERNOR_ELECTION = "Only available during governor election"
ONLY_PROSECUTION_SUB_PHASE = "Only available during prosecution sub-phase"
ONLY_OTHER_BUSINESS = "Only available during other business"
ONLY_CENSOR_DICTATOR_OR_OTHER_BUSINESS = (
    "Only available during censor election, dictator election, or other business"
)

# Elect consuls

NOT_ENOUGH_ELIGIBLE_SENATORS = "Not enough eligible senators"

# Elect censor

NO_ELIGIBLE_CENSOR_CANDIDATES = "No eligible censor candidates"

# Elect dictator

DICTATOR_ELECTION_NOT_AVAILABLE = "Dictator election is not available"
NO_ELIGIBLE_DICTATOR_CANDIDATES = "No eligible dictator candidates"

# Elect governor

NO_PROVINCES_FOR_GOVERNOR = "No provinces available for governor election"
GOVERNOR_RECENTLY_ELECTED = "Governor was recently elected"
ALL_CANDIDATES_DEFEATED = "All candidates have been defeated this turn"
SOLE_CANDIDATE_AUTO_ASSIGNED = "Only one eligible candidate (auto-assigned)"
NOT_AVAILABLE_FOR_ELECTION = "Not available for election"
HOLDS_MAJOR_OFFICE = "Holds a major office"
ALREADY_NAMED_IN_PROPOSAL = "Already named in a proposal"
UNALIGNED_CANNOT_CONSENT = "Unaligned senator cannot consent"

# Shared senator reasons

SENATOR_UNANIMOUSLY_DEFEATED = "A senator was unanimously defeated"
NOT_IN_ROME = "Not in Rome"
PREVIOUSLY_DEFEATED_AS_CANDIDATE = "Previously defeated as a candidate"

# Prosecution

NO_PROSECUTIONS_REMAINING = "No prosecutions remaining"
NO_CENSOR_IN_OFFICE = "No censor in office"
NO_ELIGIBLE_MINOR_PROSECUTION = "No senators eligible for minor prosecution"
NO_ELIGIBLE_MAJOR_PROSECUTION = "No senators eligible for major prosecution"
MAJOR_PROSECUTION_MUST_BE_FIRST = "Major prosecution must be the first prosecution"
NO_ELIGIBLE_SPECIAL_MAJOR_PROSECUTION = (
    "No senators eligible for special major prosecution"
)
SPECIAL_MAJOR_PROSECUTION_MUST_BE_FIRST = (
    "Special major prosecution must be the first prosecution"
)
CANNOT_PROSECUTE_CENSOR = "Cannot prosecute the Censor"
NOT_CORRUPT_IN_OFFICE = "Not corrupt in office"
ALREADY_PROSECUTED_THIS_PHASE = "Already prosecuted this phase"

# Concessions

NO_CONCESSIONS_AVAILABLE = "No concessions available to award"
ALREADY_PROPOSED_THIS_TURN = "Already proposed this turn"
NO_ACTIVE_LAND_BILLS = "No active land bills"

# Land bills

NO_LAND_BILL_TYPES_AVAILABLE = "No land bill types available to propose"
MAXIMUM_ALREADY_IN_EFFECT = "Maximum number already in effect"
NO_LAND_BILLS_TO_REPEAL = "No land bills available to repeal"
TYPE_I_CANNOT_BE_REPEALED = "Type I land bills cannot be repealed"
NOT_CURRENTLY_IN_EFFECT = "Not currently in effect"


def needs_popularity(required: int) -> str:
    return f"Needs at least {required} popularity to sponsor a repeal"


# Raise forces

RECRUITMENT_NOT_ALLOWED = "Recruitment is not allowed"
NO_FORCES_OR_INSUFFICIENT_TREASURY = (
    "No forces available to raise or insufficient treasury"
)

# Reject Rhodian alliance

NO_RHODIAN_ALLIANCE = "No Rhodian alliance to reject"

# Consul for Life

CONSUL_FOR_LIFE_NOT_AVAILABLE = "Consul for Life nomination is not available"


def needs_influence(required: int) -> str:
    return f"Needs {required} influence"


# Deploy and replace commanders

NO_AVAILABLE_COMMANDERS = "No available commanders"
NO_ACTIVE_WARS = "No active wars"
NO_AVAILABLE_FORCES = "No available forces"
NOT_CONSUL_OR_DICTATOR = "Not a consul or dictator"
NO_MASTER_OF_HORSE = "No Master of Horse to accompany the Dictator"
FIELD_CONSUL_MUST_DEPLOY_FIRST = "Field Consul must deploy first"

# Disband forces

NO_RESERVE_FORCES_TO_DISBAND = "No reserve forces available to disband"
RECENTLY_RAISED_THIS_TURN = "Recently raised this turn"

# Force options


def deployed_to(war_name: str) -> str:
    return f"Deployed to the {war_name}"


# Recall forces

NO_FORCES_TO_RECALL = "No forces available to recall"

# Campaign options

CAMPAIGN_LAND_VICTORY = "Campaign achieved a land victory"
PART_OF_REBEL_ARMY = "Part of a rebel army"
RECENTLY_DEPLOYED_THIS_TURN = "Recently deployed this turn"
RECENTLY_REINFORCED_THIS_TURN = "Recently reinforced this turn"
COMMANDER_NOT_PROCONSUL = "Commander is not a Proconsul"
CAMPAIGN_NO_COMMANDER = "Campaign has no commander"

# Reinforce proconsul

NO_CAMPAIGNS_TO_REINFORCE = "No campaigns available to reinforce or no reserve forces"

# Replace proconsul

NO_CAMPAIGNS_FOR_REPLACEMENT = "No campaigns available for proconsul replacement"

# Minimum force errors

MINIMUM_LEGION_REQUIRED = "A minimum of 1 legion is required for the land battle."
MINIMUM_FLEET_REQUIRED = "A minimum of 1 fleet is required for the naval battle."


def insufficient_fleet_support(fleet_count: int) -> str:
    fleets_text = f"{fleet_count} fleet{'s are' if fleet_count > 1 else ' is'}"
    return f"Insufficient fleet support: at least {fleets_text} required to support the land battle."
