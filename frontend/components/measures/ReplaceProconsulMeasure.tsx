"use client"

import SelectCampaignField from "@/components/fields/SelectCampaignField"
import SelectForcesField from "@/components/fields/SelectForcesField"
import SelectSenatorField from "@/components/fields/SelectSenatorField"

import { unitListToString } from "@/helpers/forceLists"
import { type OptionRef } from "@/helpers/measureTypes"

import { type MeasureItemProps } from "../MeasureItem"

const ReplaceProconsulMeasure = ({
  measure,
  publicGameState,
  onUpdateParameters,
  disabled,
  disabledReason,
}: MeasureItemProps) => {
  const params = measure.parameters as {
    campaign?: number | null
    new_commander?: number | null
    master_of_horse?: number | null
    legion_ids?: number[] | null
    fleet_ids?: number[] | null
  }
  const options = measure.parameterOptions as {
    campaign?: OptionRef[]
    new_commander?: OptionRef[]
    legion_ids?: OptionRef[]
    fleet_ids?: OptionRef[]
  }

  const campaignId = params.campaign
  const campaign = campaignId
    ? publicGameState.campaigns.find((c) => c.id === campaignId && !c.dissolved)
    : null
  const war = campaign
    ? publicGameState.wars.find((w) => w.id === campaign.war)
    : null
  const oldCommander = campaign
    ? publicGameState.senators.find((s) => s.id === campaign.commander)
    : null

  const newCommander = params.new_commander
    ? publicGameState.senators.find((s) => s.id === params.new_commander)
    : null

  const isDictator = newCommander?.titles.includes("Dictator")
  const masterOfHorse = isDictator
    ? publicGameState.senators.find(
        (s) => s.alive && s.titles.includes("Master of Horse"),
      )
    : null

  const availableCampaigns = publicGameState.campaigns.filter((c) =>
    (options.campaign ?? []).some((o) => o.id === c.id),
  )

  const availableCommanders = publicGameState.senators.filter((s) =>
    (options.new_commander ?? []).some((o) => o.id === s.id),
  )

  const legionIds = params.legion_ids ?? []
  const fleetIds = params.fleet_ids ?? []
  const legions = publicGameState.legions
    .filter((l) => legionIds.includes(l.id))
    .sort((a, b) => a.number - b.number)
  const fleets = publicGameState.fleets
    .filter((f) => fleetIds.includes(f.id))
    .sort((a, b) => a.number - b.number)

  const availableLegions = publicGameState.legions.filter((l) =>
    (options.legion_ids ?? []).some((o) => o.id === l.id),
  )
  const availableFleets = publicGameState.fleets.filter((f) =>
    (options.fleet_ids ?? []).some((o) => o.id === f.id),
  )

  const updateParam = (key: string, value: unknown) => {
    onUpdateParameters?.({ ...params, [key]: value })
  }

  const renderCampaign = () => {
    if (onUpdateParameters || disabled) {
      return (
        <SelectCampaignField
          variant="inline"
          value={params.campaign}
          campaigns={availableCampaigns}
          optionRefs={options.campaign}
          onChange={(id) => {
            onUpdateParameters?.({
              ...params,
              campaign: id,
              new_commander: null,
              master_of_horse: null,
              legion_ids: [],
              fleet_ids: [],
            })
          }}
          disabled={disabled}
          disabledReason={disabledReason}
        />
      )
    }
    if (oldCommander) return oldCommander.displayName
    if (campaign) return campaign.displayName
    return <span className="text-neutral-400">a proconsul</span>
  }

  const renderNewCommander = () => {
    if (onUpdateParameters || disabled) {
      return (
        <>
          <SelectSenatorField
            variant="inline"
            value={params.new_commander}
            senators={availableCommanders}
            factions={publicGameState.factions}
            optionRefs={options.new_commander}
            onChange={(id) => updateParam("new_commander", id)}
            disabled={disabled}
            disabledReason={disabledReason}
          />
          {isDictator && masterOfHorse && ` and ${masterOfHorse.displayName}`}
        </>
      )
    }
    if (newCommander) {
      return (
        <>
          {newCommander.displayName}
          {isDictator && masterOfHorse && ` and ${masterOfHorse.displayName}`}
        </>
      )
    }
    return <span className="text-neutral-400">a commander</span>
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
    return unitListToString(legions, fleets).replace(" ", " additional ")
  }

  // Additional forces are optional when replacing a proconsul (§1.09.644)
  const isEditable = onUpdateParameters || disabled
  const showUnits = isEditable || legions.length > 0 || fleets.length > 0

  return (
    <span>
      Relieve {renderCampaign()} of command
      {war && ` in the ${war.name}`}, replacing him with {renderNewCommander()}
      {showUnits && (
        <>
          {" "}
          and sending {isEditable && "additional "}
          {renderUnits()}
        </>
      )}
    </span>
  )
}

export default ReplaceProconsulMeasure
