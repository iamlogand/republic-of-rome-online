import { FaTrash } from "react-icons/fa"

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
    <div
      className={`flex flex-col items-start gap-2 rounded-md border px-4 py-3 ${
        isValid
          ? "border-green-300 bg-green-50"
          : "border-neutral-200 bg-neutral-50"
      }`}
    >
      <div className="flex w-full justify-between">
        {isValid ? (
          <p className="text-center text-sm text-green-600">Valid</p>
        ) : (
          <p className="text-center text-sm text-neutral-500">Invalid</p>
        )}
        {props.onRemove && (
          <button
            type="button"
            onClick={props.onRemove}
            className="flex items-center gap-1 rounded-md border border-neutral-300 px-2 py-1 text-xs text-neutral-500 hover:border-red-300 hover:bg-red-50 hover:text-red-600"
          >
            <FaTrash /> Remove
          </button>
        )}
      </div>
      <Component {...props} />
    </div>
  )
}

export type { Props as MeasureItemProps }
export default MeasureItem
