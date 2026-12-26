"use client"

import SelectSenatorField from "@/components/fields/SelectSenatorField"

import { type OptionRef } from "@/helpers/measureTypes"

import { type MeasureItemProps } from "../MeasureItem"

const SpecialMajorProsecutionMeasure = ({
  measure,
  publicGameState,
  onUpdateParameters,
  disabled,
  disabledReason,
}: MeasureItemProps) => {
  const params = measure.parameters as {
    accused?: number | null
  }
  const options = measure.parameterOptions as {
    accused?: OptionRef[]
  }

  const accused = params.accused
    ? publicGameState.senators.find((s) => s.id === params.accused)
    : null

  const availableAccused = publicGameState.senators.filter((s) =>
    (options.accused ?? []).some((o) => o.id === s.id),
  )

  const renderAccused = () => {
    if (onUpdateParameters || disabled) {
      return (
        <SelectSenatorField
          variant="inline"
          value={params.accused}
          senators={availableAccused}
          factions={publicGameState.factions}
          optionRefs={options.accused}
          onChange={(id) => onUpdateParameters?.({ ...params, accused: id })}
          disabled={disabled}
          disabledReason={disabledReason}
        />
      )
    }
    if (accused) return accused.displayName
    return <span className="text-neutral-400">a senator</span>
  }

  return (
    <span>
      Prosecute {renderAccused()} for major corruption in office
    </span>
  )
}

export default SpecialMajorProsecutionMeasure
