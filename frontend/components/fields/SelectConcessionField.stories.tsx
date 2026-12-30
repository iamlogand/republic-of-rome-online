import { useState } from "react"

import type { Meta, StoryObj } from "@storybook/react"

import SelectConcessionField from "./SelectConcessionField"

const allConcessions = [
  { id: "armaments", name: "Armaments" },
  { id: "mining", name: "Mining" },
  { id: "ship_building", name: "Ship Building" },
  { id: "grain", name: "Grain" },
  { id: "tax_farming_1", name: "Tax Farming I" },
  { id: "tax_farming_2", name: "Tax Farming II" },
  { id: "tax_farming_3", name: "Tax Farming III" },
  { id: "harbor_fees", name: "Harbor Fees" },
]

interface StoryArgs {
  count: number
}

const meta: Meta = {
  component: SelectConcessionField,
  parameters: {
    layout: "padded",
  },
  argTypes: {
    count: {
      control: { type: "range", min: 0, max: allConcessions.length },
    },
  },
  args: {
    count: allConcessions.length,
  },
}

export default meta
type Story = StoryObj<StoryArgs>

export const FormVariant: Story = {
  render: function FormVariant({ count }) {
    const [value, setValue] = useState<string | null>(null)
    const concessions = allConcessions.slice(0, count)
    return (
      <div className="w-64">
        <SelectConcessionField
          variant="form"
          label="Concession"
          value={value}
          concessions={concessions}
          onChange={setValue}
        />
      </div>
    )
  },
}

export const InlineVariant: Story = {
  render: function InlineVariant({ count }) {
    const [value, setValue] = useState<string | null>(null)
    const concessions = allConcessions.slice(0, count)
    return (
      <p>
        Award the{" "}
        <SelectConcessionField
          variant="inline"
          value={value}
          concessions={concessions}
          onChange={setValue}
        />{" "}
        concession to Fabius.
      </p>
    )
  },
}
