import { useState } from "react"

import type { Meta, StoryObj } from "@storybook/react"

import Fleet from "@/classes/Fleet"
import Legion from "@/classes/Legion"

import SelectForces from "./SelectForces"

const meta: Meta<typeof SelectForces> = {
  component: SelectForces,
  parameters: {
    layout: "padded",
  },
}

export default meta
type Story = StoryObj<typeof SelectForces>

const makeLegion = (id: number, number: number, name: string): Legion =>
  new Legion({
    id,
    game: 1,
    number,
    veteran: false,
    allegiance: null,
    name,
    strength: 1,
    campaign: null,
  })

const makeFleet = (id: number, number: number, name: string): Fleet =>
  new Fleet({
    id,
    game: 1,
    number,
    name,
    campaign: null,
  })

const legions = [
  makeLegion(1, 1, "I"),
  makeLegion(2, 2, "II"),
  makeLegion(3, 3, "III"),
  makeLegion(4, 4, "IV"),
]

const fleets = [
  makeFleet(5, 1, "I"),
  makeFleet(6, 2, "II"),
]

export const FormVariant: Story = {
  render: function FormVariant() {
    const [legionIds, setLegionIds] = useState<number[]>([])
    const [fleetIds, setFleetIds] = useState<number[]>([])
    return (
      <div className="w-64">
      <SelectForces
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
  render: function InlineVariant() {
    const [legionIds, setLegionIds] = useState<number[]>([])
    const [fleetIds, setFleetIds] = useState<number[]>([])
    return (
      <p>
        Deploy Fabius with{" "}
        <SelectForces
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
