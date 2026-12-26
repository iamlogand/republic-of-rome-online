"use client"

import SelectProvinceField from "@/components/fields/SelectProvinceField"
import SelectSenatorField from "@/components/fields/SelectSenatorField"

import { type OptionRef } from "@/helpers/measureTypes"

import { type MeasureItemProps } from "../MeasureItem"

const ElectGovernorMeasure = ({
  measure,
  publicGameState,
  onUpdateParameters,
  disabled,
  disabledReason,
}: MeasureItemProps) => {
  const params = measure.parameters as {
    province?: number | null
    senator?: number | null
  }
  const options = measure.parameterOptions as {
    province?: OptionRef[]
    senator?: OptionRef[]
  }

  const province = params.province
    ? publicGameState.provinces.find((p) => p.id === params.province)
    : null
  const senator = params.senator
    ? publicGameState.senators.find((s) => s.id === params.senator)
    : null

  const availableProvinces = publicGameState.provinces.filter((p) =>
    (options.province ?? []).some((o) => o.id === p.id),
  )
  const availableSenators = publicGameState.senators.filter((s) =>
    (options.senator ?? []).some((o) => o.id === s.id),
  )

  const updateParam = (key: string, value: unknown) => {
    onUpdateParameters?.({ ...params, [key]: value })
  }

  const renderSenator = () => {
    if (onUpdateParameters || disabled) {
      return (
        <SelectSenatorField
          variant="inline"
          value={params.senator}
          senators={availableSenators}
          factions={publicGameState.factions}
          optionRefs={options.senator ?? []}
          onChange={(id) => updateParam("senator", id)}
          disabled={disabled}
          disabledReason={disabledReason}
        />
      )
    }
    if (senator) return senator.displayName
    return <span className="text-neutral-400">a senator</span>
  }

  const renderProvince = () => {
    if (onUpdateParameters || disabled) {
      return (
        <SelectProvinceField
          variant="inline"
          value={params.province}
          provinces={availableProvinces}
          optionRefs={options.province}
          onChange={(id) => updateParam("province", id)}
          disabled={disabled}
          disabledReason={disabledReason}
        />
      )
    }
    if (province) return province.name
    return <span className="text-neutral-400">a province</span>
  }

  return (
    <span>
      Elect {renderSenator()} as governor of {renderProvince()}
    </span>
  )
}

export default ElectGovernorMeasure
