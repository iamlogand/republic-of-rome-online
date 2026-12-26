"use client"

import SelectField, { type SelectOption } from "./SelectField"

interface ConcessionOption {
  id: string
  name: string
  available?: boolean
  reasons?: string[]
}

interface BaseProps {
  value: string | null | undefined
  concessions: ConcessionOption[]
  onChange: (id: string | null) => void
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

type SelectConcessionFieldProps = InlineProps | FormProps

const SelectConcessionField = ({
  value,
  concessions,
  onChange,
  disabled,
  disabledReason,
  ...rest
}: SelectConcessionFieldProps) => {
  const { variant } = rest as InlineProps | FormProps

  const options: SelectOption<string>[] = concessions
    .map((c) => ({
      id: c.id,
      label: c.name,
      available: c.available ?? true,
      reasons: c.reasons ?? [],
    }))
    .sort((a, b) => {
      if (a.available !== b.available) return a.available ? -1 : 1
      return 0
    })

  if (variant === "inline") {
    return (
      <SelectField<string>
        value={value}
        options={options}
        placeholder="Select a concession"
        emptyMessage="No concessions available"
        onChange={onChange}
        disabled={disabled}
        disabledReason={disabledReason}
      />
    )
  }

  return (
    <div className="flex flex-col gap-1">
      <label className="font-semibold">{(rest as FormProps).label}</label>
      <SelectField<string>
        value={value}
        options={options}
        placeholder="Select a concession"
        emptyMessage="No concessions available"
        onChange={onChange}
        disabled={disabled}
        disabledReason={disabledReason}
        block
      />
    </div>
  )
}

export default SelectConcessionField
