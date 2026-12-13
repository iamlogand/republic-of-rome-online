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
  return <Component {...props} />
}

export type { Props as MeasureItemProps }
export default MeasureItem
