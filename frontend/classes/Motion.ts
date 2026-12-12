export interface MotionData {
  id: number
  game: number
  status: string
  group_type: string | null
  owner: number
  proposed_via_tribune: boolean
  senator_votes: Record<string, { choice: string; count: number }>
  faction_voting_states: Record<
    string,
    { called_to_vote: boolean; done: boolean }
  >
  senator_roles: Record<string, string[]>
  available_measure_types: Record<
    string,
    { available: boolean; reasons: string[] }
  >
}

class Motion {
  id: number
  game: number
  status: string
  groupType: string | null
  owner: number
  proposedViaTribune: boolean
  senatorVotes: Record<string, { choice: string; count: number }>
  factionVotingStates: Record<string, { calledToVote: boolean; done: boolean }>
  senatorRoles: Record<string, string[]>
  availableMeasureTypes: Record<
    string,
    { available: boolean; reasons: string[] }
  >

  constructor(data: MotionData) {
    this.id = data.id
    this.game = data.game
    this.status = data.status
    this.groupType = data.group_type
    this.owner = data.owner
    this.proposedViaTribune = data.proposed_via_tribune
    this.senatorVotes = data.senator_votes
    this.senatorRoles = data.senator_roles
    this.availableMeasureTypes = data.available_measure_types
    this.factionVotingStates = {}
    for (const [key, value] of Object.entries(data.faction_voting_states)) {
      this.factionVotingStates[key] = {
        calledToVote: value.called_to_vote,
        done: value.done,
      }
    }
  }
}

export default Motion
