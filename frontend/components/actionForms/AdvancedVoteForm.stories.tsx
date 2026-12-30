import type { Meta, StoryObj } from "@storybook/react"

import { FormWrapper } from "@/storyHelpers/FormWrapper"
import {
  makeAvailableAction,
  makePrivateFaction,
  makePrivateGameState,
  makePublicGameState,
  makeSenator,
} from "@/storyHelpers/storyFactories"
import AdvancedVoteForm from "./AdvancedVoteForm"

const meta: Meta = {
  title: "Action Forms/Advanced Vote",
  parameters: { layout: "padded" },
}
export default meta
type Story = StoryObj

export const Default: Story = {
  render: function AdvancedVote() {
    return (
      <FormWrapper>
        {({ selection, setSelection, dialogRef, onDialogClose, onCancel, loading, feedback, submit }) => (
          <AdvancedVoteForm
            availableAction={makeAvailableAction(
              8,
              1,
              "Advanced vote",
              "advanced_vote",
            )}
            publicGameState={makePublicGameState({
              senators: [
                makeSenator(1, "Cornelius", { faction: 1, votes: 4, talents: 5 }),
                makeSenator(2, "Scipio", { faction: 1, votes: 2, talents: 3 }),
                makeSenator(3, "Flamininus", {
                  faction: 1,
                  votes: 1,
                  talents: 1,
                }),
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
