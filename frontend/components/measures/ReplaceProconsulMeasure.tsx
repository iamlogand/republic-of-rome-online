"use client"

import SelectCampaignField from "@/components/fields/SelectCampaignField"
import SelectSenatorField from "@/components/fields/SelectSenatorField"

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
  }
  const options = measure.parameterOptions as {
    campaign?: OptionRef[]
    new_commander?: OptionRef[]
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

  return (
    <span>
      Replace {renderCampaign()} with {renderNewCommander()}
      {war && ` in the ${war.name}`}
    </span>
  )
}

export default ReplaceProconsulMeasure
