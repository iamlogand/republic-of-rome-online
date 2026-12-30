import { useState } from "react"

import type { Meta, StoryObj } from "@storybook/react"

import { makeFaction, makeSenator } from "@/storyHelpers/storyFactories"

import SelectSenatorField from "./SelectSenatorField"

const allFactions = [
  makeFaction(1, "Faction 1"),
  makeFaction(2, "Faction 2"),
  makeFaction(3, "Faction 3"),
  makeFaction(4, "Faction 4"),
]

const allSenators = [
  // Family senators
  makeSenator(1, "Cornelius", { faction: 1 }),
  makeSenator(2, "Fabius", { faction: 1 }),
  makeSenator(3, "Valerius", { faction: 1 }),
  makeSenator(4, "Julius", { faction: 2 }),
  makeSenator(5, "Claudius", { faction: 2 }),
  makeSenator(6, "Manlius", { faction: 2 }),
  makeSenator(7, "Fulvius", { faction: 3 }),
  makeSenator(8, "Furius", { faction: 3 }),
  makeSenator(9, "Aurelius", { faction: 3 }),
  makeSenator(10, "Junius", { faction: 3 }),
  makeSenator(11, "Papirius", { faction: 4 }),
  makeSenator(12, "Acilius", { faction: 4 }),
  makeSenator(13, "Flaminius", { faction: 4 }),
  makeSenator(14, "Aelius", { faction: 4 }),
  // Statesmen
  makeSenator(15, "P. Cornelius Scipio Africanus", { faction: 1 }),
  makeSenator(16, "Q. Fabius Maximus Cunctator", { faction: 1 }),
  makeSenator(17, "C. Julius Caesar", { faction: 2 }),
  makeSenator(18, "T. Quinctius Flamininus", { faction: 3 }),
  makeSenator(19, "M. Porcius Cato the Elder", { faction: 4 }),
  makeSenator(20, "Cn. Pompeius Magnus", { faction: 2 }),
]

interface StoryArgs {
  count: number
}

const meta: Meta = {
  component: SelectSenatorField,
  parameters: {
    layout: "padded",
  },
  argTypes: {
    count: {
      control: { type: "range", min: 0, max: allSenators.length },
    },
  },
  args: {
    count: allSenators.length,
  },
}

export default meta
type Story = StoryObj<StoryArgs>

export const FormVariant: Story = {
  render: function FormVariant({ count }) {
    const [value, setValue] = useState<number | null>(null)
    const senators = allSenators.slice(0, count)
    return (
      <div className="w-64">
        <SelectSenatorField
          variant="form"
          label="Assassin"
          value={value}
          senators={senators}
          factions={allFactions}
          onChange={setValue}
        />
      </div>
    )
  },
}

export const InlineVariant: Story = {
  render: function InlineVariant({ count }) {
    const [value, setValue] = useState<number | null>(null)
    const senators = allSenators.slice(0, count)
    return (
      <p>
        Send{" "}
        <SelectSenatorField
          variant="inline"
          value={value}
          senators={senators}
          factions={allFactions}
          onChange={setValue}
        />{" "}
        to the provinces.
      </p>
    )
  },
}
