import { FaTrash } from "react-icons/fa"

import Measure from "@/classes/Measure"
import PublicGameState from "@/classes/PublicGameState"
import Tooltip from "@/components/Tooltip"

import DefaultMeasure from "./measures/DefaultMeasure"
import DeployForcesMeasure from "./measures/DeployForcesMeasure"
import ElectCensorMeasure from "./measures/ElectCensorMeasure"
import ElectConsulsMeasure from "./measures/ElectConsulsMeasure"
import MajorProsecutionMeasure from "./measures/MajorProsecutionMeasure"
import MinorProsecutionMeasure from "./measures/MinorProsecutionMeasure"

interface Props {
  measure: Measure
  publicGameState: PublicGameState
  onRemove?: () => void
  onUpdateParameters?: (parameters: Record<string, unknown>) => void
  disabled?: boolean
  disabledReason?: string | string[]
}

const MEASURE_COMPONENTS: Record<string, React.ComponentType<Props>> = {
  "deploy forces": DeployForcesMeasure,
  "elect censor": ElectCensorMeasure,
  "elect consuls": ElectConsulsMeasure,
  "major prosecution": MajorProsecutionMeasure,
  "minor prosecution": MinorProsecutionMeasure,
}

const MeasureItem = (props: Props) => {
  const Component = MEASURE_COMPONENTS[props.measure.type] ?? DefaultMeasure
  const isValid = props.measure.validationErrors.length === 0
  const typeLabel =
    props.measure.type.charAt(0).toUpperCase() + props.measure.type.slice(1)
  return (
    <div
      className={`flex flex-col items-start gap-2 rounded-md border px-4 py-3 ${
        isValid
          ? "border-green-300 bg-green-50"
          : "border-neutral-200 bg-neutral-50"
      }`}
    >
      <div className="flex w-full justify-between">
        <div className="flex items-center gap-2">
          <span className="font-semibold">{typeLabel}</span>
          {isValid ? (
            <span className="rounded-full bg-green-100 px-2 text-sm text-green-600">
              Valid
            </span>
          ) : (
            <Tooltip content={props.measure.validationErrors}>
              <span className="cursor-help rounded-full bg-neutral-200 px-2 text-sm text-neutral-600">
                Invalid
              </span>
            </Tooltip>
          )}
        </div>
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
