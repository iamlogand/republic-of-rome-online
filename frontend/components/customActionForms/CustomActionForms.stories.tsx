import React, { useState } from "react"

import type { Meta, StoryObj } from "@storybook/react"

import AvailableAction from "@/classes/AvailableAction"
import Campaign from "@/classes/Campaign"
import Faction from "@/classes/Faction"
import Fleet from "@/classes/Fleet"
import Legion from "@/classes/Legion"
import PrivateFaction from "@/classes/PrivateFaction"
import PrivateGameState from "@/classes/PrivateGameState"
import PublicGameState from "@/classes/PublicGameState"
import Senator from "@/classes/Senator"
import War from "@/classes/War"
import { ActionSelection } from "@/components/GenericActionForm"
import { SetSelection } from "@/types/setSelection"

import AdvancedVoteForm from "./AdvancedVoteForm"
import AttemptAssassinationForm from "./AttemptAssassinationForm"
import AttemptPersuasionForm from "./AttemptPersuasionForm"
import CounterBribeForm from "./CounterBribeForm"
import ContinuePersuasionForm from "./ContinuePersuasionForm"
import PlaySecretBodyguardForm from "./PlaySecretBodyguardForm"
import PressureKnightsForm from "./PressureKnightsForm"
import ProposeDeployingForcesForm from "./ProposeDeployingForcesForm"
import ProposeReplacingProconsulForm from "./ProposeReplacingProconsulForm"
import RedistributeTalentsForm from "./RedistributeTalentsForm"

const meta: Meta = {
  title: "Custom Action Forms",
  parameters: { layout: "padded" },
}
export default meta
type Story = StoryObj

// ---- Factories ----

const makeSenator = (
  id: number,
  familyName: string,
  options: {
    faction?: number | null
    titles?: string[]
    statusItems?: string[]
    oratory?: number
    influence?: number
    loyalty?: number
    talents?: number
    knights?: number
    votes?: number
    military?: number
  } = {},
): Senator =>
  new Senator({
    id,
    game: 1,
    family_name: familyName,
    statesman_name: "",
    family: true,
    code: familyName.slice(0, 3).toUpperCase(),
    faction: options.faction ?? null,
    alive: true,
    rebel: false,
    captor: null,
    military: options.military ?? 3,
    oratory: options.oratory ?? 3,
    loyalty: options.loyalty ?? 7,
    influence: options.influence ?? 2,
    popularity: 0,
    knights: options.knights ?? 0,
    talents: options.talents ?? 2,
    votes: options.votes ?? 1,
    ransom: 0,
    status_items: options.statusItems ?? [],
    titles: options.titles ?? [],
    concessions: [],
    corrupt_concessions: [],
    location: "Rome",
    display_name: familyName,
  })

const makeFaction = (
  id: number,
  displayName: string,
  statusItems: string[] = [],
): Faction =>
  new Faction({
    id,
    player: { id, username: displayName },
    position: id,
    card_count: 0,
    status_items: statusItems,
    display_name: displayName,
  })

const makeWar = (id: number, name: string): War =>
  new War({
    id,
    game_id: 1,
    name,
    series_name: null,
    index: id,
    land_strength: 10,
    fleet_support: 5,
    naval_strength: 5,
    disaster_numbers: [],
    standoff_numbers: [],
    spoils: 3,
    famine: false,
    location: "Africa",
    status: "active",
    unprosecuted: false,
    rhodian_alliance: false,
  })

const makeLegion = (id: number, number: number, name: string): Legion =>
  new Legion({
    id,
    game: 1,
    number,
    veteran: false,
    allegiance: null,
    name,
    strength: 1,
    campaign: null,
  })

const makeFleet = (id: number, number: number, name: string): Fleet =>
  new Fleet({
    id,
    game: 1,
    number,
    name,
    campaign: null,
  })

const makeAvailableAction = (
  id: number,
  faction: number,
  name: string,
  identifier: string,
): AvailableAction =>
  new AvailableAction({
    id,
    game: 1,
    faction,
    base_name: name,
    variant_name: null,
    name,
    position: 1,
    field_descriptors: [],
    context: {},
    identifier,
  })

// Bypasses PublicGameState's constructor to avoid dealing with its data-mapping layer
const makePublicGameState = (
  overrides: Partial<PublicGameState> = {},
): PublicGameState => {
  const state = Object.create(PublicGameState.prototype) as PublicGameState
  Object.assign(state, {
    campaigns: [],
    enemyLeaders: [],
    factions: [],
    fleets: [],
    game: undefined,
    legions: [],
    logs: [],
    measures: [],
    motions: [],
    pendingDecisions: [],
    provinces: [],
    senators: [],
    wars: [],
    ...overrides,
  })
  return state
}

