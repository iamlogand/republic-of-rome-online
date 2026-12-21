import Fleet from "@/classes/Fleet"
import Legion from "@/classes/Legion"
import PublicGameState from "@/classes/PublicGameState"
import { formatList } from "@/helpers/text"

// Constants matching backend
const CONSUL_FOR_LIFE_PREFIX = "Elect Consul for Life "
const REJECT_RHODIAN_ALLIANCE_PROPOSAL = "Reject the Rhodian alliance"

// Port of backend unit_lists.py: unit_list_to_string_inner
function unitListToStringInner(items: (Legion | Fleet)[]): string {
  if (items.length === 0) return ""

  const groups: (Legion | Fleet)[][] = [[items[0]]]
  for (const item of items.slice(1)) {
    const lastGroup = groups[groups.length - 1]
    if (item.number === lastGroup[lastGroup.length - 1].number + 1) {
      lastGroup.push(item)
    } else {
      groups.push([item])
    }
  }

  const groupNames: string[] = []
  for (const group of groups) {
    if (group.length === 1) {
      groupNames.push(group[0].name)
    } else if (group.length === 2) {
      groupNames.push(group[0].name)
      groupNames.push(group[1].name)
    } else {
      groupNames.push(`${group[0].name}\u2013${group[group.length - 1].name}`)
    }
  }

  return formatList(groupNames)
}

// Port of backend unit_lists.py: unit_list_to_string
function unitListToString(legions: Legion[], fleets: Fleet[]): string {
  let text = ""
  if (legions.length > 0) {
    const names = unitListToStringInner(legions)
    text += `${legions.length} ${legions.length === 1 ? "legion" : "legions"} (${names})`
  }
  if (legions.length > 0 && fleets.length > 0) {
    text += " and "
  }
  if (fleets.length > 0) {
    const names = unitListToStringInner(fleets)
    text += `${fleets.length} ${fleets.length === 1 ? "fleet" : "fleets"} (${names})`
  }
  return text
}

const TBD = "[TBD]"

