"use client"

import SelectSenatorField from "@/components/fields/SelectSenatorField"
import { type OptionRef } from "@/helpers/measureTypes"

import { type MeasureItemProps } from "../MeasureItem"

const MajorProsecutionMeasure = ({
  measure,
  publicGameState,
  onUpdateParameters,
  disabled,
  disabledReason,
}: MeasureItemProps) => {
  const params = measure.parameters as {
    accused?: number | null
    prosecutor?: number | null
  }
  const options = measure.parameterOptions as {
    accused?: OptionRef[]
    prosecutor?: OptionRef[]
  }

  const accused = params.accused
    ? publicGameState.senators.find((s) => s.id === params.accused)
    : null
  const prosecutor = params.prosecutor
    ? publicGameState.senators.find((s) => s.id === params.prosecutor)
    : null

  const availableAccused = publicGameState.senators.filter((s) =>
    (options.accused ?? []).some((o) => o.id === s.id),
  )
  const prosecutors = publicGameState.senators.filter((s) =>
    (options.prosecutor ?? []).some((o) => o.id === s.id),
  )

  const updateParam = (key: string, value: unknown) => {
    onUpdateParameters?.({ ...params, [key]: value })
  }

  const renderSenator = (
    slot: "accused" | "prosecutor",
    senator: typeof accused,
    senatorList: typeof availableAccused,
    optionRefs: OptionRef[],
    placeholder: string,
  ) => {
    if (onUpdateParameters || disabled) {
      return (
        <SelectSenatorField
          variant="inline"
          value={params[slot]}
          senators={senatorList}
          factions={publicGameState.factions}
          optionRefs={optionRefs.length > 0 ? optionRefs : undefined}
          onChange={(id) => updateParam(slot, id)}
          disabled={disabled}
          disabledReason={disabledReason}
        />
      )
    }
    if (senator) return senator.displayName
    return <span className="text-neutral-400">{placeholder}</span>
  }

  return (
    <span>
      Prosecute{" "}
      {renderSenator("accused", accused, availableAccused, [], "a senator")} for
      major corruption in office, with{" "}
      {renderSenator(
        "prosecutor",
        prosecutor,
        prosecutors,
        options.prosecutor ?? [],
        "a Prosecutor",
      )}{" "}
      as Prosecutor
    </span>
  )
}

export default MajorProsecutionMeasure
