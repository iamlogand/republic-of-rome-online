"use client"

import Fleet from "@/classes/Fleet"
import Legion from "@/classes/Legion"
import { forceListToString } from "@/helpers/forceLists"
import { type OptionRef } from "@/helpers/measureTypes"

import Popover from "../elements/Popover"
import Tooltip from "../elements/Tooltip"

interface BaseProps {
  legionIds: number[]
  fleetIds: number[]
  availableLegions: Legion[]
  availableFleets: Fleet[]
  onChange: (legionIds: number[], fleetIds: number[]) => void
  optionRefs?: { legion_ids?: OptionRef[]; fleet_ids?: OptionRef[] }
  disabled?: boolean
  disabledReason?: string | string[]
}

interface InlineProps extends BaseProps {
  variant: "inline"
}

interface FormProps extends BaseProps {
  variant: "form"
  label: string
}

type SelectForcesFieldProps = InlineProps | FormProps

interface SelectOption {
  id: string
  label: string
  available: boolean
  reasons: string[]
}

function forcesSummary(legions: Legion[], fleets: Fleet[]): string {
  const parts: string[] = []
  if (legions.length > 0) {
    parts.push(
      `${legions.length} ${legions.length === 1 ? "legion" : "legions"} (${forceListToString(legions)})`,
    )
  }
  if (fleets.length > 0) {
    parts.push(
      `${fleets.length} ${fleets.length === 1 ? "fleet" : "fleets"} (${forceListToString(fleets)})`,
    )
  }
  return parts.join(", ")
}

interface FieldProps {
  options: SelectOption[]
  selectedIds: string[]
  summary: string | null
  onToggle: (id: string) => void
  block?: boolean
  disabled?: boolean
  disabledReason?: string | string[]
}

const Field = ({
  options,
  selectedIds,
  summary,
  onToggle,
  block = false,
  disabled,
  disabledReason,
}: FieldProps) => {
  const popover = (
    <Popover
      mode="click"
      disabled={disabled}
      dimWhenDisabled={false}
      trigger={
        <span
          className={`rounded border bg-white px-1.5 ${block ? "block w-full text-left" : ""} ${
            disabled ? "border-neutral-300" : "border-blue-600"
          } ${selectedIds.length > 0 ? "text-neutral-900" : "text-neutral-400"}`}
        >
          {summary ?? "Select forces"}
        </span>
      }
    >
      {() => (
        <div
          className={`grid max-h-96 min-w-max overflow-auto rounded-md border border-neutral-200 bg-white py-1 shadow-lg ${block ? "w-full" : ""}`}
        >
          {options.length === 0 ? (
            <span className="block px-3 py-1.5 text-neutral-400">
              No forces available
            </span>
          ) : (
            options.map((option) => {
              if (!option.available) {
                return (
                  <Tooltip
                    key={option.id}
                    content={option.reasons}
                    delay={200}
                  >
                    <label className="flex cursor-not-allowed items-center gap-2 px-3 py-1.5 text-neutral-400 select-none">
                      <input type="checkbox" disabled checked={false} />
                      {option.label}
                    </label>
                  </Tooltip>
                )
              }
              const checked = selectedIds.includes(option.id)
              return (
                <label
                  key={option.id}
                  className="flex cursor-pointer items-center gap-2 px-3 py-1.5 hover:bg-blue-50"
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => onToggle(option.id)}
                  />
                  {option.label}
                </label>
              )
            })
          )}
        </div>
      )}
    </Popover>
  )

  if (disabled && disabledReason) {
    return <Tooltip content={disabledReason}>{popover}</Tooltip>
  }

  return popover
}

const SelectForcesField = (props: SelectForcesFieldProps) => {
  const {
    legionIds,
    fleetIds,
    availableLegions,
    availableFleets,
    onChange,
    optionRefs,
    disabled,
    disabledReason,
  } = props

  const options: SelectOption[] = [
    ...[...availableLegions]
      .sort((a, b) => a.number - b.number)
      .map((l) => {
        const ref = optionRefs?.legion_ids?.find((r) => r.id === l.id)
        return {
          id: `l${l.id}`,
          label: `Legion ${l.name}`,
          available: ref?.available ?? true,
          reasons: ref?.reasons ?? [],
        }
      }),
    ...[...availableFleets]
      .sort((a, b) => a.number - b.number)
      .map((f) => {
        const ref = optionRefs?.fleet_ids?.find((r) => r.id === f.id)
        return {
          id: `f${f.id}`,
          label: `Fleet ${f.name}`,
          available: ref?.available ?? true,
          reasons: ref?.reasons ?? [],
        }
      }),
  ].sort((a, b) => {
    if (a.available !== b.available) return a.available ? -1 : 1
    return 0
  })

  const selectedIds = [
    ...legionIds.map((id) => `l${id}`),
    ...fleetIds.map((id) => `f${id}`),
  ]

  const handleToggle = (id: string) => {
    const newIds = selectedIds.includes(id)
      ? selectedIds.filter((v) => v !== id)
      : [...selectedIds, id]
    const newLegionIds = newIds
      .filter((i) => i.startsWith("l"))
      .map((i) => parseInt(i.slice(1)))
    const newFleetIds = newIds
      .filter((i) => i.startsWith("f"))
      .map((i) => parseInt(i.slice(1)))
    onChange(newLegionIds, newFleetIds)
  }

  const selectedLegions = availableLegions
    .filter((l) => legionIds.includes(l.id))
    .sort((a, b) => a.number - b.number)
  const selectedFleets = availableFleets
    .filter((f) => fleetIds.includes(f.id))
    .sort((a, b) => a.number - b.number)

  const summary =
    selectedIds.length > 0
      ? forcesSummary(selectedLegions, selectedFleets)
      : null

  if (props.variant === "inline") {
    return (
      <Field
        options={options}
        selectedIds={selectedIds}
        summary={summary}
        onToggle={handleToggle}
        disabled={disabled}
        disabledReason={disabledReason}
      />
    )
  }

  return (
    <div className="flex flex-col gap-1">
      <label className="font-semibold">{props.label}</label>
      <Field
        options={options}
        selectedIds={selectedIds}
        summary={summary}
        onToggle={handleToggle}
        disabled={disabled}
        disabledReason={disabledReason}
        block
      />
    </div>
  )
}

export default SelectForcesField
