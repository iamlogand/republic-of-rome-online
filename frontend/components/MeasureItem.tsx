import { FaTrash } from "react-icons/fa"

import Measure from "@/classes/Measure"
import PublicGameState from "@/classes/PublicGameState"
import Tooltip from "@/components/elements/Tooltip"

import AwardConcessionMeasure from "./measures/AwardConcessionMeasure"
import DefaultMeasure from "./measures/DefaultMeasure"
import DeployForcesMeasure from "./measures/DeployForcesMeasure"
import DisbandForcesMeasure from "./measures/DisbandForcesMeasure"
import ElectCensorMeasure from "./measures/ElectCensorMeasure"
import ElectConsulsMeasure from "./measures/ElectConsulsMeasure"
import ElectDictatorMeasure from "./measures/ElectDictatorMeasure"
import ElectGovernorMeasure from "./measures/ElectGovernorMeasure"
import MajorProsecutionMeasure from "./measures/MajorProsecutionMeasure"
import MinorProsecutionMeasure from "./measures/MinorProsecutionMeasure"
import NominateConsulForLifeMeasure from "./measures/NominateConsulForLifeMeasure"
import PassLandBillMeasure from "./measures/PassLandBillMeasure"
import RaiseForcesMeasure from "./measures/RaiseForcesMeasure"
import RecallForcesMeasure from "./measures/RecallForcesMeasure"
import ReinforceProconsulMeasure from "./measures/ReinforceProconsulMeasure"
import RejectRhodianAllianceMeasure from "./measures/RejectRhodianAllianceMeasure"
import RepealLandBillMeasure from "./measures/RepealLandBillMeasure"
import ReplaceProconsulMeasure from "./measures/ReplaceProconsulMeasure"
import SpecialMajorProsecutionMeasure from "./measures/SpecialMajorProsecutionMeasure"

interface MeasureItemProps {
  measure: Measure
  publicGameState: PublicGameState
  onRemove?: () => void
  onUpdateParameters?: (parameters: Record<string, unknown>) => void
  disabled?: boolean
  disabledReason?: string | string[]
  showValidation?: boolean
  matchingWarWarning?: string | null
}

const MEASURE_COMPONENTS: Record<string, React.ComponentType<MeasureItemProps>> = {
  "award concession": AwardConcessionMeasure,
  "deploy forces": DeployForcesMeasure,
  "disband forces": DisbandForcesMeasure,
  "elect censor": ElectCensorMeasure,
  "elect consuls": ElectConsulsMeasure,
  "elect dictator": ElectDictatorMeasure,
  "elect governor": ElectGovernorMeasure,
  "major prosecution": MajorProsecutionMeasure,
  "minor prosecution": MinorProsecutionMeasure,
  "nominate consul for life": NominateConsulForLifeMeasure,
  "pass land bill": PassLandBillMeasure,
  "raise forces": RaiseForcesMeasure,
  "recall forces": RecallForcesMeasure,
  "reinforce proconsul": ReinforceProconsulMeasure,
  "reject Rhodian alliance": RejectRhodianAllianceMeasure,
  "repeal land bill": RepealLandBillMeasure,
  "replace proconsul": ReplaceProconsulMeasure,
  "special major prosecution": SpecialMajorProsecutionMeasure,
}

const MeasureItem = (props: MeasureItemProps) => {
  const Component = MEASURE_COMPONENTS[props.measure.type] ?? DefaultMeasure
  const isValid = props.measure.validationErrors.length === 0
  const showValidation = props.showValidation ?? false
  const { consentRequired, consentGranted } = props.measure
  const consentPending = consentRequired && !consentGranted
  const typeLabel =
    props.measure.type.charAt(0).toUpperCase() + props.measure.type.slice(1)

  // Box is green only when valid AND consent is not blocking
  const isGreen = showValidation && isValid && !consentPending
  return (
    <div
      className={`flex flex-col items-start gap-2 rounded-md border px-4 py-3 ${
        isGreen
          ? "border-green-300 bg-green-50"
          : "border-neutral-200 bg-neutral-50"
      }`}
    >
      <div className="flex w-full justify-between">
        <div className="flex items-center gap-2">
          <span className="font-semibold">{typeLabel}</span>
          {showValidation && (isValid ? (
            <span className="rounded-full bg-green-100 px-2 text-sm text-green-600">
              Valid
            </span>
          ) : (
            <Tooltip content={props.measure.validationErrors}>
              <span className="cursor-help rounded-full bg-neutral-200 px-2 text-sm text-neutral-600">
                Invalid
              </span>
            </Tooltip>
          ))}
          {consentRequired && (consentGranted ? (
            <span className="rounded-full bg-green-100 px-2 text-sm text-green-600">
              Consent granted
            </span>
          ) : (
            <span className="rounded-full bg-neutral-200 px-2 text-sm text-neutral-600">
              Consent required
            </span>
          ))}
        </div>
        <button
          type="button"
          onClick={props.onRemove}
          disabled={!props.onRemove}
          className="flex h-6 w-6 items-center justify-center rounded-full text-neutral-400 hover:bg-red-50 hover:text-red-600 disabled:pointer-events-none disabled:opacity-50"
        >
          <FaTrash className="h-3 w-3" />
        </button>
      </div>
      <Component {...props} />
      {props.matchingWarWarning && (
        <div className="rounded-md bg-red-50 px-2 py-1 text-sm text-red-600">
          <strong className="font-semibold">Sequential Wars</strong>:{" "}
          {props.matchingWarWarning}
        </div>
      )}
    </div>
  )
}

export type { MeasureItemProps }
export default MeasureItem
