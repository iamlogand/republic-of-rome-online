import { useState } from "react"

import type { Meta, StoryObj } from "@storybook/react"

import SelectLandBillField from "./SelectLandBillField"

const allBillTypes = [
  { id: "type_1", name: "Type I" },
  { id: "type_2", name: "Type II" },
  { id: "type_3", name: "Type III" },
]

interface StoryArgs {
  count: number
}

const meta: Meta = {
  component: SelectLandBillField,
  parameters: {
    layout: "padded",
  },
  argTypes: {
    count: {
      control: { type: "range", min: 0, max: allBillTypes.length },
    },
  },
  args: {
    count: allBillTypes.length,
  },
}

export default meta
type Story = StoryObj<StoryArgs>

export const FormVariant: Story = {
  render: function FormVariant({ count }) {
    const [value, setValue] = useState<string | null>(null)
    const billTypes = allBillTypes.slice(0, count)
    return (
      <div className="w-64">
        <SelectLandBillField
          variant="form"
          label="Land Bill Type"
          value={value}
          billTypes={billTypes}
          onChange={setValue}
        />
      </div>
    )
  },
}

export const InlineVariant: Story = {
  render: function InlineVariant({ count }) {
    const [value, setValue] = useState<string | null>(null)
    const billTypes = allBillTypes.slice(0, count)
    return (
      <p>
        Propose a{" "}
        <SelectLandBillField
          variant="inline"
          value={value}
          billTypes={billTypes}
          onChange={setValue}
        />{" "}
        land bill.
      </p>
    )
  },
}
