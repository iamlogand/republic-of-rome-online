from typing import Dict, List, Tuple
from django.utils.timezone import now

from rorapp.models import (
    Campaign,
    EnemyLeader,
    Faction,
    Fleet,
    Game,
    Legion,
    Log,
    Measure,
    Motion,
    Province,
    Senator,
    War,
)
from rorapp.models.available_action import AvailableAction
from rorapp.models.pending_decision import PendingDecision
from rorapp.serializers import (
    AvailableActionSerializer,
    CampaignSerializer,
    EnemyLeaderSerializer,
    FactionPublicSerializer,
    FactionPrivateSerializer,
    FleetSerializer,
    LegionSerializer,
    LogSerializer,
    MeasureSerializer,
    MotionSerializer,
    PendingDecisionSerializer,
    ProvinceSerializer,
    SenatorSerializer,
    GameSerializer,
    WarSerializer,
)


def get_public_game_state(game_id: int) -> Tuple[Dict, List[int]]:
    try:
        game = Game.objects.get(id=game_id)
    except Game.DoesNotExist:
        return ({}, [])  # Game has been deleted

    campaigns = Campaign.objects.filter(game=game_id)
    enemy_leaders = EnemyLeader.objects.filter(game=game_id)
    factions = Faction.objects.filter(game=game_id)
    fleets = Fleet.objects.filter(game=game_id)
    legions = Legion.objects.filter(game=game_id)
    logs = Log.objects.filter(game=game_id)
    motions = Motion.objects.filter(game=game_id)
    pending_decisions = PendingDecision.objects.filter(game=game_id).order_by(
        "faction__position"
    )
    provinces = Province.objects.filter(game=game_id)
    senators = Senator.objects.filter(game=game_id)
    wars = War.objects.filter(game=game_id).exclude(status=War.Status.DEFEATED)

    campaign_data = CampaignSerializer(campaigns, many=True).data
    enemy_leaders_data = EnemyLeaderSerializer(enemy_leaders, many=True).data
    factions_data = FactionPublicSerializer(factions, many=True).data
    fleets_data = FleetSerializer(fleets, many=True).data
    game_data = GameSerializer(game).data
    legions_data = LegionSerializer(legions, many=True).data
    logs_data = LogSerializer(logs, many=True).data
    measures_data = MeasureSerializer(
        Measure.objects.filter(motion__in=motions), many=True
    ).data
    motions_data = MotionSerializer(motions, many=True).data
    pending_decisions_data = PendingDecisionSerializer(
        pending_decisions, many=True
    ).data
    provinces_data = ProvinceSerializer(provinces, many=True).data
    senators_data = SenatorSerializer(senators, many=True).data
    wars_data = WarSerializer(wars, many=True).data

    player_ids = [f.player.id for f in factions]

    return (
        {
            "type": "public game state",
            "game": game_data,
            "campaigns": campaign_data,
            "enemy_leaders": enemy_leaders_data,
            "factions": factions_data,
            "fleets": fleets_data,
            "legions": legions_data,
            "logs": logs_data,
            "measures": measures_data,
            "motions": motions_data,
            "pending_decisions": pending_decisions_data,
            "provinces": provinces_data,
            "senators": senators_data,
            "wars": wars_data,
        },
        player_ids,
    )


def get_private_game_state(game_id: int, user_id: int) -> Dict:
    faction = Faction.objects.get(game=game_id, player=user_id)
    available_actions = AvailableAction.objects.filter(faction=faction.id)

    faction_data = FactionPrivateSerializer(faction).data
    available_actions_data = AvailableActionSerializer(
        available_actions, many=True
    ).data

    return {
        "type": "private game state",
        "available_actions": available_actions_data,
        "faction": faction_data,
    }
