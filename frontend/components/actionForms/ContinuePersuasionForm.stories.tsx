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
import ContinuePersuasionForm from "./ContinuePersuasionForm"

const meta: Meta = {
  title: "Action Forms/Continue Persuasion",
  parameters: { layout: "padded" },
}
export default meta
type Story = StoryObj

export const Default: Story = {
  render: function ContinuePersuasion() {
    return (
      <FormWrapper>
        {({ selection, setSelection, dialogRef, onDialogClose, onCancel, loading, feedback, submit }) => (
          <ContinuePersuasionForm
            availableAction={makeAvailableAction(
              3,
              2,
              "Continue persuasion attempt",
              "continue_persuasion",
            )}
            publicGameState={makePublicGameState({
              senators: [
                makeSenator(1, "Cornelius", {
                  faction: 2,
                  oratory: 4,
                  influence: 6,
                  talents: 5,
                  statusItems: ["persuader", "bribed 3"],
                }),
                makeSenator(2, "Fabius", {
                  faction: 1,
                  loyalty: 7,
                  talents: 2,
                  statusItems: ["persuasion target"],
                }),
              ],
              factions: [makeFaction(1, "Cornelii"), makeFaction(2, "Fabii")],
            })}
            privateGameState={makePrivateGameState(
              makePrivateFaction(2, "Fabii"),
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
