"use client"

import SelectConcessionField from "@/components/fields/SelectConcessionField"
import SelectSenatorField from "@/components/fields/SelectSenatorField"

import { type OptionRef } from "@/helpers/measureTypes"

import { type MeasureItemProps } from "../MeasureItem"

interface ConcessionOptionRef {
  id: string
  name: string
}

const AwardConcessionMeasure = ({
  measure,
  publicGameState,
  onUpdateParameters,
  disabled,
  disabledReason,
}: MeasureItemProps) => {
  const params = measure.parameters as {
    concession?: string | null
    senator?: number | null
  }
  const options = measure.parameterOptions as {
    concession?: ConcessionOptionRef[]
    senator?: OptionRef[]
  }

  const senator = params.senator
    ? publicGameState.senators.find((s) => s.id === params.senator)
    : null

  const senators = publicGameState.senators.filter((s) =>
    (options.senator ?? []).some((o) => o.id === s.id),
  )

  const availableConcessions = options.concession ?? []

  const updateParam = (key: string, value: unknown) => {
    onUpdateParameters?.({ ...params, [key]: value })
  }

  const renderConcession = () => {
    if (onUpdateParameters || disabled) {
      return (
        <SelectConcessionField
          variant="inline"
          value={params.concession}
          concessions={availableConcessions}
          onChange={(id) => updateParam("concession", id)}
          disabled={disabled}
          disabledReason={disabledReason}
        />
      )
    }
    if (params.concession) return params.concession
    return <span className="text-neutral-400">a concession</span>
  }

  const renderSenator = () => {
    if (onUpdateParameters || disabled) {
      return (
        <SelectSenatorField
          variant="inline"
          value={params.senator}
          senators={senators}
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

  return (
    <span>
      Award the {renderConcession()} concession to {renderSenator()}
    </span>
  )
}

export default AwardConcessionMeasure
