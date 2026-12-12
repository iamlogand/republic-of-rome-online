export interface SubMotionData {
  id: number
  motion: number
  type: string
  position: number
  parameters: Record<string, unknown>
}

class SubMotion {
  id: number
  motion: number
  type: string
  position: number
  parameters: Record<string, unknown>

  constructor(data: SubMotionData) {
    this.id = data.id
    this.motion = data.motion
    this.type = data.type
    this.position = data.position
    this.parameters = data.parameters
  }
}

export default SubMotion
