import { useState } from "react"

import type { Meta, StoryObj } from "@storybook/react"

import { makeProvince } from "@/storyHelpers/storyFactories"

import SelectProvinceField from "./SelectProvinceField"

const allProvinces = [
  makeProvince(1, "Sicily"),
  makeProvince(2, "Sardinia"),
  makeProvince(3, "Hispania Citerior"),
  makeProvince(4, "Hispania Ulterior"),
  makeProvince(5, "Gallia Cisalpina"),
  makeProvince(6, "Africa"),
  makeProvince(7, "Macedonia"),
  makeProvince(8, "Asia"),
]

interface StoryArgs {
  count: number
}

const meta: Meta = {
  component: SelectProvinceField,
  parameters: {
    layout: "padded",
  },
  argTypes: {
    count: {
      control: { type: "range", min: 0, max: allProvinces.length },
    },
  },
  args: {
    count: allProvinces.length,
  },
}

export default meta
type Story = StoryObj<StoryArgs>

export const FormVariant: Story = {
  render: function FormVariant({ count }) {
    const [value, setValue] = useState<number | null>(null)
    const provinces = allProvinces.slice(0, count)
    return (
      <div className="w-64">
        <SelectProvinceField
          variant="form"
          label="Province"
          value={value}
          provinces={provinces}
          onChange={setValue}
        />
      </div>
    )
  },
}

export const InlineVariant: Story = {
  render: function InlineVariant({ count }) {
    const [value, setValue] = useState<number | null>(null)
    const provinces = allProvinces.slice(0, count)
    return (
      <p>
        Elect Fabius governor of{" "}
        <SelectProvinceField
          variant="inline"
          value={value}
          provinces={provinces}
          onChange={setValue}
        />
        .
      </p>
    )
  },
}
