export interface MeasureData {
  id: number
  motion: number
  type: string
  position: number
  parameters: Record<string, unknown>
  parameter_options: Record<string, unknown>
}

class Measure {
  id: number
  motion: number
  type: string
  position: number
  parameters: Record<string, unknown>
  parameterOptions: Record<string, unknown>

  constructor(data: MeasureData) {
    this.id = data.id
    this.motion = data.motion
    this.type = data.type
    this.position = data.position
    this.parameters = data.parameters
    this.parameterOptions = data.parameter_options
  }
}

export default Measure
