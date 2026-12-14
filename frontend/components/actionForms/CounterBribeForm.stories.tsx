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
import CounterBribeForm from "./CounterBribeForm"

const meta: Meta = {
  title: "Action Forms/Counter-Bribe",
  parameters: { layout: "padded" },
}
export default meta
type Story = StoryObj

export const Default: Story = {
  render: function CounterBribe() {
    return (
      <FormWrapper>
        {({ selection, setSelection, dialogRef, onDialogClose, onCancel, loading, feedback, submit }) => (
          <CounterBribeForm
            availableAction={makeAvailableAction(
              2,
              1,
              "Counter-bribe",
              "counter_bribe",
            )}
            publicGameState={makePublicGameState({
              senators: [
                makeSenator(1, "Cornelius", {
                  faction: 2,
                  oratory: 4,
                  influence: 6,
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
              makePrivateFaction(1, "Cornelii", { treasury: 15 }),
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
