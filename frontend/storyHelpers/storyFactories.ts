import AvailableAction from "@/classes/AvailableAction"
import Campaign from "@/classes/Campaign"
import Faction from "@/classes/Faction"
import Fleet from "@/classes/Fleet"
import Legion from "@/classes/Legion"
import PrivateFaction from "@/classes/PrivateFaction"
import PrivateGameState from "@/classes/PrivateGameState"
import Province from "@/classes/Province"
import PublicGameState from "@/classes/PublicGameState"
import Senator from "@/classes/Senator"
import War from "@/classes/War"

export const makeSenator = (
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

export const makeFaction = (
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

export const makeWar = (id: number, name: string): War =>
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

export const makeLegion = (
  id: number,
  number: number,
  name: string,
): Legion =>
  new Legion({
    id,
    game: 1,
    number,
    veteran: false,
    allegiance: null,
    name,
    strength: 1,
    campaign: null,
    destroyed: false,
  })

export const makeFleet = (id: number, number: number, name: string): Fleet =>
  new Fleet({
    id,
    game: 1,
    number,
    name,
    campaign: null,
    destroyed: false,
  })

export const makeCampaign = (
  id: number,
  displayName: string,
  commander: number,
  war: number,
): Campaign =>
  new Campaign({
    id,
    game: 1,
    commander,
    master_of_horse: null,
    war,
    land_victory: false,
    display_name: displayName,
    dissolved: false,
  })

export const makeProvince = (id: number, name: string): Province =>
  new Province({
    id,
    game: 1,
    name,
    developed: false,
    frontier: false,
    governor: null,
    term: null,
    recently_elected: false,
  })

export const makeAvailableAction = (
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
export const makePublicGameState = (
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

export const makePrivateGameState = (
  faction?: PrivateFaction,
): PrivateGameState => {
  const state = Object.create(PrivateGameState.prototype) as PrivateGameState
  Object.assign(state, { availableActions: [], faction })
  return state
}

export const makePrivateFaction = (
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
