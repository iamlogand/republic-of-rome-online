"use client"

import { unitListToString } from "@/helpers/forceLists"
import { type OptionRef } from "@/helpers/measureTypes"

import SelectForcesField from "@/components/fields/SelectForcesField"
import SelectSenatorField from "@/components/fields/SelectSenatorField"
import SelectWarField from "@/components/fields/SelectWarField"

import { type MeasureItemProps } from "../MeasureItem"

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
            optionRefs={options.commander}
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
          optionRefs={{
            legion_ids: options.legion_ids,
            fleet_ids: options.fleet_ids,
          }}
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
    return unitListToString(legions, fleets)
  }

  const renderWar = () => {
    if (onUpdateParameters || disabled) {
      return (
        <SelectWarField
          variant="inline"
          value={params.war}
          wars={availableWars}
          optionRefs={options.war}
          onChange={(id) => updateParam("war", id)}
          disabled={disabled}
          disabledReason={disabledReason}
        />
      )
    }
    if (war) return war.name
    return <span className="text-neutral-400">a war</span>
  }

  // Forces already on the war can be taken over without adding any (§1.09.641)
  const showUnits =
    onUpdateParameters || disabled || legions.length > 0 || fleets.length > 0

  return (
    <span>
      Deploy {renderCommander()} {showUnits && <>with {renderUnits()} </>}
      to the {renderWar()}
    </span>
  )
}

export default DeployForcesMeasure
