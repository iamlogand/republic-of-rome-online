from enum import Enum
from typing import Dict, Iterable, List, Optional

from django.db import models
from django.utils.timezone import now

from rorapp.models.faction import Faction
from rorapp.models.game import Game


class Motion(models.Model):

    class Status(models.TextChoices):
        BUILDING = "building", "building"
        VOTING = "voting", "voting"
        PASSED = "passed", "passed"
        REJECTED = "rejected", "rejected"
        VETOED = "vetoed", "vetoed"
        UNANIMOUSLY_DEFEATED = "unanimously defeated", "unanimously defeated"
        SUSPENDED = "suspended", "suspended"
        INVALIDATED = "invalidated", "invalidated"
        ACCUSED_FREED = "accused freed", "accused freed"
        ACCUSED_KILLED = "accused killed", "accused killed"

    class GroupType(models.TextChoices):
        NONE = "none", "none"
        CONCESSIONS = "concessions", "concessions"
        RECRUITMENT = "recruitment", "recruitment"
        DEPLOYMENT = "deployment", "deployment"

    class VoteChoice(Enum):
        YEA = "yea"
        NAY = "nay"
        ABSTAIN = "abstain"

    class SenatorRole(Enum):
        NAMED_IN_PROPOSAL = "named_in_proposal"
        ACCUSED = "accused"
        PROSECUTOR = "prosecutor"
        APPEALED_TO_PEOPLE = "appealed_to_people"
        CONSENT_REQUIRED = "consent_required"

    game = models.ForeignKey(Game, related_name="motions", on_delete=models.CASCADE)
    status = models.CharField(max_length=25, choices=Status.choices)
    group_type = models.CharField(
        max_length=20, choices=GroupType.choices, blank=True, null=True
    )
    proposing_faction = models.ForeignKey(
        Faction, related_name="motions", on_delete=models.CASCADE
    )
    proposed_via_tribune = models.BooleanField(default=False)
    senator_votes = models.JSONField(default=dict, blank=True)
    faction_voting_states = models.JSONField(default=dict, blank=True)
    senator_roles = models.JSONField(default=dict, blank=True)
    created_on = models.DateTimeField(default=now)

    # Voting operations

    def call_faction_to_vote(self, faction_id: int) -> None:
        key = str(faction_id)
        self.faction_voting_states[key] = {"called_to_vote": True, "done": False}

    def faction_vote_yea(
        self, faction_id: int, senator_vote_counts: Dict[int, int]
    ) -> None:
        self._mark_faction_done(faction_id)
        for senator_id, count in senator_vote_counts.items():
            self.senator_votes[str(senator_id)] = {
                "choice": self.VoteChoice.YEA.value,
                "count": count,
            }

    def faction_vote_nay(
        self, faction_id: int, senator_vote_counts: Dict[int, int]
    ) -> None:
        self._mark_faction_done(faction_id)
        for senator_id, count in senator_vote_counts.items():
            self.senator_votes[str(senator_id)] = {
                "choice": self.VoteChoice.NAY.value,
                "count": count,
            }

    def faction_abstain(self, faction_id: int, senator_ids: List[int]) -> None:
        self._mark_faction_done(faction_id)
        for senator_id in senator_ids:
            self.senator_votes[str(senator_id)] = {
                "choice": self.VoteChoice.ABSTAIN.value,
                "count": 0,
            }

    def faction_advanced_vote(
        self, faction_id: int, senator_decisions: Dict[int, dict]
    ) -> None:
        """Each entry in senator_decisions maps senator_id to
        {"choice": VoteChoice, "count": int}."""
        self._mark_faction_done(faction_id)
        for senator_id, decision in senator_decisions.items():
            self.senator_votes[str(senator_id)] = {
                "choice": decision["choice"].value,
                "count": decision["count"],
            }

    def _mark_faction_done(self, faction_id: int) -> None:
        self.faction_voting_states[str(faction_id)] = {
            "called_to_vote": False,
            "done": True,
        }

    # Voting reads

    @property
    def votes_yea(self) -> int:
        return sum(
            v["count"] for v in self.senator_votes.values() if v["choice"] == "yea"
        )

    @property
    def votes_nay(self) -> int:
        return sum(
            v["count"] for v in self.senator_votes.values() if v["choice"] == "nay"
        )

    # Senator role methods

    def add_senator_role(self, senator_id: int, role: SenatorRole) -> None:
        key = str(senator_id)
        if key not in self.senator_roles:
            self.senator_roles[key] = []
        if role.value not in self.senator_roles[key]:
            self.senator_roles[key].append(role.value)

    def remove_senator_role(self, senator_id: int, role: SenatorRole) -> None:
        key = str(senator_id)
        if key in self.senator_roles and role.value in self.senator_roles[key]:
            self.senator_roles[key].remove(role.value)
            if not self.senator_roles[key]:
                del self.senator_roles[key]

    def has_senator_role(self, senator_id: int, role: SenatorRole) -> bool:
        return role.value in self.senator_roles.get(str(senator_id), [])

    def clear_senator_roles(self) -> None:
        self.senator_roles = {}
