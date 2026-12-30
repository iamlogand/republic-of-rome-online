import type { Meta, StoryObj } from "@storybook/react"

import { FormWrapper } from "@/storyHelpers/FormWrapper"
import {
  makeAvailableAction,
  makePrivateFaction,
  makePrivateGameState,
  makePublicGameState,
  makeSenator,
} from "@/storyHelpers/storyFactories"
import PressureKnightsForm from "./PressureKnightsForm"

const meta: Meta = {
  title: "Action Forms/Pressure Knights",
  parameters: { layout: "padded" },
}
export default meta
type Story = StoryObj

export const Default: Story = {
  render: function PressureKnights() {
    return (
      <FormWrapper>
        {({ selection, setSelection, dialogRef, onDialogClose, onCancel, loading, feedback, submit }) => (
          <PressureKnightsForm
            availableAction={makeAvailableAction(
              6,
              1,
              "Pressure Knights",
              "pressure_knights",
            )}
            publicGameState={makePublicGameState({
              senators: [
                makeSenator(1, "Cornelius", { faction: 1, knights: 3 }),
                makeSenator(2, "Scipio", { faction: 1, knights: 2 }),
              ],
            })}
            privateGameState={makePrivateGameState(
              makePrivateFaction(1, "Cornelii"),
            )}
            selection={selection}
            setSelection={setSelection}
            dialogRef={dialogRef}
            onDialogClose={onDialogClose}
            onCancel={onCancel}
            loading={loading}
            feedback={feedback}
            submit={submit}
            onSubmitSuccess={() => {}}
          />
        )}
      </FormWrapper>
    )
  },
}
