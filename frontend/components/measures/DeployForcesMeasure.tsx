"use client"

import { useEffect, useRef, useState } from "react"

import Fleet from "@/classes/Fleet"
import Legion from "@/classes/Legion"
import { forceListToString } from "@/helpers/forceLists"

import { type MeasureItemProps } from "../MeasureItem"

interface SelectOption {
  id: number
  label: string
}

function useClickOutside(
  ref: React.RefObject<HTMLElement | null>,
  onClose: () => void,
  open: boolean,
) {
  useEffect(() => {
    if (!open) return
    const handler = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) {
        onClose()
      }
    }
    document.addEventListener("mousedown", handler)
    return () => document.removeEventListener("mousedown", handler)
  }, [ref, onClose, open])
}

const InlineSelect = ({
  value,
  options,
  placeholder,
  onChange,
}: {
  value: number | null | undefined
  options: SelectOption[]
  placeholder: string
  onChange: (id: number) => void
}) => {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLSpanElement>(null)
  useClickOutside(ref, () => setOpen(false), open)

  const selected = options.find((o) => o.id === value)

  return (
    <span className="relative inline-block" ref={ref}>
      <button
        type="button"
        onClick={() => setOpen(!open)}
        className={`rounded border px-1.5 ${
          selected
            ? "border-neutral-300 text-neutral-900"
            : "border-neutral-300 text-neutral-400"
        } hover:border-blue-500`}
      >
        {selected ? selected.label : placeholder}
      </button>
      {open && (
        <div className="absolute left-0 top-full z-10 mt-1 max-h-48 min-w-max overflow-auto rounded-md border border-neutral-200 bg-white py-1 shadow-lg">
          {options.map((option) => (
            <button
              key={option.id}
              type="button"
              onClick={() => {
                onChange(option.id)
                setOpen(false)
              }}
              className={`block w-full px-3 py-1.5 text-left text-sm hover:bg-blue-50 ${
                option.id === value ? "bg-blue-50 font-medium" : ""
              }`}
            >
              {option.label}
            </button>
          ))}
        </div>
      )}
    </span>
  )
}

const InlineMultiSelect = ({
  values,
  options,
  placeholder,
  summary,
  onChange,
}: {
  values: number[]
  options: SelectOption[]
  placeholder: string
  summary: string | null
  onChange: (ids: number[]) => void
}) => {
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLSpanElement>(null)
  useClickOutside(ref, () => setOpen(false), open)

  return (
    <span className="relative inline-block" ref={ref}>
      <button
        type="button"
        onClick={() => setOpen(!open)}
        className={`rounded border px-1.5 ${
          values.length > 0
            ? "border-neutral-300 text-neutral-900"
            : "border-neutral-300 text-neutral-400"
        } hover:border-blue-500`}
      >
        {values.length > 0 ? summary : placeholder}
      </button>
      {open && (
        <div className="absolute left-0 top-full z-10 mt-1 max-h-48 min-w-max overflow-auto rounded-md border border-neutral-200 bg-white py-1 shadow-lg">
          {options.map((option) => {
            const checked = values.includes(option.id)
            return (
              <label
                key={option.id}
                className="flex cursor-pointer items-center gap-2 px-3 py-1.5 text-sm hover:bg-blue-50"
              >
                <input
                  type="checkbox"
                  checked={checked}
                  onChange={() => {
                    onChange(
                      checked
                        ? values.filter((v) => v !== option.id)
                        : [...values, option.id],
                    )
                  }}
                />
                {option.label}
              </label>
            )
          })}
        </div>
      )}
    </span>
  )
}

function unitListToString(legions: Legion[], fleets: Fleet[]): string {
  const parts: string[] = []
  if (legions.length > 0) {
    const names = forceListToString(legions)
    parts.push(
      `${legions.length} ${legions.length === 1 ? "legion" : "legions"} (${names})`,
    )
  }
  if (fleets.length > 0) {
    const names = forceListToString(fleets)
    parts.push(
      `${fleets.length} ${fleets.length === 1 ? "fleet" : "fleets"} (${names})`,
    )
  }
  return parts.join(" and ")
}

function legionSummary(legions: Legion[]): string {
  const names = forceListToString(legions)
  return `${legions.length} ${legions.length === 1 ? "legion" : "legions"} (${names})`
}

function fleetSummary(fleets: Fleet[]): string {
  const names = forceListToString(fleets)
  return `${fleets.length} ${fleets.length === 1 ? "fleet" : "fleets"} (${names})`
}

interface OptionRef {
  id: number
  object_class: string
}

