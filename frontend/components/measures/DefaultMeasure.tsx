// Temporary fallback for measure types that don't have a dedicated component yet.
// Will be removed once all measure types have their own components.
import { type MeasureItemProps } from "../MeasureItem"

const DefaultMeasure = (_props: MeasureItemProps) => (
  <div className="rounded-md border border-neutral-200 bg-neutral-50 px-4 py-3 text-sm text-neutral-400">
    Measure type not implemented
  </div>
)

export default DefaultMeasure
