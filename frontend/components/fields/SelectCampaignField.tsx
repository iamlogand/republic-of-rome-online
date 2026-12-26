"use client"

import Campaign from "@/classes/Campaign"
import { type OptionRef } from "@/helpers/measureTypes"

import SelectField, { type SelectOption } from "./SelectField"

interface BaseProps {
  value: number | null | undefined
  campaigns: Campaign[]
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

type SelectCampaignFieldProps = InlineProps | FormProps

const SelectCampaignField = ({
  value,
  campaigns,
  optionRefs,
  onChange,
  disabled,
  disabledReason,
  ...rest
}: SelectCampaignFieldProps) => {
  const { variant } = rest as InlineProps | FormProps

  const options: SelectOption<number>[] = campaigns
    .map((c) => {
      const ref = optionRefs?.find((r) => r.id === c.id)
      return {
        id: c.id,
        label: c.displayName,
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
        placeholder="Select a campaign"
        emptyMessage="No campaigns available"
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
        placeholder="Select a campaign"
        emptyMessage="No campaigns available"
        onChange={onChange}
        disabled={disabled}
        disabledReason={disabledReason}
        block
      />
    </div>
  )
}

export default SelectCampaignField
