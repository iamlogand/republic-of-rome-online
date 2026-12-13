import { useState } from "react"

import type { Meta, StoryObj } from "@storybook/react"

import War from "@/classes/War"

import SelectWar from "./SelectWar"

const meta: Meta<typeof SelectWar> = {
  component: SelectWar,
  parameters: {
    layout: "padded",
  },
}

export default meta
type Story = StoryObj<typeof SelectWar>

const makeWar = (id: number, name: string): War =>
  new War({
    id,
    game_id: 1,
    name,
    series_name: null,
    index: id,
    land_strength: 0,
    fleet_support: 0,
    naval_strength: 0,
    disaster_numbers: [],
    standoff_numbers: [],
    spoils: 0,
    famine: false,
    location: "Italy",
    status: "active",
    unprosecuted: false,
    rhodian_alliance: false,
  })

const wars = [
  makeWar(1, "1st Punic War"),
  makeWar(2, "2nd Punic War"),
  makeWar(3, "Macedonian War"),
]

export const FormVariant: Story = {
  render: function FormVariant() {
    const [value, setValue] = useState<number | null>(null)
    return (
      <div className="w-64">
        <SelectWar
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
  render: function InlineVariant() {
    const [value, setValue] = useState<number | null>(null)
    return (
      <p>
        Deploy Fabius with 4 legions to the{" "}
        <SelectWar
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
