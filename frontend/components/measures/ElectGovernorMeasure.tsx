"use client"

import { FaPlus, FaTrash } from "react-icons/fa"

import SelectProvinceField from "@/components/fields/SelectProvinceField"
import SelectSenatorField from "@/components/fields/SelectSenatorField"

import { type OptionRef } from "@/helpers/measureTypes"

import { type MeasureItemProps } from "../MeasureItem"

interface Pairing {
  province?: number | null
  senator?: number | null
}

const ElectGovernorMeasure = ({
  measure,
  publicGameState,
  onUpdateParameters,
  disabled,
  disabledReason,
}: MeasureItemProps) => {
  const params = measure.parameters as {
    pairings?: Pairing[] | null
  }
  const options = measure.parameterOptions as {
    province?: OptionRef[]
    senator?: OptionRef[]
  }

  const pairings = params.pairings ?? []

  const availableProvinces = publicGameState.provinces.filter((p) =>
    (options.province ?? []).some((o) => o.id === p.id),
  )

  const availableSenators = publicGameState.senators.filter((s) =>
    (options.senator ?? []).some((o) => o.id === s.id),
  )

  const updatePairings = (newPairings: Pairing[]) => {
    onUpdateParameters?.({ ...params, pairings: newPairings })
  }

  const addPairing = () => {
    updatePairings([...pairings, { province: null, senator: null }])
  }

  const removePairing = (index: number) => {
    updatePairings(pairings.filter((_, i) => i !== index))
  }

  const updatePairing = (index: number, key: "province" | "senator", value: unknown) => {
    const newPairings = pairings.map((p, i) =>
      i === index ? { ...p, [key]: value } : p,
    )
    updatePairings(newPairings)
  }

  if (!(onUpdateParameters || disabled)) {
    if (pairings.length === 0) {
      return (
        <span>
          Elect governors for{" "}
          <span className="text-neutral-400">provinces</span>
        </span>
      )
    }

    const descriptions = pairings.map((pairing, i) => {
      const province = pairing.province
        ? publicGameState.provinces.find((p) => p.id === pairing.province)
        : null
      const senator = pairing.senator
        ? publicGameState.senators.find((s) => s.id === pairing.senator)
        : null
      return (
        <span key={i}>
          {senator?.displayName ?? "?"} to {province?.name ?? "?"}
        </span>
      )
    })

    return (
      <span>
        Elect{" "}
        {descriptions.map((d, i) => (
          <span key={i}>
            {i > 0 && (i === descriptions.length - 1 ? " and " : ", ")}
            {d}
          </span>
        ))}
        {" "}as governor{pairings.length > 1 ? "s" : ""}
      </span>
    )
  }

  // Used provinces in other pairings (to prevent selecting same province twice)
  const usedProvinceIds = pairings
    .map((p) => p.province)
    .filter((id): id is number => id != null)

  // Used senators in other pairings (to prevent same senator governing two provinces)
  const usedSenatorIds = pairings
    .map((p) => p.senator)
    .filter((id): id is number => id != null)

  return (
    <div className="flex flex-col gap-2">
      <span>Elect governors:</span>
      {pairings.map((pairing, index) => {
        // Filter out provinces already used in other pairings
        const otherUsedProvinces = usedProvinceIds.filter(
          (id) => id !== pairing.province,
        )
        const filteredProvinces = availableProvinces.filter(
          (p) => !otherUsedProvinces.includes(p.id),
        )

        // Filter out senators already used in other pairings
        const otherUsedSenators = usedSenatorIds.filter(
          (id) => id !== pairing.senator,
        )
        const filteredSenators = availableSenators.filter(
          (s) => !otherUsedSenators.includes(s.id),
        )

        return (
          <div key={index} className="flex items-center gap-2 pl-2">
            <SelectProvinceField
              variant="inline"
              value={pairing.province}
              provinces={filteredProvinces}
              optionRefs={options.province}
              onChange={(id) => updatePairing(index, "province", id)}
              disabled={disabled}
              disabledReason={disabledReason}
            />
            <span>→</span>
            <SelectSenatorField
              variant="inline"
              value={pairing.senator}
              senators={filteredSenators}
              factions={publicGameState.factions}
              optionRefs={options.senator}
              onChange={(id) => updatePairing(index, "senator", id)}
              disabled={disabled}
              disabledReason={disabledReason}
            />
            {onUpdateParameters && (
              <button
                type="button"
                onClick={() => removePairing(index)}
                className="text-neutral-400 hover:text-red-600"
              >
                <FaTrash size={12} />
              </button>
            )}
          </div>
        )
      })}
      {onUpdateParameters && (
        <button
          type="button"
          onClick={addPairing}
          className="flex items-center gap-1 self-start rounded-md border border-neutral-300 px-2 py-1 text-xs text-neutral-500 hover:border-blue-300 hover:bg-blue-50 hover:text-blue-600"
        >
          <FaPlus size={10} /> Add pairing
        </button>
      )}
    </div>
  )
}

export default ElectGovernorMeasure
