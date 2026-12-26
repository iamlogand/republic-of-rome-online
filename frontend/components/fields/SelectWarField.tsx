"use client"

import War from "@/classes/War"
import { type OptionRef } from "@/helpers/measureTypes"
import { compareWars } from "@/helpers/wars"

import SelectField, { type SelectOption } from "./SelectField"

interface BaseProps {
  value: number | null | undefined
  wars: War[]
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

type SelectWarFieldProps = InlineProps | FormProps

const SelectWarField = ({
  value,
  wars,
  optionRefs,
  onChange,
  disabled,
  disabledReason,
  ...rest
}: SelectWarFieldProps) => {
  const { variant } = rest as InlineProps | FormProps

  const options: SelectOption<number>[] = [...wars]
    .sort(compareWars)
    .map((w) => {
      const ref = optionRefs?.find((r) => r.id === w.id)
      return {
        id: w.id,
        label: w.name,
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
        placeholder="Select a war"
        emptyMessage="No wars available"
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
        placeholder="Select a war"
        emptyMessage="No wars available"
        onChange={onChange}
        disabled={disabled}
        disabledReason={disabledReason}
        block
      />
    </div>
  )
}

export default SelectWarField
