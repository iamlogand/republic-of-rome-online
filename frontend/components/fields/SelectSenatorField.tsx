"use client"

import Faction from "@/classes/Faction"
import Senator from "@/classes/Senator"
import { type OptionRef } from "@/helpers/measureTypes"

import SelectField, {
  type SelectGroup,
  type SelectOption,
} from "./SelectField"

interface BaseProps {
  value: number | null | undefined
  senators: Senator[]
  onChange: (id: number | null) => void
  factions: Faction[]
  optionRefs?: OptionRef[]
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

const SelectSenatorField = (props: SelectSenatorFieldProps) => {
  const {
    value,
    senators,
    onChange,
    factions,
    optionRefs,
    disabled,
    disabledReason,
  } = props

  const senatorMap = new Map(senators.map((s) => [s.id, s]))

  const options: SelectOption<number>[] = senators
    .map((s) => {
      const ref = optionRefs?.find((r) => r.id === s.id)
      return {
        id: s.id,
        label: s.displayName,
        available: ref?.available ?? true,
        reasons: ref?.reasons ?? [],
      }
    })
    .sort((a, b) => {
      if (a.available !== b.available) return a.available ? -1 : 1
      return a.label.localeCompare(b.label)
    })

  const uniqueFactionIds = new Set(
    senators.map((s) => s.faction).filter((f) => f !== null),
  )
  const grouped = uniqueFactionIds.size > 1

  const groups: SelectGroup<number>[] | undefined = grouped
    ? factions
        .map((f) => ({
          label: f.displayName,
          options: options.filter(
            (o) => senatorMap.get(o.id)?.faction === f.id,
          ),
        }))
        .filter((g) => g.options.length > 0)
    : undefined

  if (props.variant === "inline") {
    return (
      <SelectField<number>
        value={value}
        options={options}
        groups={groups}
        placeholder="Select a senator"
        emptyMessage="No senators available"
        onChange={onChange}
        disabled={disabled}
        disabledReason={disabledReason}
      />
    )
  }

  return (
    <div className="flex flex-col gap-1">
      <label className="font-semibold">{props.label}</label>
      <SelectField<number>
        value={value}
        options={options}
        groups={groups}
        placeholder="Select a senator"
        emptyMessage="No senators available"
        onChange={onChange}
        disabled={disabled}
        disabledReason={disabledReason}
        block
      />
    </div>
  )
}

export default SelectSenatorField
