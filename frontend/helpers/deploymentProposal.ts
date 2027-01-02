import CombatCalculation, {
  CombatCalculationData,
} from "@/classes/CombatCalculation"
import PublicGameState from "@/classes/PublicGameState"
import { getEvilOmensLevel } from "@/helpers/gameEffects"

export interface DeployedForces {
  legions: number
  veteranLegions: number
  fleets: number
}

/**
 * Creates a CombatCalculation from the current voting motion if it contains a
 * deployment measure (deploy forces or reinforce proconsul). Includes both the
 * forces being proposed AND any forces already deployed.
 */
export function createProposalCalculation(
  publicGameState: PublicGameState,
): CombatCalculation | null {
  const votingMotion = publicGameState.motions.find(
    (m) => m.status === "voting",
  )
  if (!votingMotion) return null

  const deployMeasure = publicGameState.measures.find(
    (m) =>
      m.motion === votingMotion.id &&
      (m.type === "deploy forces" || m.type === "reinforce proconsul"),
  )
  if (!deployMeasure) return null

  let commanderId: number | null = null
  let warId: number | null = null
  let masterOfHorseId: number | null = null
  const legionIds: number[] = (deployMeasure.parameters.legion_ids as number[]) ?? []
  const fleetIds: number[] = (deployMeasure.parameters.fleet_ids as number[]) ?? []

  if (deployMeasure.type === "deploy forces") {
    commanderId = (deployMeasure.parameters.commander as number) ?? null
    warId = (deployMeasure.parameters.war as number) ?? null
    masterOfHorseId = (deployMeasure.parameters.master_of_horse as number) ?? null
  } else {
    // reinforce proconsul — look up commander and war via the campaign
    const campaignId = deployMeasure.parameters.campaign as number | null
    const campaign = publicGameState.campaigns.find((c) => c.id === campaignId)
    if (!campaign) return null
    commanderId = campaign.commander
    warId = campaign.war
    masterOfHorseId = campaign.masterOfHorse
  }

  const proposedLegions = publicGameState.legions.filter(
    (l) => legionIds.includes(l.id) && !l.veteran,
  )
  const proposedVeteranLegions = publicGameState.legions.filter(
    (l) => legionIds.includes(l.id) && l.veteran,
  )
  const proposedFleets = publicGameState.fleets.filter((f) =>
    fleetIds.includes(f.id),
  )

  const deployed = getDeployedForces(publicGameState, commanderId, warId)

  const isNavalBattle =
    (publicGameState.wars.find((w) => w.id === warId)?.navalStrength ?? 0) > 0

  const calculationData: CombatCalculationData = {
    id: "proposal",
    game: publicGameState.game!.id,
    name: "Current proposal",
    commander: commanderId,
    war: warId,
    land_battle: !isNavalBattle,
    regular_legions: proposedLegions.length + deployed.legions,
    veteran_legions: proposedVeteranLegions.length + deployed.veteranLegions,
    fleets: proposedFleets.length + deployed.fleets,
    is_dictator: masterOfHorseId !== null,
    master_of_horse: masterOfHorseId,
    evil_omens: getEvilOmensLevel(publicGameState.game!.effects ?? []),
  }

  return new CombatCalculation(calculationData)
}

/**
 * Gets the forces already deployed for a commander to a specific war.
 * If the commander is already a proconsul for this war, counts their campaign forces.
 * Otherwise, counts forces from any campaign without a commander to this war
 * (since deploying the commander would make them take control).
 */
export function getDeployedForces(
  publicGameState: PublicGameState,
  commanderId: number | null,
  warId: number | null,
): DeployedForces {
  if (!commanderId || !warId) {
    return { legions: 0, veteranLegions: 0, fleets: 0 }
  }

  // First check if this commander already has a campaign to this war
  const commanderCampaign = publicGameState.campaigns.find(
    (c) => c.commander === commanderId && c.war === warId,
  )

  let campaignToCount

  if (commanderCampaign) {
    // Commander is already a proconsul for this war
    campaignToCount = commanderCampaign
  } else {
    // Commander not yet deployed - check for commanderless campaign
    // they would take control of
    campaignToCount = publicGameState.campaigns.find(
      (c) => c.commander === null && c.war === warId,
    )
  }

  if (!campaignToCount) {
    return { legions: 0, veteranLegions: 0, fleets: 0 }
  }

  // Count forces deployed to the relevant campaign
  const deployedLegions = publicGameState.legions.filter(
    (l) => l.campaign === campaignToCount.id && !l.veteran,
  )
  const deployedVeteranLegions = publicGameState.legions.filter(
    (l) => l.campaign === campaignToCount.id && l.veteran,
  )
  const deployedFleets = publicGameState.fleets.filter(
    (f) => f.campaign === campaignToCount.id,
  )

  return {
    legions: deployedLegions.length,
    veteranLegions: deployedVeteranLegions.length,
    fleets: deployedFleets.length,
  }
}
