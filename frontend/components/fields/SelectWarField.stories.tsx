import { useState } from "react"

import type { Meta, StoryObj } from "@storybook/react"

import { makeWar } from "@/storyHelpers/storyFactories"

import SelectWarField from "./SelectWarField"

const allWars = [
  makeWar(1, "1st Punic War"),
  makeWar(2, "2nd Punic War"),
  makeWar(3, "3rd Punic War"),
  makeWar(4, "1st Macedonian War"),
  makeWar(5, "2nd Macedonian War"),
  makeWar(6, "3rd Macedonian War"),
  makeWar(7, "Syrian War"),
  makeWar(8, "Jugurthine War"),
  makeWar(9, "Germanic Migrations"),
  makeWar(10, "Social War"),
]

interface StoryArgs {
  count: number
}

const meta: Meta = {
  component: SelectWarField,
  parameters: {
    layout: "padded",
  },
  argTypes: {
    count: {
      control: { type: "range", min: 0, max: allWars.length },
    },
  },
  args: {
    count: allWars.length,
  },
}

export default meta
type Story = StoryObj<StoryArgs>

export const FormVariant: Story = {
  render: function FormVariant({ count }) {
    const [value, setValue] = useState<number | null>(null)
    const wars = allWars.slice(0, count)
    return (
      <div className="w-64">
        <SelectWarField
          variant="form"
          label="War"
          value={value}
          wars={wars}
          onChange={setValue}
        />
      </div>
    )
  },
}

export const InlineVariant: Story = {
  render: function InlineVariant({ count }) {
    const [value, setValue] = useState<number | null>(null)
    const wars = allWars.slice(0, count)
    return (
      <p>
        Deploy Fabius with 4 legions to the{" "}
        <SelectWarField
          variant="inline"
          value={value}
          wars={wars}
          onChange={setValue}
        />
        .
      </p>
    )
  },
}
