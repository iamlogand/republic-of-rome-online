"use client"

import War from "@/classes/War"

import Popover from "./Popover"

interface InlineProps {
  variant: "inline"
  value: number | null | undefined
  wars: War[]
  onChange: (id: number | null) => void
  disabled?: boolean
}

interface FormProps {
  variant: "form"
  label: string
  value: number | null | undefined
  wars: War[]
  onChange: (id: number | null) => void
  disabled?: boolean
}

type SelectWarProps = InlineProps | FormProps

interface SelectOption {
  id: number
  label: string
}

const DROPDOWN_CONTENT_CLASS =
  "max-h-48 min-w-max overflow-auto rounded-md border border-neutral-200 bg-white py-1 shadow-lg"

const SelectWarField = ({
  value,
  options,
  placeholder,
  onChange,
  block = false,
  disabled,
}: {
  value: number | null | undefined
  options: SelectOption[]
  placeholder: string
  onChange: (id: number | null) => void
  block?: boolean
  disabled?: boolean
}) => {
  const selected = options.find((o) => o.id === value)

  return (
    <Popover
      mode="click"
      disabled={disabled}
      dimWhenDisabled={false}
      trigger={
        <span
          className={`rounded border px-1.5 ${block ? "block w-full text-left" : ""} ${
            disabled ? "border-neutral-300" : "border-blue-600"
          } ${selected ? "text-neutral-900" : "text-neutral-400"}`}
        >
          {selected ? selected.label : placeholder}
        </span>
      }
    >
      {({ close }) => (
        <div className={`${DROPDOWN_CONTENT_CLASS} ${block ? "w-full" : ""}`}>
          <button
            type="button"
            onClick={() => { onChange(null); close() }}
            className="block w-full px-3 py-1.5 text-left text-neutral-400 hover:bg-blue-50"
          >
            {placeholder}
          </button>
          {options.map((option) => (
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
      )}
    </Popover>
  )
}

const SelectWar = (props: SelectWarProps) => {
  const { value, wars, onChange, disabled } = props

  const options: SelectOption[] = wars.map((w) => ({
    id: w.id,
    label: w.name,
  }))

  if (props.variant === "inline") {
    return (
      <SelectWarField
        value={value}
        options={options}
        placeholder="select a war"
        onChange={onChange}
        disabled={disabled}
      />
    )
  }

  return (
    <div className="flex flex-col gap-1">
      <label className="font-semibold">{props.label}</label>
      <SelectWarField
        value={value}
        options={options}
        placeholder="— select a war —"
        onChange={onChange}
        disabled={disabled}
        block
      />
    </div>
  )
}

export default SelectWar
