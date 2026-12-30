// Temporary fallback for measure types that don't have a dedicated component yet.
// Will be removed once all measure types have their own components.
const DefaultMeasure = () => (
  <div className="text-sm text-neutral-400">
    Measure type not implemented
  </div>
)

export default DefaultMeasure
