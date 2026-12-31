"use client"

import SelectLandBillField from "@/components/fields/SelectLandBillField"
import SelectSenatorField from "@/components/fields/SelectSenatorField"
import { type OptionRef } from "@/helpers/measureTypes"

import { type MeasureItemProps } from "../MeasureItem"

interface BillTypeOptionRef {
  id: string
  name: string
}

const PassLandBillMeasure = ({
  measure,
  publicGameState,
  onUpdateParameters,
  disabled,
  disabledReason,
}: MeasureItemProps) => {
  const params = measure.parameters as {
    bill_type?: string | null
    sponsor?: number | null
    cosponsor?: number | null
  }
  const options = measure.parameterOptions as {
    bill_type?: BillTypeOptionRef[]
    sponsor?: OptionRef[]
    cosponsor?: OptionRef[]
  }

  const sponsor = params.sponsor
    ? publicGameState.senators.find((s) => s.id === params.sponsor)
    : null
  const cosponsor = params.cosponsor
    ? publicGameState.senators.find((s) => s.id === params.cosponsor)
    : null

  const sponsors = publicGameState.senators.filter((s) =>
    (options.sponsor ?? []).some((o) => o.id === s.id),
  )
  const cosponsors = publicGameState.senators.filter((s) =>
    (options.cosponsor ?? []).some((o) => o.id === s.id),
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
    if (params.bill_type) return `Type ${params.bill_type}`
    return <span className="text-neutral-400">a type</span>
  }

  const renderSenator = (
    slot: "sponsor" | "cosponsor",
    senator: typeof sponsor,
    senatorList: typeof sponsors,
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
          optionRefs={optionRefs}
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
      Pass {renderBillType()} Land Bill sponsored by{" "}
      {renderSenator(
        "sponsor",
        sponsor,
        sponsors,
        options.sponsor ?? [],
        "a Sponsor",
      )}{" "}
      and co-sponsored by{" "}
      {renderSenator(
        "cosponsor",
        cosponsor,
        cosponsors,
        options.cosponsor ?? [],
        "a Co-sponsor",
      )}
    </span>
  )
}

export default PassLandBillMeasure
