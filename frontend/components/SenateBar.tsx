"use client"

import { useRef } from "react"

import Measure from "@/classes/Measure"
import PublicGameState from "@/classes/PublicGameState"
import SenateDialog, { SenateDialogHandle } from "@/components/SenateDialog"
import Popover from "@/components/elements/Popover"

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
  myFactionId,
}: SenateBarProps) => {
  const game = publicGameState.game!
  const senateDialogRef = useRef<SenateDialogHandle>(null)

  const presidingMagistrate = publicGameState.senators.find((s) =>
    s.titles.includes("presiding magistrate"),
  )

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
        {game.defeatedProposals.length > 0 && (
          <Cell
            className={
              !game.currentProposal ? "border-r border-neutral-300" : ""
            }
          >
            <Popover
              trigger={
                <div className="flex h-full flex-col items-center justify-center px-4">
                  <span className="text-sm text-neutral-600">Defeated</span>
                  <span className="tabular-nums">
                    {game.defeatedProposals.length}
                  </span>
                </div>
              }
            >
              <div className="w-max rounded border border-neutral-300 bg-white p-4 shadow-lg">
                <ul className="-mx-4 flex flex-col divide-y divide-neutral-300">
                  {game.defeatedProposals.map((proposal, index) => (
                    <li key={index} className="px-4 py-2 first:pt-0 last:pb-0">
                      {proposal}
                    </li>
                  ))}
                </ul>
              </div>
            </Popover>
          </Cell>
        )}

        {/* Votes + current proposal — only when there is an active proposal */}
        {game.currentProposal && (
          <>
            <Cell>
              <span className="flex w-16 flex-col items-center justify-center">
                <span className="text-sm text-neutral-600">Yea</span>
                <span className="tabular-nums">{game.votesYea}</span>
              </span>
            </Cell>
            <Cell>
              <span className="flex w-16 flex-col items-center justify-center">
                <span className="text-sm text-neutral-600">Nay</span>
                <span className="tabular-nums">{game.votesNay}</span>
              </span>
            </Cell>
            <Cell>
              <span className="flex flex-col items-center justify-center">
                <span className="px-4 text-sm text-neutral-600">Pending</span>
                <span className="tabular-nums">{game.votesPending}</span>
              </span>
            </Cell>
            <div className="flex h-full min-w-0 flex-1 items-stretch">
              <Popover
                trigger={
                  <div className="flex h-full w-full min-w-0 flex-col justify-center px-4 text-left">
                    <span className="text-sm text-neutral-600">
                      Current proposal
                    </span>
                    <span className="truncate font-bold">
                      {game.currentProposal}
                    </span>
                  </div>
                }
              >
                <div className="w-max max-w-lg rounded border border-neutral-300 bg-white p-4 shadow-lg">
                  {game.currentProposal}
                </div>
              </Popover>
            </div>
          </>
        )}

        {/* View senate */}
        <Cell>
          <button
            type="button"
            onClick={() => senateDialogRef.current?.open()}
            className="flex h-full flex-col justify-center px-4 text-sm hover:bg-neutral-100"
          >
            <span>View</span>
            <span>Senate</span>
          </button>
        </Cell>
      </div>
    </>
  )
}

export default SenateBar
