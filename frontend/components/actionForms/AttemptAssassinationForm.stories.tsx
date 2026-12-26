import type { Meta, StoryObj } from "@storybook/react"

import { FormWrapper } from "@/storyHelpers/FormWrapper"
import {
  makeAvailableAction,
  makeFaction,
  makePrivateFaction,
  makePrivateGameState,
  makePublicGameState,
  makeSenator,
} from "@/storyHelpers/storyFactories"
import AttemptAssassinationForm from "./AttemptAssassinationForm"

const meta: Meta = {
  title: "Action Forms/Attempt Assassination",
  parameters: { layout: "padded" },
}
export default meta
type Story = StoryObj

export const Default: Story = {
  render: function AttemptAssassination() {
    return (
      <FormWrapper>
        {({ selection, setSelection, dialogRef, onDialogClose, onCancel, loading, feedback, submit }) => (
          <AttemptAssassinationForm
            availableAction={makeAvailableAction(
              7,
              1,
              "Attempt Assassination",
              "attempt_assassination",
            )}
            publicGameState={makePublicGameState({
              senators: [
                makeSenator(1, "Cornelius", { faction: 1 }),
                makeSenator(2, "Scipio", { faction: 1 }),
                makeSenator(3, "Fabius", { faction: 2 }),
                makeSenator(4, "Flamininus", { faction: 2 }),
                makeSenator(5, "Caesar", { faction: 3 }),
              ],
              factions: [
                makeFaction(1, "Cornelii"),
                makeFaction(2, "Fabii"),
                makeFaction(3, "Julii"),
              ],
            })}
            privateGameState={makePrivateGameState(
              makePrivateFaction(1, "Cornelii", { cards: ["assassin"] }),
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
