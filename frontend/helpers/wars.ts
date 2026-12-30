import EnemyLeader from "@/classes/EnemyLeader"
import Measure from "@/classes/Measure"
import PublicGameState from "@/classes/PublicGameState"
import War from "@/classes/War"
import { formatList } from "@/helpers/text"

// Wars are ordered by how much attention they demand, so that the ones
// threatening Rome right now appear before the ones that don't
const STATUS_ORDER: Record<War["status"], number> = {
  active: 0,
  imminent: 1,
  inactive: 2,
  defeated: 3,
}

export function compareWars(a: War, b: War): number {
  return STATUS_ORDER[a.status] - STATUS_ORDER[b.status] || a.id - b.id
}

// Every active war in the same numbered series, including the war itself.
// Matching wars multiply each other's strength (§1.07.332)
export function getMatchingWars(war: War, wars: War[]): War[] {
  if (!war.seriesName) return []
  return wars
    .filter((w) => w.seriesName === war.seriesName && w.status === "active")
    .sort((a, b) => a.index - b.index)
}

// Only active leaders add their strength to a war (§1.07.342). Leaders may
// match every war in a series or one individual war.
export function getActiveLeaders(
  war: War,
  enemyLeaders: EnemyLeader[],
): EnemyLeader[] {
  return enemyLeaders.filter(
    (l) =>
      l.active &&
      (l.warName
        ? l.warName === war.name
        : !!war.seriesName && l.seriesName === war.seriesName),
  )
}

export interface WarStrengthBreakdown {
  // The unmodified strength printed on the war card
  base: number
  // 1 to 4, from the number of active matching wars (§1.07.332)
  multiplier: number
  matchingWars: War[]
  leaders: EnemyLeader[]
  leaderStrength: number
  total: number
  isModified: boolean
}

// Land and fleet strength are multiplied by matching wars and then increased by
// leader strength (§1.07.342). Fleet support is never modified
export function getWarStrengthBreakdown(
  war: War,
  battle: "land" | "naval",
  wars: War[],
  enemyLeaders: EnemyLeader[],
): WarStrengthBreakdown {
  const base = battle === "land" ? war.landStrength : war.navalStrength
  const matchingWars = getMatchingWars(war, wars)
  const multiplier = Math.max(1, matchingWars.length)
  const leaders = getActiveLeaders(war, enemyLeaders)
  const leaderStrength = leaders.reduce((sum, l) => sum + l.strength, 0)
  return {
    base,
    multiplier,
    matchingWars,
    leaders,
    leaderStrength,
    total: base * multiplier + leaderStrength,
    isModified: multiplier > 1 || leaderStrength > 0,
  }
}

// Forces sent to a later matching war will not fight unless every earlier active
// war in the series has a commander (§1.07.332). Reads the whole motion, since
// another of its measures may send or recall that commander
export function getMatchingWarWarning(
  measure: Measure,
  motionMeasures: Measure[],
  publicGameState: PublicGameState,
): string | null {
  const { wars, campaigns } = publicGameState
  const sendsForces = [
    "deploy forces",
    "reinforce proconsul",
    "replace proconsul",
  ].includes(measure.type)
  if (!sendsForces) return null

  const warId =
    measure.parameters.war ??
    campaigns.find((c) => c.id === measure.parameters.campaign)?.war
  const war = wars.find((w) => w.id === warId)
  if (!war) return null

  const deployedTo = motionMeasures
    .filter((m) => m.type === "deploy forces" && m.parameters.commander)
    .map((m) => m.parameters.war)
  const recalledFrom = motionMeasures
    .filter((m) => m.type === "recall forces" && m.parameters.recall_commander)
    .map((m) => m.parameters.campaign)

  const unprosecutedWars = getMatchingWars(war, wars).filter(
    (w) =>
      w.index < war.index &&
      !deployedTo.includes(w.id) &&
      !campaigns.some(
        (c) =>
          c.war === w.id &&
          c.commander &&
          !c.dissolved &&
          !recalledFrom.includes(c.id),
      ),
  )
  if (unprosecutedWars.length === 0) return null

  const earlierWars = formatList(unprosecutedWars.map((w) => `the ${w.name}`))
  return `A commander must also be sent to ${earlierWars}, or this force will not fight.`
}
