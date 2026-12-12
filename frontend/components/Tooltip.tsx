const Tooltip = ({ text }: { text: string }) => (
  <div className="pointer-events-none absolute bottom-full left-1/2 z-10 mb-2 w-max max-w-xs -translate-x-1/2 rounded bg-neutral-800 px-3 py-2 text-sm text-white shadow-lg">
    {text}
    <div className="absolute left-1/2 top-full -mt-1 -translate-x-1/2 border-4 border-transparent border-t-neutral-800" />
  </div>
)

export default Tooltip
