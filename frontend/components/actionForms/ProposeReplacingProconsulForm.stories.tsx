import type { Meta, StoryObj } from "@storybook/react"

import Campaign from "@/classes/Campaign"

import { FormWrapper } from "@/storyHelpers/FormWrapper"
import {
  makeAvailableAction,
  makeFaction,
  makePrivateFaction,
  makePrivateGameState,
  makePublicGameState,
  makeSenator,
  makeWar,
} from "@/storyHelpers/storyFactories"
import ProposeReplacingProconsulForm from "./ProposeReplacingProconsulForm"

const meta: Meta = {
  title: "Action Forms/Propose Replacing Proconsul",
  parameters: { layout: "padded" },
}
export default meta
type Story = StoryObj

export const Default: Story = {
  render: function ProposeReplacingProconsul() {
    const war = makeWar(1, "1st Punic War")
    return (
      <FormWrapper>
        {({ selection, setSelection, dialogRef, onDialogClose, onCancel, loading, feedback, submit }) => (
          <ProposeReplacingProconsulForm
            availableAction={makeAvailableAction(
              10,
              1,
              "Propose replacing proconsul",
              "propose_replacing_proconsul",
            )}
            publicGameState={makePublicGameState({
              senators: [
                makeSenator(1, "Cornelius", {
                  faction: 1,
                  titles: ["Rome Consul"],
                  military: 4,
                }),
                makeSenator(2, "Fabius", {
                  faction: 2,
                  titles: ["Proconsul"],
                  military: 3,
                }),
              ],
              factions: [makeFaction(1, "Cornelii"), makeFaction(2, "Fabii")],
              campaigns: [
                new Campaign({
                  id: 1,
                  game: 1,
                  commander: 2,
                  master_of_horse: null,
                  war: war.id,
                  land_victory: false,
                  display_name: "Fabius",
                  dissolved: false,
                }),
              ],
              wars: [war],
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
