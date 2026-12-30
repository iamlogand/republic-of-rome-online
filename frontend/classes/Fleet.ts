export interface FleetData {
  id: number
  game: number
  number: number
  name: string
  campaign: number | null
  destroyed: boolean
}

class Fleet {
  id: number
  game: number
  number: number
  name: string
  campaign: number | null
  destroyed: boolean

  constructor(data: FleetData) {
    this.id = data.id
    this.game = data.game
    this.number = data.number
    this.name = data.name
    this.campaign = data.campaign
    this.destroyed = data.destroyed
  }
}

export default Fleet
