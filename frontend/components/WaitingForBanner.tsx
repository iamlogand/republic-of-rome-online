import PublicGameState from "@/classes/PublicGameState"
import { formatList } from "@/helpers/text"

interface WaitingForBannerProps {
  publicGameState: PublicGameState
  myFactionId?: number
}

const WaitingForBanner = ({ publicGameState, myFactionId }: WaitingForBannerProps) => {
  const groups = publicGameState.pendingDecisions.reduce<
    Record<string, string[]>
  >((acc, pd) => {
    const name =
      publicGameState.factions.find((f) => f.id === pd.factionId)
        ?.displayName ?? "Unknown"
    return { ...acc, [pd.description]: [...(acc[pd.description] ?? []), name] }
  }, {})

  const entries = Object.entries(groups)
  if (entries.length === 0) return null

  const waitingForMe =
    myFactionId !== undefined &&
    publicGameState.pendingDecisions.some((pd) => pd.factionId === myFactionId)

  const dimClass = waitingForMe ? "text-neutral-300" : "text-neutral-600"

  return (
    <div
      className={`flex shrink-0 items-center border-t border-neutral-300 px-4 py-2 ${
        waitingForMe ? "bg-neutral-800 text-white" : "bg-neutral-100"
      }`}
    >
      <span>
        <span className={dimClass}>Waiting for </span>
        {entries.map(([description, factionNames], i) => (
          <span key={description}>
            {i > 0 && (
              <span className={dimClass}>
                {i === entries.length - 1 ? ", and for " : ", "}
              </span>
            )}
            <span className="font-medium">{formatList(factionNames)}</span>
            <span className={dimClass}> to </span>
            {description}
          </span>
        ))}
      </span>
    </div>
  )
}

export default WaitingForBanner
