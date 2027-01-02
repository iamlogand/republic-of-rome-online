from enum import Enum
from typing import Dict, List, Optional

from django.db import models
from django.utils.timezone import now

from rorapp.models.faction import Faction
from rorapp.models.game import Game


class Motion(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "pending"
        BUILDING = "building", "building"
        VOTING = "voting", "voting"
        PASSED = "passed", "passed"
        REJECTED = "rejected", "rejected"
        VETOED = "vetoed", "vetoed"
        SUSPENDED = "suspended", "suspended"
        # A tribune's proposal comes first (1.09.642). Apart from SUSPENDED so that a
        # special major prosecution meanwhile cannot mistake it for its own.
        INTERRUPTED = "interrupted", "interrupted"
        INVALIDATED = "invalidated", "invalidated"
        ACCUSED_FREED = "accused freed", "accused freed"
        ACCUSED_KILLED = "accused killed", "accused killed"

    class VoteChoice(Enum):
        YEA = "yea"
        NAY = "nay"
        ABSTAIN = "abstain"

    class SenatorRole(Enum):
        NAMED_IN_PROPOSAL = "named_in_proposal"
        ACCUSED = "accused"
        PROSECUTOR = "prosecutor"
        APPEALED_TO_PEOPLE = "appealed_to_people"

    game = models.ForeignKey(Game, related_name="motions", on_delete=models.CASCADE)
    status = models.CharField(max_length=25, choices=Status.choices)
    owner = models.ForeignKey(Faction, related_name="motions", on_delete=models.CASCADE)
    proposed_via_tribune = models.BooleanField(default=False)
    senator_votes = models.JSONField(default=dict, blank=True)
    faction_voting_states = models.JSONField(default=dict, blank=True)
    senator_roles = models.JSONField(default=dict, blank=True)
    turn = models.IntegerField(default=1)
    vote_modifiers = models.JSONField(default=dict, blank=True)
    available_measure_types = models.JSONField(default=dict, blank=True)
    created_on = models.DateTimeField(default=now)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["game", "turn", "owner"],
                condition=models.Q(
                    proposed_via_tribune=True, status__in=["pending", "building"]
                ),
                name="unique_unsubmitted_tribune_per_faction",
            ),
            models.CheckConstraint(
                check=~models.Q(status="pending") | models.Q(proposed_via_tribune=True),
                name="pending_motion_requires_tribune",
            ),
        ]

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
        senator_total = sum(
            v["count"] for v in self.senator_votes.values() if v["choice"] == "yea"
        )
        return senator_total + self.vote_modifiers.get("popular_appeal_yea", 0)

    @property
    def votes_nay(self) -> int:
        senator_total = sum(
            v["count"] for v in self.senator_votes.values() if v["choice"] == "nay"
        )
        return (
            senator_total
            + self.vote_modifiers.get("accused_influence_nay", 0)
            + self.vote_modifiers.get("popular_appeal_nay", 0)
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

    def get_senator_id_with_role(self, role: SenatorRole) -> Optional[int]:
        for senator_id_str, roles in self.senator_roles.items():
            if role.value in roles:
                return int(senator_id_str)
        return None

    def is_faction_done_voting(self, faction_id: int) -> bool:
        state = self.faction_voting_states.get(str(faction_id), {})
        return state.get("done", False)

    def is_faction_called_to_vote(self, faction_id: int) -> bool:
        state = self.faction_voting_states.get(str(faction_id), {})
        return state.get("called_to_vote", False)

    def any_faction_called_to_vote(self) -> bool:
        return any(
            state.get("called_to_vote", False)
            for state in self.faction_voting_states.values()
        )
