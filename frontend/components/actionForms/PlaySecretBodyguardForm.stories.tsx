import type { Meta, StoryObj } from "@storybook/react"

import { FormWrapper } from "@/storyHelpers/FormWrapper"
import {
  makeAvailableAction,
  makePrivateFaction,
  makePrivateGameState,
  makePublicGameState,
} from "@/storyHelpers/storyFactories"
import PlaySecretBodyguardForm from "./PlaySecretBodyguardForm"

const meta: Meta = {
  title: "Action Forms/Play Secret Bodyguard",
  parameters: { layout: "padded" },
}
export default meta
type Story = StoryObj

export const Default: Story = {
  render: function PlaySecretBodyguard() {
    return (
      <FormWrapper>
        {({ selection, setSelection, dialogRef, onDialogClose, onCancel, loading, feedback, submit }) => (
          <PlaySecretBodyguardForm
            availableAction={makeAvailableAction(
              4,
              1,
              "Play Secret Bodyguard",
              "play_secret_bodyguard",
            )}
            publicGameState={makePublicGameState()}
            privateGameState={makePrivateGameState(
              makePrivateFaction(1, "Cornelii", {
                cards: ["secret bodyguard", "secret bodyguard"],
              }),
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
