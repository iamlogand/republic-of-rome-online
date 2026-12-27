from typing import Any, Dict, List, Optional

from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator
from django.utils.timezone import now

from rorapp.classes.concession import Concession
from rorapp.classes.faction_status_item import FactionStatusItem
from rorapp.classes.game_effect_item import GameEffect


class Game(models.Model):

    class Phase(models.TextChoices):
        INITIAL = "initial", "initial"
        MORTALITY = "mortality", "mortality"
        REVENUE = "revenue", "revenue"
        FORUM = "forum", "forum"
        POPULATION = "population", "population"
        SENATE = "senate", "senate"
        COMBAT = "combat", "combat"
        REVOLUTION = "revolution", "revolution"

    class SubPhase(models.TextChoices):
        ATTRACT_KNIGHT = "attract knight", "attract knight"
        CENSOR_ELECTION = "censor election", "censor election"
        CONSULAR_ELECTION = "consular election", "consular election"
        DICTATOR_APPOINTMENT = "dictator appointment", "dictator appointment"
        DICTATOR_ELECTION = "dictator election", "dictator election"
        END = "end", "end"
        FACTION_LEADER = "faction leader", "faction leader"
        GOVERNOR_ELECTION = "governor election", "governor election"
        JOINING_REVOLT = "joining revolt", "joining revolt"
        MASTER_OF_HORSE_APPOINTMENT = (
            "master of horse appointment",
            "master of horse appointment",
        )
        NEW_ALLIANCE = "new alliance", "new alliance"
        INITIATIVE_AUCTION = "initiative auction", "initiative auction"
        INITIATIVE_ROLL = "initiative roll", "initiative roll"
        OTHER_BUSINESS = "other business", "other business"
        PROSECUTION = "prosecution", "prosecution"
        REDISTRIBUTION = "redistribution", "redistribution"
        REPOPULATION = "repopulation", "repopulation"
        RESOLUTION = "resolution", "resolution"
        REVOLT_DECLARATION = "revolt declaration", "revolt declaration"
        SPONSOR_GAMES = "sponsor games", "sponsor games"
        START = "start", "start"
        CARD_TRADING = "card trading", "card trading"
        PLAY_STATESMEN_CONCESSIONS = (
            "play statesmen/concessions",
            "play statesmen/concessions",
        )
        PERSUASION_ATTEMPT = "persuasion attempt", "persuasion attempt"
        PERSUASION_COUNTER_BRIBE = (
            "persuasion counter-bribe",
            "persuasion counter-bribe",
        )
        PERSUASION_DECISION = "persuasion decision", "persuasion decision"
        PUTTING_ROME_IN_ORDER = "putting Rome in order", "putting Rome in order"
        RELEASED_LEGIONS_DISBANDMENT = (
            "released legions disbandment",
            "released legions disbandment",
        )
        REBEL_END_GAME = "rebel end game", "rebel end game"
        REBEL_LEGIONS_RELEASE = "rebel legions release", "rebel legions release"
        ERA_ENDS = "era ends", "era ends"
        STATE_OF_REPUBLIC_SPEECH = (
            "state of the Republic speech",
            "state of the Republic speech",
        )
        ASSASSINATION_RESOLUTION = (
            "assassination resolution",
            "assassination resolution",
        )
        SPECIAL_MAJOR_PROSECUTION = (
            "special major prosecution",
            "special major prosecution",
        )
        STORM_AT_SEA = "storm at sea", "storm at sea"
        ENEMY_LEADER_DIES = "enemy leader dies", "enemy leader dies"

    name = models.CharField(max_length=100, unique=True)
    host = models.ForeignKey(User, related_name="games", on_delete=models.CASCADE)
    password = models.CharField(default="", max_length=100, blank=True, null=True)
    created_on = models.DateTimeField(default=now)
    started_on = models.DateTimeField(blank=True, null=True)
    finished_on = models.DateTimeField(blank=True, null=True)
    step = models.IntegerField(default=0, validators=[MinValueValidator(0)])
    turn = models.IntegerField(default=1, validators=[MinValueValidator(1)])
    phase = models.CharField(
        max_length=10, choices=Phase.choices, blank=True, null=True
    )
    sub_phase = models.CharField(
        max_length=30, choices=SubPhase.choices, blank=True, null=True
    )
    state_treasury = models.IntegerField(default=100)
    deck = models.JSONField(default=list, blank=True)
    era_ends = models.BooleanField(default=False)
    unrest = models.IntegerField(default=0, validators=[MinValueValidator(0)])
    current_proposal = models.TextField(max_length=100, blank=True, null=True)
    defeated_proposals = models.JSONField(default=list, blank=True)
    unavailable_proposals = models.JSONField(default=list, blank=True)
    disbanded_legion_numbers = models.JSONField(default=list, blank=True)
    disbanded_fleet_numbers = models.JSONField(default=list, blank=True)
    votes_nay = models.IntegerField(default=0)
    votes_yea = models.IntegerField(default=0)
    concessions = models.JSONField(default=list, blank=True)
    destroyed_concessions = models.JSONField(default=list, blank=True)
    prosecutions_remaining = models.IntegerField(default=0)
    effects = models.JSONField(default=list, blank=True)
    interrupted_sub_phase = models.CharField(max_length=30, blank=True, default="")
    assassination_roll_modifier = models.IntegerField(default=0)
    # None means the assassination dice have not been rolled yet
    assassination_roll_result = models.IntegerField(null=True, blank=True)
    bodyguard_rerolls_remaining = models.IntegerField(default=0)
    storm_at_sea_fleet_losses = models.IntegerField(default=0)
    rebel_legions_to_release = models.IntegerField(default=0)
    # A Primary Rebel who survives a Senate Defeat has met a Winning Condition (1.12.2)
    rebel_defeated_senate = models.BooleanField(default=False)
    coup_succeeded = models.BooleanField(default=False)
    # The Rhodian alliance can only be rejected on the turn it appears (1.07.21)
    rhodian_alliance_rejectable = models.BooleanField(default=False)
    # Fleets Rhodes lent and takes back when the alliance ends (1.07.21)
    rhodian_fleets_owed = models.IntegerField(default=0)
    suspended_proposal = models.JSONField(default=dict, blank=True)
    # Trials awaiting the senate's attention, oldest first (1.09.74)
    special_major_prosecutions = models.JSONField(default=list, blank=True)
    # Consul for Life may be nominated only once per turn (1.09.82). Not derivable:
    # defeated_proposals is cleared each sub-phase, and a cancelled vote grants no title.
    consul_for_life_proposed = models.BooleanField(default=False)
    # Set once a Consul for Life has been automatically appointed (1.09.822)
    consul_for_life_appointed = models.BooleanField(default=False)

    @property
    def has_password(self) -> bool:
        return self.password != ""

    @property
    def status(self) -> str:
        if not self.started_on and not self.finished_on:
            return "pending"
        elif not self.finished_on:
            return "active"
        else:
            return "finished"

    @property
    def votes_pending(self: "Game") -> int:
        from rorapp.helpers.consul_for_life import consul_for_life_vote_bonus

        votes = 0
        for faction in self.factions.all():
            if not faction.has_status_item(FactionStatusItem.DONE):
                for senator in faction.senators.filter(alive=True, location="Rome"):
                    votes += senator.votes + consul_for_life_vote_bonus(
                        senator, self.current_proposal
                    )
        return votes

    @property
    def deck_count(self: "Game") -> int:
        return len(self.deck)

    @property
    def military_crisis(self: "Game") -> bool:
        from rorapp.models.war import War

        active_wars = self.wars.filter(status=War.Status.ACTIVE)
        return active_wars.count() >= 3 or any(
            w.land_strength + w.naval_strength >= 20 for w in active_wars
        )

    @property
    def famine_severity(self: "Game") -> int:
        from rorapp.models.war import War

        return self.wars.filter(famine=True).exclude(
            status=War.Status.DEFEATED
        ).count() + self.count_effect(GameEffect.DROUGHT)

    @property
    def unprosecuted_wars(self: "Game") -> int:
        return self.wars.filter(unprosecuted=True).count()

    @property
    def current_prosecution(self) -> Optional[Dict[str, Any]]:
        queue = self.special_major_prosecutions
        return queue[0] if queue else None

    @property
    def available_concessions(self) -> List[str]:
        result = []
        for concession in self.concessions:
            if any(
                f"Award the {concession} concession" in proposal
                for proposal in self.defeated_proposals
            ):
                continue
            if concession == Concession.LAND_COMMISSIONER.value:
                no_active_bills = (
                    self.count_effect(GameEffect.LAND_BILL_1) == 0
                    and self.count_effect(GameEffect.LAND_BILL_2) == 0
                    and self.count_effect(GameEffect.LAND_BILL_3) == 0
                )
                if no_active_bills:
                    continue
            result.append(concession)
        return result

    # Change unrest safely, returning actual change
    def change_unrest(self, change) -> int:
        new_unrest = self.unrest + change
        if new_unrest < 0:
            new_unrest = 0
        actual_change = new_unrest - self.unrest
        self.unrest = new_unrest
        return actual_change

    # Deck methods

    def draw_card(self) -> Optional[str]:
        if not self.deck:
            return None
        card = self.deck[0]
        self.deck = self.deck[1:]
        return card

    # concessions methods

    def add_concession(self, concession: Concession) -> None:
        if concession.value not in self.concessions:
            self.concessions.append(concession.value)

    def remove_concession(self, concession: Concession) -> None:
        if concession.value in self.concessions:
            self.concessions.remove(concession.value)

    def has_concession(self, concession: Concession) -> bool:
        return concession.value in self.concessions

    # destroyed_concessions methods

    def add_destroyed_concession(self, concession: Concession) -> None:
        if concession.value not in self.destroyed_concessions:
            self.destroyed_concessions.append(concession.value)

    def remove_destroyed_concession(self, concession: Concession) -> None:
        if concession.value in self.destroyed_concessions:
            self.destroyed_concessions.remove(concession.value)

    def has_destroyed_concession(self, concession: Concession) -> bool:
        return concession.value in self.destroyed_concessions

    def get_destroyed_concessions(self) -> List[Concession]:
        return [Concession(concession) for concession in self.destroyed_concessions]

    # effects methods

    def _get_effect_entry(self, effect: GameEffect) -> "str | None":
        base = effect.value
        for entry in self.effects:
            if entry == base or entry.startswith(f"{base}:"):
                return entry
        return None

    def add_effect(self, effect: GameEffect) -> None:
        entry = self._get_effect_entry(effect)
        if entry is None:
            self.effects.append(effect.value)
        else:
            level = self.count_effect(effect)
            self.effects.remove(entry)
            self.effects.append(f"{effect.value}:{level + 1}")

    def remove_effect(self, effect: GameEffect) -> None:
        entry = self._get_effect_entry(effect)
        if entry is not None:
            self.effects.remove(entry)

    def decrement_effect(self, effect: GameEffect) -> None:
        level = self.count_effect(effect)
        if level == 0:
            return
        self.effects.remove(self._get_effect_entry(effect))
        if level > 1:
            self.effects.append(f"{effect.value}:{level - 1}")

    def has_effect(self, effect: GameEffect) -> bool:
        return self._get_effect_entry(effect) is not None

    def count_effect(self, effect: GameEffect) -> int:
        entry = self._get_effect_entry(effect)
        if entry is None:
            return 0
        if ":" in entry:
            return int(entry.split(":")[1])
        return 1

    # defeated_proposals methods

    def add_defeated_proposal(self, proposal: str) -> None:
        self.defeated_proposals.append(proposal)

    def has_defeated_proposal(self, proposal: str) -> bool:
        return proposal in self.defeated_proposals

    def clear_defeated_proposals(self) -> None:
        self.defeated_proposals = []

    # unavailable_proposals methods

    def add_unavailable_proposal(self, proposal: str) -> None:
        self.unavailable_proposals.append(proposal)

    def has_unavailable_proposal(self, proposal: str) -> bool:
        return proposal in self.unavailable_proposals

    def clear_unavailable_proposals(self) -> None:
        self.unavailable_proposals = []

    def clear_senate_sub_phase_proposals(self) -> None:
        self.clear_defeated_proposals()
        self.clear_unavailable_proposals()

    # disbanded unit number methods

    def add_disbanded_legion_number(self, number: int) -> None:
        if number not in self.disbanded_legion_numbers:
            self.disbanded_legion_numbers.append(number)

    def add_disbanded_fleet_number(self, number: int) -> None:
        if number not in self.disbanded_fleet_numbers:
            self.disbanded_fleet_numbers.append(number)

    def clear_disbanded_unit_numbers(self) -> None:
        self.disbanded_legion_numbers = []
        self.disbanded_fleet_numbers = []
