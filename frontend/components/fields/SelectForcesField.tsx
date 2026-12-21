"use client"

import Fleet from "@/classes/Fleet"
import Legion from "@/classes/Legion"
import { forceListToString } from "@/helpers/forceLists"

import Popover from "../elements/Popover"
import Tooltip from "../elements/Tooltip"

interface BaseProps {
  legionIds: number[]
  fleetIds: number[]
  availableLegions: Legion[]
  availableFleets: Fleet[]
  onChange: (legionIds: number[], fleetIds: number[]) => void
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
          className={`max-h-96 min-w-max overflow-auto rounded-md border border-neutral-200 bg-white py-1 shadow-lg ${block ? "w-full" : ""}`}
        >
          {options.length === 0 ? (
            <span className="block px-3 py-1.5 text-neutral-400">
              No forces available
            </span>
          ) : (
            options.map((option) => {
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
    disabled,
    disabledReason,
  } = props

  const options: SelectOption[] = [
    ...[...availableLegions]
      .sort((a, b) => a.number - b.number)
      .map((l) => ({
        id: `l${l.id}`,
        label: `Legion ${l.name}`,
      })),
    ...[...availableFleets]
      .sort((a, b) => a.number - b.number)
      .map((f) => ({
        id: `f${f.id}`,
        label: `Fleet ${f.name}`,
      })),
  ]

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
