import { useState } from "react"

import type { Meta, StoryObj } from "@storybook/react"

import NumberField from "./NumberField"

const meta: Meta<typeof NumberField> = {
  component: NumberField,
  parameters: {
    layout: "padded",
  },
}

export default meta
type Story = StoryObj<typeof NumberField>

// Wrap in state so the controls panel and interactions actually work
const Controlled = (args: React.ComponentProps<typeof NumberField>) => {
  const [value, setValue] = useState(args.value)
  return <NumberField {...args} value={value} onChange={setValue} />
}

export const WithSlider: Story = {
  render: (args) => <Controlled {...args} />,
  args: {
    variant: "form",
    label: "Legions",
    value: 3,
    min: 0,
    max: 10,
  },
}

export const NoSlider: Story = {
  render: (args) => <Controlled {...args} />,
  args: {
    variant: "form",
    label: "Talents",
    value: 0,
    min: 0,
  },
  parameters: {
    docs: {
      description: {
        story: "When only min (or only max) is provided, the slider is hidden.",
      },
    },
  },
}

export const Unbounded: Story = {
  render: (args) => <Controlled {...args} />,
  args: {
    variant: "form",
    label: "Count",
    value: 5,
  },
  parameters: {
    docs: {
      description: {
        story: "No min or max — both +/- buttons stay enabled at all times.",
      },
    },
  },
}

export const AtMinimum: Story = {
  render: (args) => <Controlled {...args} />,
  args: {
    variant: "form",
    label: "Legions",
    value: 0,
    min: 0,
    max: 10,
  },
}

export const AtMaximum: Story = {
  render: (args) => <Controlled {...args} />,
  args: {
    variant: "form",
    label: "Legions",
    value: 10,
    min: 0,
    max: 10,
  },
}

export const ZeroRange: Story = {
  render: (args) => <Controlled {...args} />,
  args: {
    variant: "form",
    label: "Bribe",
    value: 0,
    min: 0,
    max: 0,
  },
  parameters: {
    docs: {
      description: {
        story:
          "When min equals max, both buttons are disabled and the slider is hidden.",
      },
    },
  },
}

export const Inline: Story = {
  render: function Inline(args) {
    const [value, setValue] = useState(args.value)
    return (
      <p>
        Deploy{" "}
        <NumberField {...args} value={value} onChange={setValue} />{" "}
        legions to the province.
      </p>
    )
  },
  args: {
    variant: "inline",
    value: 3,
    min: 0,
    max: 10,
  },
}
