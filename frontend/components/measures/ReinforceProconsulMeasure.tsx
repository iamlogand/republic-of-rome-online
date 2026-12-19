"use client"

import Fleet from "@/classes/Fleet"
import Legion from "@/classes/Legion"
import { forceListToString } from "@/helpers/forceLists"

import SelectCampaignField from "@/components/fields/SelectCampaignField"
import SelectForcesField from "@/components/fields/SelectForcesField"

import { type MeasureItemProps } from "../MeasureItem"

interface OptionRef {
  id: number
  object_class: string
}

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

const ReinforceProconsulMeasure = ({
  measure,
  publicGameState,
  onUpdateParameters,
  disabled,
  disabledReason,
}: MeasureItemProps) => {
  const params = measure.parameters as {
    campaign?: number | null
    legion_ids?: number[] | null
    fleet_ids?: number[] | null
  }
  const options = measure.parameterOptions as {
    campaign?: OptionRef[]
    legion_ids?: OptionRef[]
    fleet_ids?: OptionRef[]
  }

  const campaignId = params.campaign
  const legionIds = params.legion_ids ?? []
  const fleetIds = params.fleet_ids ?? []

  const campaign = campaignId
    ? publicGameState.campaigns.find((c) => c.id === campaignId)
    : null
  const war = campaign
    ? publicGameState.wars.find((w) => w.id === campaign.war)
    : null

  const legions = publicGameState.legions
    .filter((l) => legionIds.includes(l.id))
    .sort((a, b) => a.number - b.number)
  const fleets = publicGameState.fleets
    .filter((f) => fleetIds.includes(f.id))
    .sort((a, b) => a.number - b.number)

  const availableCampaigns = publicGameState.campaigns.filter((c) =>
    (options.campaign ?? []).some((o) => o.id === c.id),
  )

  const availableLegions = publicGameState.legions.filter((l) =>
    (options.legion_ids ?? []).some((o) => o.id === l.id),
  )
  const availableFleets = publicGameState.fleets.filter((f) =>
    (options.fleet_ids ?? []).some((o) => o.id === f.id),
  )

  const renderCampaign = () => {
    if (onUpdateParameters || disabled) {
      return (
        <SelectCampaignField
          variant="inline"
          value={params.campaign}
          campaigns={availableCampaigns}
          onChange={(id) => {
            onUpdateParameters?.({
              ...params,
              campaign: id,
              legion_ids: [],
              fleet_ids: [],
            })
          }}
          disabled={disabled}
          disabledReason={disabledReason}
        />
      )
    }
    if (campaign) return campaign.displayName
    return <span className="text-neutral-400">a campaign</span>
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

  return (
    <span>
      Reinforce {renderCampaign()} with {renderUnits()}
      {war && ` in the ${war.name}`}
    </span>
  )
}

export default ReinforceProconsulMeasure
