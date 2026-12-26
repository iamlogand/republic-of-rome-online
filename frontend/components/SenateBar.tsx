"use client"

import { useRef } from "react"

import Measure from "@/classes/Measure"
import PublicGameState from "@/classes/PublicGameState"
import SenateDialog, { SenateDialogHandle } from "@/components/SenateDialog"
import Popover from "@/components/elements/Popover"
import { getMotionDescription } from "@/helpers/measureDescription"

interface SenateBarProps {
  publicGameState: PublicGameState
  localMeasures: Measure[]
  localAvailableMeasureTypes: Record<
    string,
    { available: boolean; reasons: string[] }
  >
  activeMotionId: number | null
  updateMotionMeasures: (
    measures: { type: string; parameters: Record<string, unknown> }[],
  ) => void
  measuresLoading?: boolean
  myFactionId?: number
}

const Cell = ({
  children,
  className,
}: {
  children: React.ReactNode
  className?: string
}) => (
  <div className={`flex h-full items-stretch ${className ?? ""}`}>
    {children}
  </div>
)

const SenateBar = ({
  publicGameState,
  localMeasures,
  localAvailableMeasureTypes,
  activeMotionId,
  updateMotionMeasures,
  measuresLoading,
  myFactionId,
}: SenateBarProps) => {
  const game = publicGameState.game!
  const senateDialogRef = useRef<SenateDialogHandle>(null)

  const presidingMagistrate = publicGameState.senators.find((s) =>
    s.titles.includes("presiding magistrate"),
  )

  const votingMotion = publicGameState.motions.find(
    (m) => m.status === "voting",
  )
  const motionDescription = (motionId: number): string | null => {
    const measures =
      motionId === activeMotionId
        ? localMeasures
        : publicGameState.measures.filter((m) => m.motion === motionId)
    return getMotionDescription(motionId, measures, publicGameState)
  }

  const sortedMotions = [...publicGameState.motions].sort((a, b) => b.id - a.id)
  const currentMotion =
    sortedMotions.find((m) => m.status === "building") ?? sortedMotions[0]
  const currentProposal = currentMotion
    ? motionDescription(currentMotion.id)
    : null
  const votesYea = votingMotion
    ? Object.values(votingMotion.senatorVotes)
        .filter((v) => v.choice === "yea")
        .reduce((sum, v) => sum + v.count, 0)
    : 0
  const votesNay = votingMotion
    ? Object.values(votingMotion.senatorVotes)
        .filter((v) => v.choice === "nay")
        .reduce((sum, v) => sum + v.count, 0)
    : 0
  const defeatedProposals = publicGameState.motions
    .filter(
      (m) =>
        ["rejected", "vetoed", "accused freed"].includes(m.status) &&
        m.turn === game.turn,
    )
    .map((m) => motionDescription(m.id))
    .filter((d): d is string => d !== null)

  if (game.phase !== "senate") return null

  return (
    <>
      <SenateDialog
        ref={senateDialogRef}
        publicGameState={publicGameState}
        localMeasures={localMeasures}
        localAvailableMeasureTypes={localAvailableMeasureTypes}
        activeMotionId={activeMotionId}
        updateMotionMeasures={updateMotionMeasures}
        measuresLoading={measuresLoading}
        myFactionId={myFactionId}
      />
      <div className="flex h-16 shrink-0 items-stretch divide-x divide-neutral-300 border-b border-neutral-300">
        {/* Presiding magistrate */}
        <Cell>
          <span className="flex shrink-0 flex-col justify-center whitespace-nowrap px-4">
            <span className="text-sm text-neutral-600">
              Presiding magistrate
            </span>
            {presidingMagistrate ? (
              <span>{presidingMagistrate.displayName}</span>
            ) : (
              <span className="text-neutral-600">None</span>
            )}
          </span>
        </Cell>

        {/* Defeated / vetoed proposals */}
        {defeatedProposals.length > 0 && (
          <Cell>
            <Popover
              trigger={
                <div className="flex h-full flex-col items-center justify-center px-4">
                  <span className="text-sm text-neutral-600">Defeated</span>
                  <span className="tabular-nums">
                    {defeatedProposals.length}
                  </span>
                </div>
              }
            >
              <div className="w-max rounded border border-neutral-300 bg-white p-4 shadow-lg">
                <ul className="-mx-4 flex flex-col divide-y divide-neutral-300">
                  {defeatedProposals.map((proposal, index) => (
                    <li key={index} className="px-4 py-2 first:pt-0 last:pb-0">
                      {proposal}
                    </li>
                  ))}
                </ul>
              </div>
            </Popover>
          </Cell>
        )}

        {/* Votes */}
        {votingMotion && (
          <>
            <Cell>
              <span className="flex w-16 flex-col items-center justify-center">
                <span className="text-sm text-neutral-600">Yea</span>
                <span className="tabular-nums">{votesYea}</span>
              </span>
            </Cell>
            <Cell>
              <span className="flex w-16 flex-col items-center justify-center">
                <span className="text-sm text-neutral-600">Nay</span>
                <span className="tabular-nums">{votesNay}</span>
              </span>
            </Cell>
            <Cell>
              <span className="flex flex-col items-center justify-center">
                <span className="px-4 text-sm text-neutral-600">Pending</span>
                <span className="tabular-nums">{game.votesPending}</span>
              </span>
            </Cell>
          </>
        )}

        {/* Current motion */}
        <div className="flex h-full min-w-0 flex-1 items-stretch">
          <button
            type="button"
            onClick={() => senateDialogRef.current?.open()}
            className="flex h-full w-full min-w-0 flex-col justify-center px-4 text-left hover:bg-neutral-100"
          >
            <span className="text-sm text-neutral-600">Current motion</span>
            {currentProposal ? (
              <span className="truncate font-bold">{currentProposal}</span>
            ) : (
              <span className="text-neutral-600">-</span>
            )}
          </button>
        </div>
      </div>
    </>
  )
}

export default SenateBar
