"use client"

import Popover from "@/components/elements/Popover"
import Tooltip from "@/components/elements/Tooltip"
import SelectSenatorField from "@/components/fields/SelectSenatorField"

import { type OptionRef } from "@/helpers/measureTypes"

import { type MeasureItemProps } from "../MeasureItem"

interface AccusedOptionRef {
  id: number
  reasons: string[]
}

interface ReasonOptionRef {
  id: string
  name: string
}

/** Format a reason for display — strip "corruption via " prefix for concession reasons. */
const formatReason = (reason: string): string => {
  if (reason.startsWith("corruption via ")) {
    return reason.slice("corruption via ".length)
  }
  return reason
}

const InlineReasonSelect = ({
  value,
  reasons,
  onChange,
  disabled,
  disabledReason,
}: {
  value: string | null | undefined
  reasons: ReasonOptionRef[]
  onChange: (reason: string | null) => void
  disabled?: boolean
  disabledReason?: string | string[]
}) => {
  const selected = reasons.find((r) => r.id === value)

  const popover = (
    <Popover
      mode="click"
      disabled={disabled}
      dimWhenDisabled={false}
      trigger={
        <span
          className={`rounded border bg-white px-1.5 ${
            disabled ? "border-neutral-300" : "border-blue-600"
          } ${selected ? "text-neutral-900" : "text-neutral-400"}`}
        >
          {selected ? formatReason(selected.name) : "Select a reason"}
        </span>
      }
    >
      {({ close }: { close: () => void }) => (
        <div className="max-h-48 min-w-max overflow-auto rounded-md border border-neutral-200 bg-white py-1 shadow-lg">
          {reasons.length === 0 ? (
            <span className="block px-3 py-1.5 text-neutral-400">
              No reasons available
            </span>
          ) : (
            <>
              <button
                type="button"
                onClick={() => {
                  onChange(null)
                  close()
                }}
                className="block w-full px-3 py-1.5 text-left text-neutral-400 hover:bg-blue-50"
              >
                Select a reason
              </button>
              {reasons.map((reason) => (
                <button
                  key={reason.id}
                  type="button"
                  onClick={() => {
                    onChange(reason.id)
                    close()
                  }}
                  className={`block w-full px-3 py-1.5 text-left hover:bg-blue-50 ${
                    reason.id === value ? "bg-blue-50" : ""
                  }`}
                >
                  {formatReason(reason.name)}
                </button>
              ))}
            </>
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

const MinorProsecutionMeasure = ({
  measure,
  publicGameState,
  onUpdateParameters,
  disabled,
  disabledReason,
}: MeasureItemProps) => {
  const params = measure.parameters as {
    accused?: number | null
    prosecutor?: number | null
    reason?: string | null
  }
  const options = measure.parameterOptions as {
    accused?: AccusedOptionRef[]
    prosecutor?: OptionRef[]
    reason?: ReasonOptionRef[]
  }

  const accused = params.accused
    ? publicGameState.senators.find((s) => s.id === params.accused)
    : null
  const prosecutor = params.prosecutor
    ? publicGameState.senators.find((s) => s.id === params.prosecutor)
    : null

  const availableAccused = publicGameState.senators.filter((s) =>
    (options.accused ?? []).some((o) => o.id === s.id),
  )
  const prosecutors = publicGameState.senators.filter((s) =>
    (options.prosecutor ?? []).some((o) => o.id === s.id),
  )

  // Filter reasons based on selected accused
  const accusedOption = (options.accused ?? []).find(
    (o) => o.id === params.accused,
  )
  const availableReasons: ReasonOptionRef[] = accusedOption
    ? (options.reason ?? []).filter((r) => accusedOption.reasons.includes(r.id))
    : (options.reason ?? [])

  const updateParam = (key: string, value: unknown) => {
    onUpdateParameters?.({ ...params, [key]: value })
  }

  const renderSenator = (
    slot: "accused" | "prosecutor",
    senator: typeof accused,
    senatorList: typeof availableAccused,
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
          optionRefs={optionRefs.length > 0 ? optionRefs : undefined}
          onChange={(id) => {
            if (slot === "accused") {
              // Clear reason when accused changes
              onUpdateParameters?.({ ...params, accused: id, reason: null })
            } else {
              updateParam(slot, id)
            }
          }}
          disabled={disabled}
          disabledReason={disabledReason}
        />
      )
    }
    if (senator) return senator.displayName
    return <span className="text-neutral-400">{placeholder}</span>
  }

  const renderReason = () => {
    if (onUpdateParameters || disabled) {
      return (
        <InlineReasonSelect
          value={params.reason}
          reasons={availableReasons}
          onChange={(reason) => updateParam("reason", reason)}
          disabled={disabled}
          disabledReason={disabledReason}
        />
      )
    }
    if (params.reason) return formatReason(params.reason)
    return <span className="text-neutral-400">a reason</span>
  }

  return (
    <span>
      Prosecute{" "}
      {renderSenator("accused", accused, availableAccused, [], "a senator")} for{" "}
      {renderReason()}, with{" "}
      {renderSenator(
        "prosecutor",
        prosecutor,
        prosecutors,
        options.prosecutor ?? [],
        "a prosecutor",
      )}{" "}
      as prosecutor
    </span>
  )
}

export default MinorProsecutionMeasure
