import { useState } from "react"

import type { Meta, StoryObj } from "@storybook/react"

import { makeCampaign } from "@/storyHelpers/storyFactories"

import SelectCampaignField from "./SelectCampaignField"

const allCampaigns = [
  makeCampaign(1, "Fabius vs. 1st Punic War", 1, 1),
  makeCampaign(2, "Scipio vs. 2nd Punic War", 2, 2),
  makeCampaign(3, "Flamininus vs. 1st Macedonian War", 3, 3),
  makeCampaign(4, "Paullus vs. 2nd Macedonian War", 4, 4),
  makeCampaign(5, "Aemilius vs. 3rd Macedonian War", 5, 5),
]

interface StoryArgs {
  count: number
}

const meta: Meta = {
  component: SelectCampaignField,
  parameters: {
    layout: "padded",
  },
  argTypes: {
    count: {
      control: { type: "range", min: 0, max: allCampaigns.length },
    },
  },
  args: {
    count: allCampaigns.length,
  },
}

export default meta
type Story = StoryObj<StoryArgs>

export const FormVariant: Story = {
  render: function FormVariant({ count }) {
    const [value, setValue] = useState<number | null>(null)
    const campaigns = allCampaigns.slice(0, count)
    return (
      <div className="w-64">
        <SelectCampaignField
          variant="form"
          label="Campaign"
          value={value}
          campaigns={campaigns}
          onChange={setValue}
        />
      </div>
    )
  },
}

export const InlineVariant: Story = {
  render: function InlineVariant({ count }) {
    const [value, setValue] = useState<number | null>(null)
    const campaigns = allCampaigns.slice(0, count)
    return (
      <p>
        Join{" "}
        <SelectCampaignField
          variant="inline"
          value={value}
          campaigns={campaigns}
          onChange={setValue}
        />{" "}
        as master of horse.
      </p>
    )
  },
}
