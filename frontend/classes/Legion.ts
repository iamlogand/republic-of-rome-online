export interface LegionData {
  id: number
  game: number
  number: number
  veteran: boolean
  allegiance: number | null
  name: string
  strength: number
  campaign: number | null
  destroyed: boolean
}

class Legion {
  id: number
  game: number
  number: number
  veteran: boolean
  allegiance: number | null
  name: string
  strength: number
  campaign: number | null
  destroyed: boolean

  constructor(data: LegionData) {
    this.id = data.id
    this.game = data.game
    this.number = data.number
    this.veteran = data.veteran
    this.allegiance = data.allegiance
    this.name = data.name
    this.strength = data.strength
    this.campaign = data.campaign
    this.destroyed = data.destroyed
  }
}

export default Legion
