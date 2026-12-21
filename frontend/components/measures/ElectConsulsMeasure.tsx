"use client"

import SelectSenatorField from "@/components/fields/SelectSenatorField"

import { type OptionRef } from "@/helpers/measureTypes"

import { type MeasureItemProps } from "../MeasureItem"

const ElectConsulsMeasure = ({
  measure,
  publicGameState,
  onUpdateParameters,
  disabled,
  disabledReason,
}: MeasureItemProps) => {
  const params = measure.parameters as {
    consul_1?: number | null
    consul_2?: number | null
  }
  const options = measure.parameterOptions as {
    consul_1?: OptionRef[]
    consul_2?: OptionRef[]
  }

  const consul1 = params.consul_1
    ? publicGameState.senators.find((s) => s.id === params.consul_1)
    : null
  const consul2 = params.consul_2
    ? publicGameState.senators.find((s) => s.id === params.consul_2)
    : null

  const senators1 = publicGameState.senators.filter((s) =>
    (options.consul_1 ?? []).some((o) => o.id === s.id),
  )
  const senators2 = publicGameState.senators.filter((s) =>
    (options.consul_2 ?? []).some((o) => o.id === s.id),
  )

  const updateParam = (key: string, value: unknown) => {
    onUpdateParameters?.({ ...params, [key]: value })
  }

  const renderConsul = (
    slot: "consul_1" | "consul_2",
    senator: typeof consul1,
    senators: typeof senators1,
    optionRefs: OptionRef[],
  ) => {
    if (onUpdateParameters || disabled) {
      return (
        <SelectSenatorField
          variant="inline"
          value={params[slot]}
          senators={senators}
          factions={publicGameState.factions}
          optionRefs={optionRefs}
          onChange={(id) => updateParam(slot, id)}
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
      Elect {renderConsul("consul_1", consul1, senators1, options.consul_1 ?? [])} and{" "}
      {renderConsul("consul_2", consul2, senators2, options.consul_2 ?? [])} as the new Consuls
    </span>
  )
}

export default ElectConsulsMeasure
