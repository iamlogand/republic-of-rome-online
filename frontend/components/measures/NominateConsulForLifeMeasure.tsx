"use client"

import SelectSenatorField from "@/components/fields/SelectSenatorField"

import { type OptionRef } from "@/helpers/measureTypes"

import { type MeasureItemProps } from "../MeasureItem"

const NominateConsulForLifeMeasure = ({
  measure,
  publicGameState,
  onUpdateParameters,
  disabled,
  disabledReason,
}: MeasureItemProps) => {
  const params = measure.parameters as {
    senator?: number | null
  }
  const options = measure.parameterOptions as {
    senator?: OptionRef[]
  }

  const senator = params.senator
    ? publicGameState.senators.find((s) => s.id === params.senator)
    : null

  const senators = publicGameState.senators.filter((s) =>
    (options.senator ?? []).some((o) => o.id === s.id),
  )

  const renderSenator = () => {
    if (onUpdateParameters || disabled) {
      return (
        <SelectSenatorField
          variant="inline"
          value={params.senator}
          senators={senators}
          factions={publicGameState.factions}
          optionRefs={options.senator ?? []}
          onChange={(id) => onUpdateParameters?.({ ...params, senator: id })}
          disabled={disabled}
          disabledReason={disabledReason}
        />
      )
    }
    if (senator) return senator.displayName
    return <span className="text-neutral-400">a senator</span>
  }

  return (
    <span>
      Nominate {renderSenator()} as Consul for Life
    </span>
  )
}

export default NominateConsulForLifeMeasure
