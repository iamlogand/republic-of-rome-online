from typing import List, Optional

from rorapp.models import AvailableAction, Campaign, Faction, Fleet, Game, Legion, Province, Senator, War


class GameStateLive:
    def __init__(self, game_id: int):
        self.game_id = game_id

    @property
    def available_actions(self) -> List[AvailableAction]:
        return list(AvailableAction.objects.filter(game=self.game_id))

    @property
    def campaigns(self) -> List[Campaign]:
        return list(Campaign.objects.filter(game=self.game_id, dissolved=False).select_related("war", "commander"))
    
    @property
    def factions(self) -> List[Faction]:
        return list(Faction.objects.filter(game=self.game_id))

    @property
    def fleets(self) -> List[Fleet]:
        return list(Fleet.objects.filter(game=self.game_id, destroyed=False))

    @property
    def game(self) -> Game:
        return Game.objects.get(id=self.game_id)

    @property
    def provinces(self) -> List[Province]:
        return list(Province.objects.filter(game=self.game_id))

    @property
    def legions(self) -> List[Legion]:
        return list(Legion.objects.filter(game=self.game_id, destroyed=False))

    @property
    def senators(self) -> List[Senator]:
        return list(Senator.objects.filter(game=self.game_id))

    @property
    def wars(self) -> List[War]:
        return list(
            War.objects.filter(game=self.game_id).exclude(
                status=War.Status.DEFEATED
            )
        )

    def get_available_action(self, available_action_id) -> Optional[AvailableAction]:
        try:
            return AvailableAction.objects.get(game=self.game_id, id=available_action_id)
        except AvailableAction.DoesNotExist:
            return None

    def get_faction(self, faction_id) -> Optional[Faction]:
        try:
            return Faction.objects.get(game=self.game_id, id=faction_id)
        except Faction.DoesNotExist:
            return None

    def get_senator(self, senator_id) -> Optional[Senator]:
        try:
            return Senator.objects.get(game=self.game_id, id=senator_id)
        except Senator.DoesNotExist:
            return None
