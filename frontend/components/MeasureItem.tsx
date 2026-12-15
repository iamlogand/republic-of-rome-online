import Measure from "@/classes/Measure"
import PublicGameState from "@/classes/PublicGameState"

import DefaultMeasure from "./measures/DefaultMeasure"
import DeployForcesMeasure from "./measures/DeployForcesMeasure"

interface Props {
  measure: Measure
  publicGameState: PublicGameState
  onRemove?: () => void
  onUpdateParameters?: (parameters: Record<string, unknown>) => void
  disabled?: boolean
}

const MEASURE_COMPONENTS: Record<string, React.ComponentType<Props>> = {
  "deploy forces": DeployForcesMeasure,
}

const MeasureItem = (props: Props) => {
  const Component = MEASURE_COMPONENTS[props.measure.type] ?? DefaultMeasure
  const isValid = props.measure.validationErrors.length === 0
  return (
    <div className="flex items-center gap-2">
      <div className="min-w-0 flex-1">
        <Component {...props} />
      </div>
      <div className="flex w-10 shrink-0 items-center justify-center">
        {isValid && <span className="text-sm text-green-600">Valid</span>}
      </div>
    </div>
  )
}

export type { Props as MeasureItemProps }
export default MeasureItem
