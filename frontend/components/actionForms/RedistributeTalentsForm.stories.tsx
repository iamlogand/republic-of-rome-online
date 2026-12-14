import type { Meta, StoryObj } from "@storybook/react"

import { FormWrapper } from "@/storyHelpers/FormWrapper"
import {
  makeAvailableAction,
  makePrivateFaction,
  makePrivateGameState,
  makePublicGameState,
  makeSenator,
} from "@/storyHelpers/storyFactories"
import RedistributeTalentsForm from "./RedistributeTalentsForm"

const meta: Meta = {
  title: "Action Forms/Redistribute Talents",
  parameters: { layout: "padded" },
}
export default meta
type Story = StoryObj

export const Default: Story = {
  render: function RedistributeTalents() {
    return (
      <FormWrapper>
        {({ selection, setSelection, dialogRef, onDialogClose, onCancel, loading, feedback, submit }) => (
          <RedistributeTalentsForm
            availableAction={makeAvailableAction(
              5,
              1,
              "Redistribute talents",
              "redistribute_talents",
            )}
            publicGameState={makePublicGameState({
              senators: [
                makeSenator(1, "Cornelius", { faction: 1, talents: 7 }),
                makeSenator(2, "Scipio", { faction: 1, talents: 4 }),
                makeSenator(3, "Flamininus", { faction: 1, talents: 2 }),
              ],
            })}
            privateGameState={makePrivateGameState(
              makePrivateFaction(1, "Cornelii", { treasury: 8 }),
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
