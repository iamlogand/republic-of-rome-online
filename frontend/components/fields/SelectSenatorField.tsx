"use client"

import Faction from "@/classes/Faction"
import Senator from "@/classes/Senator"

import Popover from "../elements/Popover"
import Tooltip from "../elements/Tooltip"

interface BaseProps {
  value: number | null | undefined
  senators: Senator[]
  onChange: (id: number | null) => void
  factions: Faction[]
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

type SelectSenatorFieldProps = InlineProps | FormProps

interface SelectOption {
  id: number
  label: string
}

interface SelectGroup {
  label: string
  options: SelectOption[]
}

interface FieldProps {
  value: number | null | undefined
  options: SelectOption[]
  groups?: SelectGroup[]
  placeholder: string
  onChange: (id: number | null) => void
  block?: boolean
  disabled?: boolean
  disabledReason?: string | string[]
}

const Field = ({
  value,
  options,
  groups,
  placeholder,
  onChange,
  block = false,
  disabled,
  disabledReason,
}: FieldProps) => {
  const allOptions = groups ? groups.flatMap((g) => g.options) : options
  const selected = allOptions.find((o) => o.id === value)

  const popover = (
    <Popover
      mode="click"
      disabled={disabled}
      dimWhenDisabled={false}
      trigger={
        <span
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
          className={`max-h-96 min-w-max overflow-auto rounded-md border border-neutral-200 bg-white py-1 shadow-lg ${block ? "w-full" : ""}`}
        >
          {allOptions.length === 0 ? (
            <span className="block px-3 py-1.5 text-neutral-400">
              No senators available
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
                {placeholder}
              </button>
              {groups
                ? groups.map((group) => (
                    <div key={group.label}>
                      <div className="px-3 py-1 text-sm tracking-wide text-neutral-400">
                        {group.label}
                      </div>
                      {group.options.map((option) => (
                        <button
                          key={option.id}
                          type="button"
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
                      ))}
                    </div>
                  ))
                : options.map((option) => (
                    <button
                      key={option.id}
                      type="button"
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

const sortByLabel = (a: SelectOption, b: SelectOption) =>
  a.label.localeCompare(b.label)

const SelectSenatorField = (props: SelectSenatorFieldProps) => {
  const { value, senators, onChange, factions, disabled, disabledReason } =
    props

  const options: SelectOption[] = senators
    .map((s) => ({
      id: s.id,
      label: s.displayName,
    }))
    .sort(sortByLabel)

  const uniqueFactionIds = new Set(
    senators.map((s) => s.faction).filter((f) => f !== null),
  )
  const grouped = uniqueFactionIds.size > 1

  const groups: SelectGroup[] | undefined = grouped
    ? factions
        .map((f) => ({
          label: f.displayName,
          options: senators
            .filter((s) => s.faction === f.id)
            .map((s) => ({ id: s.id, label: s.displayName }))
            .sort(sortByLabel),
        }))
        .filter((g) => g.options.length > 0)
    : undefined

  if (props.variant === "inline") {
    return (
      <Field
        value={value}
        options={options}
        groups={groups}
        placeholder="Select a senator"
        onChange={onChange}
        disabled={disabled}
        disabledReason={disabledReason}
      />
    )
  }

  return (
    <div className="flex flex-col gap-1">
      <label className="font-semibold">{props.label}</label>
      <Field
        value={value}
        options={options}
        groups={groups}
        placeholder="Select a senator"
        onChange={onChange}
        disabled={disabled}
        disabledReason={disabledReason}
        block
      />
    </div>
  )
}

export default SelectSenatorField
