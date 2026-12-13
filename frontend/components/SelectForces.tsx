"use client"

import Fleet from "@/classes/Fleet"
import Legion from "@/classes/Legion"
import { forceListToString } from "@/helpers/forceLists"

import Popover from "./Popover"

interface BaseProps {
  legionIds: number[]
  fleetIds: number[]
  availableLegions: Legion[]
  availableFleets: Fleet[]
  onChange: (legionIds: number[], fleetIds: number[]) => void
  disabled?: boolean
}

interface InlineProps extends BaseProps {
  variant: "inline"
}

interface FormProps extends BaseProps {
  variant: "form"
  label: string
}

type SelectForcesProps = InlineProps | FormProps

interface SelectOption {
  id: string
  label: string
}

const DROPDOWN_CONTENT_CLASS =
  "max-h-48 min-w-max overflow-auto rounded-md border border-neutral-200 bg-white py-1 shadow-lg"

function forcesSummary(legions: Legion[], fleets: Fleet[]): string {
  const parts: string[] = []
  if (legions.length > 0) {
    parts.push(`${legions.length} ${legions.length === 1 ? "legion" : "legions"} (${forceListToString(legions)})`)
  }
  if (fleets.length > 0) {
    parts.push(`${fleets.length} ${fleets.length === 1 ? "fleet" : "fleets"} (${forceListToString(fleets)})`)
  }
  return parts.join(", ")
}

const SelectForces = (props: SelectForcesProps) => {
  const { legionIds, fleetIds, availableLegions, availableFleets, onChange, disabled } =
    props

  const options: SelectOption[] = [
    ...availableLegions.map((l) => ({ id: `l${l.id}`, label: `Legion ${l.name}` })),
    ...availableFleets.map((f) => ({ id: `f${f.id}`, label: `Fleet ${f.name}` })),
  ]

  const selectedIds = [
    ...legionIds.map((id) => `l${id}`),
    ...fleetIds.map((id) => `f${id}`),
  ]

  const handleChange = (ids: string[]) => {
    const newLegionIds = ids.filter((id) => id.startsWith("l")).map((id) => parseInt(id.slice(1)))
    const newFleetIds = ids.filter((id) => id.startsWith("f")).map((id) => parseInt(id.slice(1)))
    onChange(newLegionIds, newFleetIds)
  }

  const selectedLegions = availableLegions
    .filter((l) => legionIds.includes(l.id))
    .sort((a, b) => a.number - b.number)
  const selectedFleets = availableFleets
    .filter((f) => fleetIds.includes(f.id))
    .sort((a, b) => a.number - b.number)

  const summary = selectedIds.length > 0 ? forcesSummary(selectedLegions, selectedFleets) : null

  const block = props.variant === "form"

  const content = options.length === 0 ? (
    <span className="text-neutral-400">{block ? "— select forces —" : "select forces"}</span>
  ) : (
    <Popover
      mode="click"
      disabled={disabled}
      dimWhenDisabled={false}
      trigger={
        <span
          className={`rounded border px-1.5 ${block ? "block w-full text-left" : ""} ${
            disabled ? "border-neutral-300" : "border-blue-600"
          } ${selectedIds.length > 0 ? "text-neutral-900" : "text-neutral-400"}`}
        >
          {summary ?? (block ? "— select forces —" : "select forces")}
        </span>
      }
    >
      {() => (
        <div className={`${DROPDOWN_CONTENT_CLASS} ${block ? "w-full" : ""}`}>
          {options.map((option) => {
            const checked = selectedIds.includes(option.id)
            return (
              <label
                key={option.id}
                className="flex cursor-pointer items-center gap-2 px-3 py-1.5 text-sm hover:bg-blue-50"
              >
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() => {
                    handleChange(
                      checked
                        ? selectedIds.filter((v) => v !== option.id)
                        : [...selectedIds, option.id],
                    )
                  }}
                />
                {option.label}
              </label>
            )
          })}
        </div>
      )}
    </Popover>
  )

  if (props.variant === "form") {
    return (
      <div className="flex flex-col gap-1">
        <label className="font-semibold">{props.label}</label>
        {content}
      </div>
    )
  }

  return content
}

export default SelectForces
