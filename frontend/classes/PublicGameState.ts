import Campaign, { CampaignData } from "./Campaign"
import EnemyLeader, { EnemyLeaderData } from "./EnemyLeader"
import Faction, { FactionData } from "./Faction"
import Fleet, { FleetData } from "./Fleet"
import Game, { GameData } from "./Game"
import Legion, { LegionData } from "./Legion"
import Log, { LogData } from "./Log"
import Motion, { MotionData } from "./Motion"
import PendingDecision, { PendingDecisionData } from "./PendingDecision"
import SubMotion, { SubMotionData } from "./SubMotion"
import Province, { ProvinceData } from "./Province"
import Senator, { SenatorData } from "./Senator"
import War, { WarData } from "./War"

export interface PublicGameStateData {
  campaigns: CampaignData[]
  enemy_leaders: EnemyLeaderData[]
  factions: FactionData[]
  fleets: Fleet[]
  game: GameData | undefined
  legions: Legion[]
  logs: LogData[]
  motions: MotionData[]
  pending_decisions: PendingDecisionData[]
  sub_motions: SubMotionData[]
  provinces: ProvinceData[]
  senators: SenatorData[]
  wars: WarData[]
}

class PublicGameState {
  campaigns: Campaign[]
  enemyLeaders: EnemyLeader[]
  factions: Faction[]
  fleets: Fleet[]
  game: Game | undefined
  legions: Legion[]
  logs: Log[]
  motions: Motion[]
  pendingDecisions: PendingDecision[]
  subMotions: SubMotion[]
  provinces: Province[]
  senators: Senator[]
  wars: War[]

  constructor(data: PublicGameStateData) {
    this.campaigns = data.campaigns
      ? data.campaigns.map(
          (campaignData: CampaignData) => new Campaign(campaignData),
        )
      : []
    this.enemyLeaders = data.enemy_leaders
      ? data.enemy_leaders.map(
          (leaderData: EnemyLeaderData) => new EnemyLeader(leaderData),
        )
      : []
    this.factions = data.factions
      ? data.factions.map(
          (factionData: FactionData) => new Faction(factionData),
        )
      : []
    this.fleets = data.fleets
      ? data.fleets.map((fleetData: FleetData) => new Fleet(fleetData))
      : []
    this.game = data.game ? new Game(data.game) : undefined
    this.legions = data.legions
      ? data.legions.map((legionData: LegionData) => new Legion(legionData))
      : []
    this.pendingDecisions = data.pending_decisions
      ? data.pending_decisions.map(
          (pdData: PendingDecisionData) => new PendingDecision(pdData),
        )
      : []
    this.provinces = data.provinces
      ? data.provinces.map(
          (provinceData: ProvinceData) => new Province(provinceData),
        )
      : []
    this.senators = data.senators
      ? data.senators.map(
          (senatorData: SenatorData) => new Senator(senatorData),
        )
      : []
    this.logs = data.logs
      ? data.logs.map((logData: LogData) => new Log(logData))
      : []
    this.motions = data.motions
      ? data.motions.map((motionData: MotionData) => new Motion(motionData))
      : []
    this.subMotions = data.sub_motions
      ? data.sub_motions.map(
          (subMotionData: SubMotionData) => new SubMotion(subMotionData),
        )
      : []
    this.wars = data.wars
      ? data.wars.map((warData: WarData) => new War(warData))
      : []
  }
}

export default PublicGameState
