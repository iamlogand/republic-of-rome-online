import { useState } from "react"

import type { Meta, StoryObj } from "@storybook/react"

import { makeFaction, makeSenator } from "@/storyHelpers/storyFactories"

import SelectSenator from "./SelectSenator"

const meta: Meta<typeof SelectSenator> = {
  component: SelectSenator,
  parameters: {
    layout: "padded",
  },
}

export default meta
type Story = StoryObj<typeof SelectSenator>

const factions = [
  makeFaction(1, "Faction 1"),
  makeFaction(2, "Faction 2"),
  makeFaction(3, "Faction 3"),
]

const senators = [
  makeSenator(1, "Aurelius", { faction: 1 }),
  makeSenator(2, "Cornelius", { faction: 1 }),
  makeSenator(3, "Fabius", { faction: 2 }),
  makeSenator(4, "Flamininus", { faction: 2 }),
  makeSenator(5, "Scipio", { faction: 3 }),
  makeSenator(6, "Calpurnicus", { faction: 3 }),
]

export const FormVariant: Story = {
  render: function FormVariant() {
    const [value, setValue] = useState<number | null>(null)
    return (
      <div className="w-64">
        <SelectSenator
          variant="form"
          label="Assassin"
          value={value}
          senators={senators}
          onChange={setValue}
        />
      </div>
    )
  },
}

export const FormVariantGrouped: Story = {
  render: function FormVariantGrouped() {
    const [value, setValue] = useState<number | null>(null)
    return (
      <div className="w-64">
        <SelectSenator
          variant="form"
          label="Target"
          value={value}
          senators={senators}
          factions={factions}
          onChange={setValue}
        />
      </div>
    )
  },
}

export const InlineVariant: Story = {
  render: function InlineVariant() {
    const [value, setValue] = useState<number | null>(null)
    return (
      <p>
        Send{" "}
        <SelectSenator
          variant="inline"
          value={value}
          senators={senators}
          onChange={setValue}
        />{" "}
        to the provinces.
      </p>
    )
  },
}
