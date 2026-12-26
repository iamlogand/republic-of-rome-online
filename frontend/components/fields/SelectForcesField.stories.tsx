import { useState } from "react"

import type { Meta, StoryObj } from "@storybook/react"

import { makeFleet, makeLegion } from "@/storyHelpers/storyFactories"

import SelectForcesField from "./SelectForcesField"

const allLegions = [
  makeLegion(1, 1, "I"),
  makeLegion(2, 2, "II"),
  makeLegion(3, 3, "III"),
  makeLegion(4, 4, "IV"),
  makeLegion(5, 5, "V"),
  makeLegion(6, 6, "VI"),
  makeLegion(7, 7, "VII"),
  makeLegion(8, 8, "VIII"),
  makeLegion(9, 9, "IX"),
  makeLegion(10, 10, "X"),
  makeLegion(11, 11, "XI"),
  makeLegion(12, 12, "XII"),
  makeLegion(13, 13, "XIII"),
  makeLegion(14, 14, "XIV"),
  makeLegion(15, 15, "XV"),
  makeLegion(16, 16, "XVI"),
  makeLegion(17, 17, "XVII"),
  makeLegion(18, 18, "XVIII"),
  makeLegion(19, 19, "XIX"),
  makeLegion(20, 20, "XX"),
]

const allFleets = [
  makeFleet(21, 1, "I"),
  makeFleet(22, 2, "II"),
  makeFleet(23, 3, "III"),
  makeFleet(24, 4, "IV"),
  makeFleet(25, 5, "V"),
  makeFleet(26, 6, "VI"),
  makeFleet(27, 7, "VII"),
  makeFleet(28, 8, "VIII"),
  makeFleet(29, 9, "IX"),
  makeFleet(30, 10, "X"),
  makeFleet(31, 11, "XI"),
  makeFleet(32, 12, "XII"),
  makeFleet(33, 13, "XIII"),
  makeFleet(34, 14, "XIV"),
  makeFleet(35, 15, "XV"),
  makeFleet(36, 16, "XVI"),
  makeFleet(37, 17, "XVII"),
  makeFleet(38, 18, "XVIII"),
  makeFleet(39, 19, "XIX"),
  makeFleet(40, 20, "XX"),
]

interface StoryArgs {
  legionCount: number
  fleetCount: number
}

const meta: Meta = {
  component: SelectForcesField,
  parameters: {
    layout: "padded",
  },
  argTypes: {
    legionCount: {
      control: { type: "range", min: 0, max: allLegions.length },
    },
    fleetCount: {
      control: { type: "range", min: 0, max: allFleets.length },
    },
  },
  args: {
    legionCount: allLegions.length,
    fleetCount: allFleets.length,
  },
}

export default meta
type Story = StoryObj<StoryArgs>

export const FormVariant: Story = {
  render: function FormVariant({
    legionCount,
    fleetCount,
  }) {
    const [legionIds, setLegionIds] = useState<number[]>([])
    const [fleetIds, setFleetIds] = useState<number[]>([])
    const legions = allLegions.slice(0, legionCount)
    const fleets = allFleets.slice(0, fleetCount)
    return (
      <div className="w-64">
        <SelectForcesField
          variant="form"
          label="Forces"
          legionIds={legionIds}
          fleetIds={fleetIds}
          availableLegions={legions}
          availableFleets={fleets}
          onChange={(newLegionIds, newFleetIds) => {
            setLegionIds(newLegionIds)
            setFleetIds(newFleetIds)
          }}
        />
      </div>
    )
  },
}

export const InlineVariant: Story = {
  render: function InlineVariant({
    legionCount,
    fleetCount,
  }) {
    const [legionIds, setLegionIds] = useState<number[]>([])
    const [fleetIds, setFleetIds] = useState<number[]>([])
    const legions = allLegions.slice(0, legionCount)
    const fleets = allFleets.slice(0, fleetCount)
    return (
      <p>
        Deploy Fabius with{" "}
        <SelectForcesField
          variant="inline"
          legionIds={legionIds}
          fleetIds={fleetIds}
          availableLegions={legions}
          availableFleets={fleets}
          onChange={(newLegionIds, newFleetIds) => {
            setLegionIds(newLegionIds)
            setFleetIds(newFleetIds)
          }}
        />{" "}
        to the 1st Punic War.
      </p>
    )
  },
}
