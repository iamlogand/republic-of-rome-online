"use client"

import SelectField, { type SelectOption } from "./SelectField"

interface LandBillOption {
  id: string
  name: string
  available?: boolean
  reasons?: string[]
}

interface BaseProps {
  value: string | null | undefined
  billTypes: LandBillOption[]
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

type SelectLandBillFieldProps = InlineProps | FormProps

const SelectLandBillField = ({
  value,
  billTypes,
  onChange,
  disabled,
  disabledReason,
  ...rest
}: SelectLandBillFieldProps) => {
  const { variant } = rest as InlineProps | FormProps

  const options: SelectOption<string>[] = billTypes
    .map((bt) => ({
      id: bt.id,
      label: bt.name,
      available: bt.available ?? true,
      reasons: bt.reasons ?? [],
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
        placeholder="Select a type"
        emptyMessage="No bill types available"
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
        placeholder="Select a type"
        emptyMessage="No bill types available"
        onChange={onChange}
        disabled={disabled}
        disabledReason={disabledReason}
        block
      />
    </div>
  )
}

export default SelectLandBillField