// publicGameState.game is intentionally left undefined so that submit() short-circuits
// and no network calls are made in Storybook.

const makePrivateGameState = (faction?: PrivateFaction): PrivateGameState => {
  const state = Object.create(PrivateGameState.prototype) as PrivateGameState
  Object.assign(state, { availableActions: [], faction })
  return state
}

const makePrivateFaction = (
  id: number,
  displayName: string,
  options: { treasury?: number; cards?: string[] } = {},
): PrivateFaction =>
  new PrivateFaction({
    id,
    player: { id, username: displayName },
    position: id,
    treasury: options.treasury ?? 10,
    cards: options.cards ?? [],
    card_count: options.cards?.length ?? 0,
    status_items: [],
    display_name: displayName,
  })

// ---- Selection wrapper ----

function FormWrapper({
  children,
}: {
  children: (props: {
    selection: ActionSelection
    setSelection: (update: SetSelection) => void
  }) => React.ReactNode
}) {
  const [selection, setSelectionState] = useState<ActionSelection>({})
  const setSelection = (update: SetSelection) => {
    setSelectionState((prev) =>
      typeof update === "function" ? update(prev) : update,
    )
  }
  return <>{children({ selection, setSelection })}</>
}

// ---- Stories ----

export const AttemptPersuasion: Story = {
  render: function AttemptPersuasion() {
    return (
      <FormWrapper>
        {({ selection, setSelection }) => (
          <AttemptPersuasionForm
            availableAction={makeAvailableAction(
              1,
              1,
              "Attempt persuasion",
              "attempt_persuasion",
            )}
            publicGameState={makePublicGameState({
              senators: [
                // My faction: strong persuader and weak one (Scipio is filtered out)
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
                // Targets in other factions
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
                // Unaligned target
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
            onSubmitSuccess={() => {}}
          />
        )}
      </FormWrapper>
    )
  },
}

export const CounterBribe: Story = {
  render: function CounterBribe() {
    return (
      <FormWrapper>
        {({ selection, setSelection }) => (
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
            onSubmitSuccess={() => {}}
          />
        )}
      </FormWrapper>
    )
  },
}

export const ContinuePersuasion: Story = {
  render: function ContinuePersuasion() {
    return (
      <FormWrapper>
        {({ selection, setSelection }) => (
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
            onSubmitSuccess={() => {}}
          />
        )}
      </FormWrapper>
    )
  },
}

export const PlaySecretBodyguard: Story = {
  render: function PlaySecretBodyguard() {
    return (
      <FormWrapper>
        {({ selection, setSelection }) => (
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
            onSubmitSuccess={() => {}}
          />
        )}
      </FormWrapper>
    )
  },
}

export const RedistributeTalents: Story = {
  render: function RedistributeTalents() {
    return (
      <FormWrapper>
        {({ selection, setSelection }) => (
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
            onSubmitSuccess={() => {}}
          />
        )}
      </FormWrapper>
    )
  },
}

export const PressureKnights: Story = {
  render: function PressureKnights() {
    return (
      <FormWrapper>
        {({ selection, setSelection }) => (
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
            onSubmitSuccess={() => {}}
          />
        )}
      </FormWrapper>
    )
  },
}

export const AttemptAssassination: Story = {
  render: function AttemptAssassination() {
    return (
      <FormWrapper>
        {({ selection, setSelection }) => (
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
            onSubmitSuccess={() => {}}
          />
        )}
      </FormWrapper>
    )
  },
}

export const AdvancedVote: Story = {
  render: function AdvancedVote() {
    return (
      <FormWrapper>
        {({ selection, setSelection }) => (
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
            onSubmitSuccess={() => {}}
          />
        )}
      </FormWrapper>
    )
  },
}

export const ProposeDeployingForces: Story = {
  render: function ProposeDeployingForces() {
    return (
      <FormWrapper>
        {({ selection, setSelection }) => (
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
            onSubmitSuccess={() => {}}
          />
        )}
      </FormWrapper>
    )
  },
}

export const ProposeReplacingProconsul: Story = {
  render: function ProposeReplacingProconsul() {
    const war = makeWar(1, "1st Punic War")
    return (
      <FormWrapper>
        {({ selection, setSelection }) => (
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
                  commander: 2, // Fabius
                  master_of_horse: null,
                  war: war.id,
                  land_victory: false,
                  display_name: "Fabius",
                }),
              ],
              wars: [war],
            })}
            privateGameState={makePrivateGameState(
              makePrivateFaction(1, "Cornelii"),
            )}
            selection={selection}
            setSelection={setSelection}
            onSubmitSuccess={() => {}}
          />
        )}
      </FormWrapper>
    )
  },
}
