"use client"

import Tooltip from "@/components/elements/Tooltip"

import { type MeasureItemProps } from "../MeasureItem"

function pluralize(count: number, singular: string): string {
  return `${count} ${count === 1 ? singular : singular + "s"}`
}

const RaiseForcesMeasure = ({
  measure,
  onUpdateParameters,
  disabled,
  disabledReason,
}: MeasureItemProps) => {
  const params = measure.parameters as {
    legion_count?: number | null
    fleet_count?: number | null
  }
  const options = measure.parameterOptions as {
    legion_count?: { min: number; max: number }
    fleet_count?: { min: number; max: number }
    cost_per_unit?: number
    max_recruitment?: number
  }

  const legionCount = params.legion_count ?? 0
  const fleetCount = params.fleet_count ?? 0
  const legionMax = options.legion_count?.max ?? 0
  const fleetMax = options.fleet_count?.max ?? 0
  const costPerUnit = options.cost_per_unit ?? 10
  const totalCost = (legionCount + fleetCount) * costPerUnit

  const updateParam = (key: string, value: unknown) => {
    onUpdateParameters?.({ ...params, [key]: value })
  }

  const renderNumberInput = (
    slot: "legion_count" | "fleet_count",
    value: number,
    max: number,
    label: string,
  ) => {
    if (onUpdateParameters || disabled) {
      const input = (
        <input
          type="number"
          min={0}
          max={max}
          value={value}
          onChange={(e) => {
            const parsed = parseInt(e.target.value)
            updateParam(
              slot,
              isNaN(parsed) ? 0 : Math.max(0, Math.min(max, parsed)),
            )
          }}
          disabled={disabled}
          className={`w-16 rounded border bg-white px-1.5 text-center ${
            disabled ? "border-neutral-300" : "border-blue-600"
          }`}
        />
      )

      if (disabled && disabledReason) {
        return (
          <>
            <Tooltip content={disabledReason}>{input}</Tooltip> {label} (max{" "}
            {max})
          </>
        )
      }

      return (
        <>
          {input} {label} (max {max})
        </>
      )
    }
    if (value > 0) return pluralize(value, label.slice(0, -1))
    return null
  }

  if (!(onUpdateParameters || disabled)) {
    const parts: string[] = []
    if (legionCount > 0) parts.push(pluralize(legionCount, "legion"))
    if (fleetCount > 0) parts.push(pluralize(fleetCount, "fleet"))
    const description = parts.length > 0 ? parts.join(" and ") : "forces"
    return (
      <span>
        Raise{" "}
        {parts.length > 0 ? (
          description
        ) : (
          <span className="text-neutral-400">{description}</span>
        )}
      </span>
    )
  }

  return (
    <div className="flex flex-col gap-1">
      <span>Raise:</span>
      <div className="flex flex-col gap-1 pl-2">
        <div>
          {renderNumberInput("legion_count", legionCount, legionMax, "legions")}
        </div>
        <div>
          {renderNumberInput("fleet_count", fleetCount, fleetMax, "fleets")}
        </div>
        <div className="text-sm text-neutral-500">
          Cost: {totalCost}T ({costPerUnit}T per unit)
        </div>
      </div>
    </div>
  )
}

export default RaiseForcesMeasure
