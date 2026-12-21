"use client"

import SelectLandBillField from "@/components/fields/SelectLandBillField"
import SelectSenatorField from "@/components/fields/SelectSenatorField"

import { type OptionRef } from "@/helpers/measureTypes"

import { type MeasureItemProps } from "../MeasureItem"

interface BillTypeOptionRef {
  id: string
  name: string
  sponsor_popularity_required: number
}

const RepealLandBillMeasure = ({
  measure,
  publicGameState,
  onUpdateParameters,
  disabled,
  disabledReason,
}: MeasureItemProps) => {
  const params = measure.parameters as {
    bill_type?: string | null
    sponsor?: number | null
  }
  const options = measure.parameterOptions as {
    bill_type?: BillTypeOptionRef[]
    sponsor?: OptionRef[]
  }

  const sponsor = params.sponsor
    ? publicGameState.senators.find((s) => s.id === params.sponsor)
    : null

  const sponsors = publicGameState.senators.filter((s) =>
    (options.sponsor ?? []).some((o) => o.id === s.id),
  )

  const availableBillTypes = options.bill_type ?? []

  const updateParam = (key: string, value: unknown) => {
    onUpdateParameters?.({ ...params, [key]: value })
  }

  const renderBillType = () => {
    if (onUpdateParameters || disabled) {
      return (
        <SelectLandBillField
          variant="inline"
          value={params.bill_type}
          billTypes={availableBillTypes}
          onChange={(id) => updateParam("bill_type", id)}
          disabled={disabled}
          disabledReason={disabledReason}
        />
      )
    }
    if (params.bill_type) return `type ${params.bill_type}`
    return <span className="text-neutral-400">a type</span>
  }

  const renderSponsor = () => {
    if (onUpdateParameters || disabled) {
      return (
        <SelectSenatorField
          variant="inline"
          value={params.sponsor}
          senators={sponsors}
          factions={publicGameState.factions}
          optionRefs={options.sponsor ?? []}
          onChange={(id) => updateParam("sponsor", id)}
          disabled={disabled}
          disabledReason={disabledReason}
        />
      )
    }
    if (sponsor) return sponsor.displayName
    return <span className="text-neutral-400">a sponsor</span>
  }

  return (
    <span>
      Repeal {renderBillType()} land bill sponsored by {renderSponsor()}
    </span>
  )
}

export default RepealLandBillMeasure
