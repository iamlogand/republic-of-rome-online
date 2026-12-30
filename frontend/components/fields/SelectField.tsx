"use client"

import Popover from "../elements/Popover"
import Tooltip from "../elements/Tooltip"

export interface SelectOption<T extends string | number = string | number> {
  id: T
  label: string
  available: boolean
  reasons: string[]
}

export interface SelectGroup<T extends string | number = string | number> {
  label: string
  options: SelectOption<T>[]
}

interface FieldProps<T extends string | number> {
  value: T | null | undefined
  options: SelectOption<T>[]
  groups?: SelectGroup<T>[]
  placeholder: string
  onChange: (id: T | null) => void
  block?: boolean
  disabled?: boolean
  disabledReason?: string | string[]
  emptyMessage: string
}

const renderOption = <T extends string | number>(
  option: SelectOption<T>,
  value: T | null | undefined,
  onChange: (id: T | null) => void,
  close: () => void,
) => {
  if (!option.available) {
    return (
      <Tooltip key={option.id} content={option.reasons} delay={200}>
        <span
          role="option"
          aria-selected={option.id === value}
          aria-disabled="true"
          className="block w-full cursor-not-allowed select-none px-3 py-1.5 text-left text-neutral-400"
        >
          {option.label}
        </span>
      </Tooltip>
    )
  }
  return (
    <button
      key={option.id}
      type="button"
      role="option"
      aria-selected={option.id === value}
      onClick={() => {
        onChange(option.id)
        close()
      }}
      className={`block w-full px-3 py-1.5 text-left hover:bg-blue-50 ${
        option.id === value ? "bg-blue-50" : ""
      }`}
    >
      {option.label}
    </button>
  )
}

const SelectField = <T extends string | number>({
  value,
  options,
  groups,
  placeholder,
  onChange,
  block = false,
  disabled,
  disabledReason,
  emptyMessage,
}: FieldProps<T>) => {
  const allOptions = groups ? groups.flatMap((g) => g.options) : options
  const selected = allOptions.find((o) => o.id === value)

  const popover = (
    <Popover
      mode="click"
      disabled={disabled}
      dimWhenDisabled={false}
      trigger={
        <span
          role="combobox"
          tabIndex={0}
          aria-expanded={false}
          className={`rounded border bg-white px-1.5 ${block ? "block w-full text-left" : ""} ${
            disabled ? "border-neutral-300" : "border-blue-600"
          } ${selected ? "text-neutral-900" : "text-neutral-400"}`}
        >
          {selected ? selected.label : placeholder}
        </span>
      }
    >
      {({ close }) => (
        <div
          role="listbox"
          className={`grid max-h-96 min-w-max overflow-auto rounded-md border border-neutral-200 bg-white py-1 shadow-lg ${block ? "w-full" : ""}`}
        >
          {allOptions.length === 0 ? (
            <span className="block px-3 py-1.5 text-neutral-400">
              {emptyMessage}
            </span>
          ) : (
            <>
              <button
                type="button"
                role="option"
                aria-selected={value === null || value === undefined}
                onClick={() => {
                  onChange(null)
                  close()
                }}
                className="block w-full px-3 py-1.5 text-left text-neutral-400 hover:bg-blue-50"
              >
                {placeholder}
              </button>
              {groups
                ? groups.map((group) => (
                    <div key={group.label} className="grid">
                      <div className="px-3 py-1 text-sm tracking-wide text-neutral-400">
                        {group.label}
                      </div>
                      {group.options.map((option) =>
                        renderOption(option, value, onChange, close),
                      )}
                    </div>
                  ))
                : options.map((option) =>
                    renderOption(option, value, onChange, close),
                  )}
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

export default SelectField
