import type { Meta, StoryObj } from "@storybook/react"

import { FormWrapper } from "@/storyHelpers/FormWrapper"
import {
  makeAvailableAction,
  makeFaction,
  makeFleet,
  makeLegion,
  makePrivateFaction,
  makePrivateGameState,
  makePublicGameState,
  makeSenator,
  makeWar,
} from "@/storyHelpers/storyFactories"
import ProposeDeployingForcesForm from "./ProposeDeployingForcesForm"

const meta: Meta = {
  title: "Action Forms/Propose Deploying Forces",
  parameters: { layout: "padded" },
}
export default meta
type Story = StoryObj

export const Default: Story = {
  render: function ProposeDeployingForces() {
    return (
      <FormWrapper>
        {({ selection, setSelection, dialogRef, onDialogClose, onCancel, loading, feedback, submit }) => (
          <ProposeDeployingForcesForm
            availableAction={makeAvailableAction(
              9,
              1,
              "Propose deploying forces",
              "propose_deploying_forces",
            )}
            publicGameState={makePublicGameState({
              senators: [
                makeSenator(1, "Cornelius", {
                  faction: 1,
                  titles: ["Rome Consul"],
                  military: 4,
                }),
                makeSenator(2, "Scipio", {
                  faction: 2,
                  titles: ["Field Consul"],
                  military: 5,
                }),
              ],
              factions: [makeFaction(1, "Cornelii"), makeFaction(2, "Fabii")],
              legions: [
                makeLegion(1, 1, "I"),
                makeLegion(2, 2, "II"),
                makeLegion(3, 3, "III"),
                makeLegion(4, 4, "IV"),
              ],
              fleets: [makeFleet(5, 1, "I"), makeFleet(6, 2, "II")],
              wars: [makeWar(1, "1st Punic War"), makeWar(2, "2nd Punic War")],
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
