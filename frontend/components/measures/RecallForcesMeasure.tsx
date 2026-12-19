"use client"

import Fleet from "@/classes/Fleet"
import Legion from "@/classes/Legion"
import Tooltip from "@/components/elements/Tooltip"
import SelectCampaignField from "@/components/fields/SelectCampaignField"
import SelectForcesField from "@/components/fields/SelectForcesField"
import { forceListToString } from "@/helpers/forceLists"

import { type MeasureItemProps } from "../MeasureItem"

interface OptionRef {
  id: number
  object_class: string
}

interface ForceOptionRef extends OptionRef {
  campaign_id: number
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

const RecallForcesMeasure = ({
  measure,
  publicGameState,
  onUpdateParameters,
  disabled,
  disabledReason,
}: MeasureItemProps) => {
  const params = measure.parameters as {
    campaign?: number | null
    recall_commander?: boolean | null
    legion_ids?: number[] | null
    fleet_ids?: number[] | null
  }
  const options = measure.parameterOptions as {
    campaign?: OptionRef[]
    legion_ids?: ForceOptionRef[]
    fleet_ids?: ForceOptionRef[]
  }

  const campaignId = params.campaign
  const recallCommander = params.recall_commander ?? false
  const legionIds = params.legion_ids ?? []
  const fleetIds = params.fleet_ids ?? []

  const campaign = campaignId
    ? publicGameState.campaigns.find((c) => c.id === campaignId)
    : null
  const war = campaign
    ? publicGameState.wars.find((w) => w.id === campaign.war)
    : null
  const commander = campaign
    ? publicGameState.senators.find((s) => s.id === campaign.commander)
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

  // Filter forces by selected campaign
  const availableLegions = publicGameState.legions.filter((l) =>
    (options.legion_ids ?? []).some(
      (o) => o.id === l.id && (!campaignId || o.campaign_id === campaignId),
    ),
  )
  const availableFleets = publicGameState.fleets.filter((f) =>
    (options.fleet_ids ?? []).some(
      (o) => o.id === f.id && (!campaignId || o.campaign_id === campaignId),
    ),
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
          onChange={(id) => {
            onUpdateParameters?.({
              ...params,
              campaign: id,
              recall_commander: null,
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

  const renderRecallCommander = () => {
    if (!(onUpdateParameters || disabled) || !campaign?.commander) return null

    const checkbox = (
      <label className="inline-flex items-center gap-1">
        <input
          type="checkbox"
          checked={recallCommander}
          onChange={(e) => {
            if (e.target.checked) {
              // When recalling commander, select all forces
              const allLegionIds = availableLegions.map((l) => l.id)
              const allFleetIds = availableFleets.map((f) => f.id)
              onUpdateParameters?.({
                ...params,
                recall_commander: true,
                legion_ids: allLegionIds,
                fleet_ids: allFleetIds,
              })
            } else {
              updateParam("recall_commander", false)
            }
          }}
          disabled={disabled}
        />
        Recall commander ({commander?.displayName})
      </label>
    )

    if (disabled && disabledReason) {
      return <Tooltip content={disabledReason}>{checkbox}</Tooltip>
    }
    return checkbox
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
    return null
  }

  if (!(onUpdateParameters || disabled)) {
    const parts: string[] = []
    if (recallCommander && commander) parts.push(commander.displayName)
    if (legions.length > 0 || fleets.length > 0)
      parts.push(unitListToString(legions, fleets))
    const what = parts.length > 0 ? parts.join(", ") : "forces"
    return (
      <span>
        Recall{" "}
        {parts.length > 0 ? (
          what
        ) : (
          <span className="text-neutral-400">{what}</span>
        )}{" "}
        from{" "}
        {campaign?.displayName ?? (
          <span className="text-neutral-400">a campaign</span>
        )}
        {war && ` in the ${war.name}`}
      </span>
    )
  }

  return (
    <div className="flex flex-col gap-1">
      <span>
        Recall from {renderCampaign()}
        {war && ` in the ${war.name}`}:
      </span>
      <div className="flex flex-col gap-1 pl-2">
        {renderRecallCommander()}
        <div>Forces: {renderUnits()}</div>
      </div>
    </div>
  )
}

export default RecallForcesMeasure
