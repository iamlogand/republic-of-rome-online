"use client"

import Campaign from "@/classes/Campaign"

import Popover from "../elements/Popover"
import Tooltip from "../elements/Tooltip"

interface BaseProps {
  value: number | null | undefined
  campaigns: Campaign[]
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

interface SelectOption {
  id: number
  label: string
}

interface FieldProps {
  value: number | null | undefined
  options: SelectOption[]
  placeholder: string
  onChange: (id: number | null) => void
  block?: boolean
  disabled?: boolean
  disabledReason?: string | string[]
}

const Field = ({
  value,
  options,
  placeholder,
  onChange,
  block = false,
  disabled,
  disabledReason,
}: FieldProps) => {
  const selected = options.find((o) => o.id === value)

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
          {options.length === 0 ? (
            <span className="block px-3 py-1.5 text-neutral-400">
              No campaigns available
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

const SelectCampaignField = ({
  value,
  campaigns,
  onChange,
  disabled,
  disabledReason,
  ...rest
}: SelectCampaignFieldProps) => {
  const { variant } = rest as InlineProps | FormProps

  const options: SelectOption[] = campaigns.map((c) => ({
    id: c.id,
    label: c.displayName,
  }))

  if (variant === "inline") {
    return (
      <Field
        value={value}
        options={options}
        placeholder="Select a campaign"
        onChange={onChange}
        disabled={disabled}
        disabledReason={disabledReason}
      />
    )
  }

  return (
    <div className="flex flex-col gap-1">
      <label className="font-semibold">{(rest as FormProps).label}</label>
      <Field
        value={value}
        options={options}
        placeholder="Select a campaign"
        onChange={onChange}
        disabled={disabled}
        disabledReason={disabledReason}
        block
      />
    </div>
  )
}

export default SelectCampaignField
