export interface MeasureData {
  id: number
  motion: number
  type: string
  position: number
  parameters: Record<string, unknown>
  parameter_options: Record<string, unknown>
  validation_errors: string[]
  consent_required: boolean
  consent_requested: boolean
  consent_granted: boolean
  consent_senator: number | null
}

class Measure {
  id: number
  motion: number
  type: string
  position: number
  parameters: Record<string, unknown>
  parameterOptions: Record<string, unknown>
  validationErrors: string[]
  consentRequired: boolean
  consentRequested: boolean
  consentGranted: boolean
  consentSenator: number | null

  constructor(data: MeasureData) {
    this.id = data.id
    this.motion = data.motion
    this.type = data.type
    this.position = data.position
    this.parameters = data.parameters
    this.parameterOptions = data.parameter_options
    this.validationErrors = data.validation_errors
    this.consentRequired = data.consent_required
    this.consentRequested = data.consent_requested
    this.consentGranted = data.consent_granted
    this.consentSenator = data.consent_senator
  }
}

export default Measure