const DeployForcesMeasure = ({
  measure,
  publicGameState,
  onRemove,
  onUpdateParameters,
}: MeasureItemProps) => {
  const params = measure.parameters as {
    commander?: number | null
    war?: number | null
    legion_ids?: number[] | null
    fleet_ids?: number[] | null
  }
  const options = measure.parameterOptions as {
    commander?: OptionRef[]
    war?: OptionRef[]
    legion_ids?: OptionRef[]
    fleet_ids?: OptionRef[]
  }

  const commander = params.commander
    ? publicGameState.senators.find((s) => s.id === params.commander)
    : null
  const war = params.war
    ? publicGameState.wars.find((w) => w.id === params.war)
    : null

  const isDictator = commander?.titles.includes("Dictator")
  const masterOfHorse = isDictator
    ? publicGameState.senators.find(
        (s) => s.alive && s.titles.includes("Master of Horse"),
      )
    : null

  const legionIds = params.legion_ids ?? []
  const fleetIds = params.fleet_ids ?? []
  const legions = publicGameState.legions
    .filter((l) => legionIds.includes(l.id))
    .sort((a, b) => a.number - b.number)
  const fleets = publicGameState.fleets
    .filter((f) => fleetIds.includes(f.id))
    .sort((a, b) => a.number - b.number)

  const updateParam = (key: string, value: unknown) => {
    onUpdateParameters?.({ ...params, [key]: value })
  }

  // Build option lists for dropdowns
  const commanderOptions: SelectOption[] = (options.commander ?? []).map(
    (o) => {
      const s = publicGameState.senators.find((s) => s.id === o.id)
      return { id: o.id, label: s?.displayName ?? `Senator ${o.id}` }
    },
  )
  const warOptions: SelectOption[] = (options.war ?? []).map((o) => {
    const w = publicGameState.wars.find((w) => w.id === o.id)
    return { id: o.id, label: w?.name ?? `War ${o.id}` }
  })
  const legionOptionList: SelectOption[] = (options.legion_ids ?? []).map(
    (o) => {
      const l = publicGameState.legions.find((l) => l.id === o.id)
      return { id: o.id, label: l ? `Legion ${l.name}` : `Legion ${o.id}` }
    },
  )
  const fleetOptionList: SelectOption[] = (options.fleet_ids ?? []).map((o) => {
    const f = publicGameState.fleets.find((f) => f.id === o.id)
    return { id: o.id, label: f ? `Fleet ${f.name}` : `Fleet ${o.id}` }
  })

  const hasLegionOptions = legionOptionList.length > 0
  const hasFleetOptions = fleetOptionList.length > 0

  const renderCommander = () => {
    if (onUpdateParameters) {
      return (
        <>
          <InlineSelect
            value={params.commander}
            options={commanderOptions}
            placeholder="someone"
            onChange={(id) => updateParam("commander", id)}
          />
          {isDictator && masterOfHorse && ` and ${masterOfHorse.displayName}`}
        </>
      )
    }
    if (commander) {
      return (
        <>
          {commander.displayName}
          {isDictator && masterOfHorse && ` and ${masterOfHorse.displayName}`}
        </>
      )
    }
    return <span className="text-neutral-400">someone</span>
  }

  const renderUnits = () => {
    if (onUpdateParameters) {
      const parts: React.ReactNode[] = []
      if (hasLegionOptions) {
        parts.push(
          <InlineMultiSelect
            key="legions"
            values={legionIds}
            options={legionOptionList}
            placeholder="legions"
            summary={legions.length > 0 ? legionSummary(legions) : null}
            onChange={(ids) => updateParam("legion_ids", ids)}
          />,
        )
      }
      if (hasFleetOptions) {
        parts.push(
          <InlineMultiSelect
            key="fleets"
            values={fleetIds}
            options={fleetOptionList}
            placeholder="fleets"
            summary={fleets.length > 0 ? fleetSummary(fleets) : null}
            onChange={(ids) => updateParam("fleet_ids", ids)}
          />,
        )
      }
      if (parts.length === 0)
        return <span className="text-neutral-400">forces</span>
      if (parts.length === 1) return parts[0]
      return (
        <>
          {parts[0]}
          {" and "}
          {parts[1]}
        </>
      )
    }

    if (legions.length > 0 || fleets.length > 0)
      return unitListToString(legions, fleets)
    return <span className="text-neutral-400">forces</span>
  }

  const renderWar = () => {
    if (onUpdateParameters) {
      return (
        <InlineSelect
          value={params.war}
          options={warOptions}
          placeholder="a war"
          onChange={(id) => updateParam("war", id)}
        />
      )
    }
    if (war) return war.name
    return <span className="text-neutral-400">a war</span>
  }

  return (
    <div className="rounded-md border border-neutral-200 bg-neutral-50 px-4 py-3">
      <div className="flex items-center gap-3">
        <span className="flex-1 font-semibold">
          Deploy {renderCommander()} with {renderUnits()} to the {renderWar()}
        </span>
        {onRemove && (
          <button
            type="button"
            onClick={onRemove}
            className="shrink-0 text-sm text-neutral-500 hover:text-red-600"
          >
            Remove
          </button>
        )}
      </div>
    </div>
  )
}

export default DeployForcesMeasure
