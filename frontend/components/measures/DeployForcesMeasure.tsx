"use client"

import Fleet from "@/classes/Fleet"
import Legion from "@/classes/Legion"
import { forceListToString } from "@/helpers/forceLists"

import SelectForcesField from "@/components/fields/SelectForcesField"
import SelectSenatorField from "@/components/fields/SelectSenatorField"
import SelectWarField from "@/components/fields/SelectWarField"

import { type MeasureItemProps } from "../MeasureItem"

function unitListToString(legions: Legion[], fleets: Fleet[]): string {
  const parts: string[] = []
  if (legions.length > 0) {
    const names = forceListToString(legions)
    parts.push(
      `${legions.length} ${legions.length === 1 ? "legion" : "legions"} (${names})`,
    )
  }
  if (fleets.length > 0) {
    const names = forceListToString(fleets)
    parts.push(
      `${fleets.length} ${fleets.length === 1 ? "fleet" : "fleets"} (${names})`,
    )
  }
  return parts.join(" and ")
}

interface OptionRef {
  id: number
  object_class: string
}

const DeployForcesMeasure = ({
  measure,
  publicGameState,
  onRemove,
  onUpdateParameters,
  disabled,
  disabledReason,
}: MeasureItemProps) => {
  const params = measure.parameters as {
    commander?: number | null
    war?: number | null
    legion_ids?: number[] | null
    fleet_ids?: number[] | null
  }
  const options = measure.parameterOptions as {
    commander?: OptionRef[]
    war?: OptionRef[]
    legion_ids?: OptionRef[]
    fleet_ids?: OptionRef[]
  }

  const commander = params.commander
    ? publicGameState.senators.find((s) => s.id === params.commander)
    : null
  const war = params.war
    ? publicGameState.wars.find((w) => w.id === params.war)
    : null

  const isDictator = commander?.titles.includes("Dictator")
  const masterOfHorse = isDictator
    ? publicGameState.senators.find(
        (s) => s.alive && s.titles.includes("Master of Horse"),
      )
    : null

  const legionIds = params.legion_ids ?? []
  const fleetIds = params.fleet_ids ?? []
  const legions = publicGameState.legions
    .filter((l) => legionIds.includes(l.id))
    .sort((a, b) => a.number - b.number)
  const fleets = publicGameState.fleets
    .filter((f) => fleetIds.includes(f.id))
    .sort((a, b) => a.number - b.number)

  const availableCommanders = publicGameState.senators.filter((s) =>
    (options.commander ?? []).some((o) => o.id === s.id),
  )
  const availableWars = publicGameState.wars.filter((w) =>
    (options.war ?? []).some((o) => o.id === w.id),
  )
  const availableLegions = publicGameState.legions.filter((l) =>
    (options.legion_ids ?? []).some((o) => o.id === l.id),
  )
  const availableFleets = publicGameState.fleets.filter((f) =>
    (options.fleet_ids ?? []).some((o) => o.id === f.id),
  )

  const updateParam = (key: string, value: unknown) => {
    onUpdateParameters?.({ ...params, [key]: value })
  }

  const renderCommander = () => {
    if (onUpdateParameters || disabled) {
      return (
        <>
          <SelectSenatorField
            variant="inline"
            value={params.commander}
            senators={availableCommanders}
            factions={publicGameState.factions}
            onChange={(id) => updateParam("commander", id)}
            disabled={disabled}
            disabledReason={disabledReason}
          />
          {isDictator && masterOfHorse && ` and ${masterOfHorse.displayName}`}
        </>
      )
    }
    if (commander) {
      return (
        <>
          {commander.displayName}
          {isDictator && masterOfHorse && ` and ${masterOfHorse.displayName}`}
        </>
      )
    }
    return <span className="text-neutral-400">someone</span>
  }

  const renderUnits = () => {
    if (onUpdateParameters || disabled) {
      return (
        <SelectForcesField
          variant="inline"
          legionIds={legionIds}
          fleetIds={fleetIds}
          availableLegions={availableLegions}
          availableFleets={availableFleets}
          onChange={(newLegionIds, newFleetIds) => {
            onUpdateParameters?.({
              ...params,
              legion_ids: newLegionIds,
              fleet_ids: newFleetIds,
            })
          }}
          disabled={disabled}
          disabledReason={disabledReason}
        />
      )
    }
    if (legions.length > 0 || fleets.length > 0)
      return unitListToString(legions, fleets)
    return <span className="text-neutral-400">forces</span>
  }

  const renderWar = () => {
    if (onUpdateParameters || disabled) {
      return (
        <SelectWarField
          variant="inline"
          value={params.war}
          wars={availableWars}
          onChange={(id) => updateParam("war", id)}
          disabled={disabled}
          disabledReason={disabledReason}
        />
      )
    }
    if (war) return war.name
    return <span className="text-neutral-400">a war</span>
  }

  return (
    <span>
      Deploy {renderCommander()} with {renderUnits()} to the {renderWar()}
    </span>
  )
}

export default DeployForcesMeasure
