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
import AttemptPersuasionForm from "./AttemptPersuasionForm"

const meta: Meta = {
  title: "Action Forms/Attempt Persuasion",
  parameters: { layout: "padded" },
}
export default meta
type Story = StoryObj

export const Default: Story = {
  render: function AttemptPersuasion() {
    return (
      <FormWrapper>
        {({ selection, setSelection, dialogRef, onDialogClose, onCancel, loading, feedback, submit }) => (
          <AttemptPersuasionForm
            availableAction={makeAvailableAction(
              1,
              1,
              "Attempt persuasion",
              "attempt_persuasion",
            )}
            publicGameState={makePublicGameState({
              senators: [
                makeSenator(1, "Cornelius", {
                  faction: 1,
                  oratory: 4,
                  influence: 6,
                  talents: 5,
                }),
                makeSenator(2, "Scipio", {
                  faction: 1,
                  oratory: 2,
                  influence: 2,
                  talents: 2,
                }),
                makeSenator(3, "Fabius", {
                  faction: 2,
                  loyalty: 4,
                  talents: 1,
                }),
                makeSenator(4, "Flamininus", {
                  faction: 2,
                  loyalty: 4,
                  talents: 0,
                }),
                makeSenator(5, "Caesar", { faction: 3, loyalty: 4 }),
                makeSenator(6, "Crassus", {
                  faction: null,
                  loyalty: 5,
                  talents: 2,
                }),
              ],
              factions: [
                makeFaction(1, "Cornelii"),
                makeFaction(2, "Fabii"),
                makeFaction(3, "Julii"),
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
