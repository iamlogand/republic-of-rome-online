export interface EnemyLeaderData {
  id: number
  game: number
  name: string
  series_name: string | null
  war_name: string | null
  strength: number
  disaster_number: number
  standoff_number: number
  active: boolean
  dead: boolean
}

class EnemyLeader {
  id: number
  game: number
  name: string
  seriesName: string | null
  warName: string | null
  strength: number
  disasterNumber: number
  standoffNumber: number
  active: boolean
  dead: boolean

  constructor(data: EnemyLeaderData) {
    this.id = data.id
    this.game = data.game
    this.name = data.name
    this.seriesName = data.series_name
    this.warName = data.war_name
    this.strength = data.strength
    this.disasterNumber = data.disaster_number
    this.standoffNumber = data.standoff_number
    this.active = data.active
    this.dead = data.dead
  }
}

export default EnemyLeader
