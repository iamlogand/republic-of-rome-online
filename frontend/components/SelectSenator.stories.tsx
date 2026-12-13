import { useState } from "react"

import type { Meta, StoryObj } from "@storybook/react"

import Faction from "@/classes/Faction"
import Senator from "@/classes/Senator"

import SelectSenator from "./SelectSenator"

const meta: Meta<typeof SelectSenator> = {
  component: SelectSenator,
  parameters: {
    layout: "padded",
  },
}

export default meta
type Story = StoryObj<typeof SelectSenator>

const makeSenator = (
  id: number,
  displayName: string,
  faction: number | null = null,
): Senator =>
  new Senator({
    id,
    game: 1,
    family_name: displayName,
    statesman_name: "",
    family: true,
    code: "",
    faction,
    alive: true,
    rebel: false,
    captor: null,
    military: 0,
    oratory: 0,
    loyalty: 0,
    influence: 0,
    popularity: 0,
    knights: 0,
    talents: 0,
    votes: 0,
    ransom: 0,
    status_items: [],
    titles: [],
    concessions: [],
    corrupt_concessions: [],
    location: "Rome",
    display_name: displayName,
  })

const makeFaction = (id: number, displayName: string): Faction =>
  new Faction({
    id,
    player: { id, username: displayName },
    position: id,
    card_count: 0,
    status_items: [],
    display_name: displayName,
  })

const factions = [
  makeFaction(1, "The Optimates"),
  makeFaction(2, "The Populists"),
  makeFaction(3, "The Imperials"),
]

const senators = [
  makeSenator(1, "Aurelius", 1),
  makeSenator(2, "Cornelius", 1),
  makeSenator(3, "Fabius", 2),
  makeSenator(4, "Flamininus", 2),
  makeSenator(5, "Scipio", 3),
  makeSenator(6, "Calpurnicus", 3),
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
