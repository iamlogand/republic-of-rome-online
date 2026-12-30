"use client"

import Province from "@/classes/Province"
import { type OptionRef } from "@/helpers/measureTypes"

import SelectField, { type SelectOption } from "./SelectField"

interface BaseProps {
  value: number | null | undefined
  provinces: Province[]
  optionRefs?: OptionRef[]
  onChange: (id: number | null) => void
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

type SelectProvinceFieldProps = InlineProps | FormProps

const SelectProvinceField = ({
  value,
  provinces,
  optionRefs,
  onChange,
  disabled,
  disabledReason,
  ...rest
}: SelectProvinceFieldProps) => {
  const { variant } = rest as InlineProps | FormProps

  const options: SelectOption<number>[] = provinces
    .map((p) => {
      const ref = optionRefs?.find((r) => r.id === p.id)
      return {
        id: p.id,
        label: p.name,
        available: ref?.available ?? true,
        reasons: ref?.reasons ?? [],
      }
    })
    .sort((a, b) => {
      if (a.available !== b.available) return a.available ? -1 : 1
      return 0
    })

  if (variant === "inline") {
    return (
      <SelectField<number>
        value={value}
        options={options}
        placeholder="Select a province"
        emptyMessage="No provinces available"
        onChange={onChange}
        disabled={disabled}
        disabledReason={disabledReason}
      />
    )
  }

  return (
    <div className="flex flex-col gap-1">
      <label className="font-semibold">{(rest as FormProps).label}</label>
      <SelectField<number>
        value={value}
        options={options}
        placeholder="Select a province"
        emptyMessage="No provinces available"
        onChange={onChange}
        disabled={disabled}
        disabledReason={disabledReason}
        block
      />
    </div>
  )
}

export default SelectProvinceField