export function getMeasureDescription(
  type: string,
  parameters: Record<string, unknown>,
  pgs: PublicGameState,
): string | null {
  // Name resolvers — return [TBD] when parameter is missing or entity not found
  const senatorName = (id: unknown) =>
    pgs.senators.find((s) => s.id === id)?.displayName ?? TBD
  const warName = (id: unknown) =>
    pgs.wars.find((w) => w.id === id)?.name ?? TBD
  const provinceName = (id: unknown) =>
    pgs.provinces.find((p) => p.id === id)?.name ?? TBD

  // Object resolvers — still needed where we use fields beyond the name
  const senator = (id: unknown) =>
    pgs.senators.find((s) => s.id === id) ?? null
  const campaign = (id: unknown) =>
    pgs.campaigns.find((c) => c.id === id) ?? null
  const legions = (ids: number[]) =>
    pgs.legions
      .filter((l) => ids.includes(l.id))
      .sort((a, b) => a.number - b.number)
  const fleets = (ids: number[]) =>
    pgs.fleets
      .filter((f) => ids.includes(f.id))
      .sort((a, b) => a.number - b.number)

  switch (type) {
    case "reject Rhodian alliance":
      return REJECT_RHODIAN_ALLIANCE_PROPOSAL

    case "raise forces": {
      const legionCount = (parameters.legion_count as number) ?? 0
      const fleetCount = (parameters.fleet_count as number) ?? 0
      const parts: string[] = []
      if (legionCount > 0)
        parts.push(`${legionCount} ${legionCount === 1 ? "legion" : "legions"}`)
      if (fleetCount > 0)
        parts.push(`${fleetCount} ${fleetCount === 1 ? "fleet" : "fleets"}`)
      return `Raise ${parts.length > 0 ? parts.join(" and ") : TBD}`
    }

    case "elect censor":
      return `Elect Censor ${senatorName(parameters.senator)}`

    case "elect dictator":
      return `Elect Dictator ${senatorName(parameters.senator)}`

    case "nominate consul for life":
      return `${CONSUL_FOR_LIFE_PREFIX}${senatorName(parameters.senator)}`

    case "minor prosecution": {
      const reason = (parameters.reason as string) ?? "corruption in office"
      return `Prosecute ${senatorName(parameters.accused)} for ${reason}`
    }

    case "special major prosecution": {
      const reason =
        (parameters.reason as string) ?? "major corruption in office"
      return `Prosecute ${senatorName(parameters.accused)} for ${reason}`
    }

    case "major prosecution":
      return `Prosecute ${senatorName(parameters.accused)} for major corruption in office`

    case "award concession": {
      const concession = (parameters.concession as string) ?? TBD
      return `Award the ${concession} concession to ${senatorName(parameters.senator)}`
    }

    case "elect consuls": {
      const names = [
        senatorName(parameters.consul_1),
        senatorName(parameters.consul_2),
      ].sort()
      return `Elect consuls ${names[0]} and ${names[1]}`
    }

    case "pass land bill": {
      const billType = parameters.bill_type ?? TBD
      return `Pass type ${billType} land bill sponsored by ${senatorName(parameters.sponsor)} and co-sponsored by ${senatorName(parameters.cosponsor)}`
    }

    case "repeal land bill": {
      const billType = parameters.bill_type ?? TBD
      return `Repeal type ${billType} land bill sponsored by ${senatorName(parameters.sponsor)}`
    }

    case "elect governor": {
      const pairings = parameters.pairings as
        | { province: number; senator: number }[]
        | undefined
      if (!pairings || pairings.length === 0) return `Elect governor of ${TBD}`
      const resolved = pairings.map((pairing) => ({
        provinceName: provinceName(pairing.province),
        senatorName: senatorName(pairing.senator),
      }))
      const sorted = [...resolved].sort((a, b) =>
        a.provinceName.localeCompare(b.provinceName),
      )
      const prefix =
        sorted.length === 1 ? "Elect governor of " : "Elect governors of "
      const body = sorted
        .map((r) => `${r.provinceName}: ${r.senatorName}`)
        .join(" and ")
      return `${prefix}${body}`
    }

    case "disband forces": {
      const legionIds = (parameters.legion_ids as number[]) ?? []
      const fleetIds = (parameters.fleet_ids as number[]) ?? []
      const units =
        legionIds.length > 0 || fleetIds.length > 0
          ? unitListToString(legions(legionIds), fleets(fleetIds))
          : TBD
      return `Disband ${units}`
    }

    case "deploy forces": {
      const commander = senator(parameters.commander)
      const legionIds = (parameters.legion_ids as number[]) ?? []
      const fleetIds = (parameters.fleet_ids as number[]) ?? []
      const ls = legions(legionIds)
      const fs = fleets(fleetIds)

      let proposal = `Deploy ${commander?.displayName ?? TBD}`
      if (commander?.titles.includes("dictator")) {
        const masterOfHorse = pgs.senators.find((s) =>
          s.titles.includes("master of horse"),
        )
        if (masterOfHorse) proposal += ` and ${masterOfHorse.displayName}`
      }
      if (ls.length > 0 || fs.length > 0) {
        proposal += ` with command of ${unitListToString(ls, fs)}`
      }
      proposal += ` to the ${warName(parameters.war)}`
      return proposal
    }

    case "reinforce proconsul": {
      const c = campaign(parameters.campaign)
      const legionIds = (parameters.legion_ids as number[]) ?? []
      const fleetIds = (parameters.fleet_ids as number[]) ?? []
      const ls = legions(legionIds)
      const fs = fleets(fleetIds)
      const units =
        ls.length > 0 || fs.length > 0 ? unitListToString(ls, fs) : TBD
      const campaignName = c?.displayName ?? TBD
      const wName = c ? warName(c.war) : TBD
      return `Reinforce ${campaignName} with ${units} in the ${wName}`
    }

    case "recall forces": {
      const c = campaign(parameters.campaign)
      const recallCommander = (parameters.recall_commander as boolean) ?? false
      const legionIds = (parameters.legion_ids as number[]) ?? []
      const fleetIds = (parameters.fleet_ids as number[]) ?? []
      const ls = legions(legionIds)
      const fs = fleets(fleetIds)

      const commander =
        recallCommander && c?.commander ? senator(c.commander) : null

      let proposal = "Recall"
      if (commander) {
        proposal += ` ${commander.displayName}`
        if (ls.length > 0 && fs.length > 0) proposal += ","
        else if (ls.length > 0 || fs.length > 0) proposal += " and"
      }
      if (ls.length > 0 || fs.length > 0) {
        proposal += ` ${unitListToString(ls, fs)}`
      }
      proposal += " from"
      if (c && !c.commander) proposal += " the"
      proposal += ` ${c?.displayName ?? TBD} in the ${c ? warName(c.war) : TBD}`
      return proposal
    }

    case "replace proconsul": {
      const c = campaign(parameters.campaign)
      const newCommander = senator(parameters.new_commander)
      const oldCommanderName = c?.commander
        ? senatorName(c.commander)
        : "commander"
      const wName = c ? warName(c.war) : TBD

      let proposal = `Replace ${oldCommanderName}`
      const newName = newCommander?.displayName ?? TBD
      if (newCommander?.titles.includes("dictator")) {
        const masterOfHorse = pgs.senators.find((s) =>
          s.titles.includes("master of horse"),
        )
        proposal += masterOfHorse
          ? ` with ${newName} and ${masterOfHorse.displayName}`
          : ` with ${newName}`
      } else {
        proposal += ` with ${newName}`
      }
      proposal += ` in the ${wName}`
      return proposal
    }

    default:
      return null
  }
}

export function getMotionDescription(
  motionId: number,
  measures: { motion: number; position: number; type: string; parameters: Record<string, unknown> }[],
  pgs: PublicGameState,
): string | null {
  const descriptions = measures
    .filter((m) => m.motion === motionId)
    .sort((a, b) => a.position - b.position)
    .map((m) => getMeasureDescription(m.type, m.parameters, pgs))
    .filter((d): d is string => typeof d === "string" && d !== "")
  return descriptions.length > 0 ? descriptions.join("; ") : null
}
