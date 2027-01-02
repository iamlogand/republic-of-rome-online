"use client"

import { forwardRef, useMemo, useState } from "react"
import { FaChevronLeft, FaChevronRight, FaPlus } from "react-icons/fa"

import Measure from "@/classes/Measure"
import Motion from "@/classes/Motion"
import PublicGameState from "@/classes/PublicGameState"
import MeasureItem from "@/components/MeasureItem"
import Dialog, { DraggableDialogHandle } from "@/components/elements/Dialog"
import Popover from "@/components/elements/Popover"
import Tooltip from "@/components/elements/Tooltip"
import { getMatchingWarWarning } from "@/helpers/wars"
import useDraggableDialog from "@/hooks/useDraggableDialog"

// Mirrors backend GroupType enum. Keep in sync with measures/meta/base.py.
const MEASURE_GROUP: Record<string, string> = {
  "deploy forces": "deployment",
  "recall forces": "deployment",
  "reinforce proconsul": "deployment",
  "replace proconsul": "deployment",
  "raise forces": "recruitment",
  "disband forces": "recruitment",
  "award concession": "concessions",
}

function getMeasureGroup(type: string): string {
  return MEASURE_GROUP[type] ?? "none"
}

interface MeasureTypeGroup {
  label: string
  types: [string, string][]
}

const PROCEDURAL_GROUPS: MeasureTypeGroup[] = [
  {
    label: "Elections",
    types: [
      ["elect consuls", "Elect consuls"],
      ["elect dictator", "Elect dictator"],
      ["elect censor", "Elect censor"],
    ],
  },
  {
    label: "Prosecutions",
    types: [
      ["major prosecution", "Major prosecution"],
      ["minor prosecution", "Minor prosecution"],
    ],
  },
  {
    label: "Governorships",
    types: [["elect governor", "Elect governor"]],
  },
]

const OTHER_BUSINESS_GROUP: MeasureTypeGroup = {
  label: "Other Business",
  types: [
    ["award concession", "Award concession"],
    ["pass land bill", "Pass land bill"],
    ["repeal land bill", "Repeal land bill"],
    ["raise forces", "Raise forces"],
    ["disband forces", "Disband forces"],
    ["deploy forces", "Deploy forces"],
    ["recall forces", "Recall forces"],
    ["reinforce proconsul", "Reinforce proconsul"],
    ["replace proconsul", "Replace proconsul"],
    ["nominate consul for life", "Nominate consul for life"],
    ["reject Rhodian alliance", "Reject Rhodian alliance"],
  ],
}

interface SenateDialogProps {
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

export type SenateDialogHandle = DraggableDialogHandle

const statusSentence = (
  factionName: string,
  status: string,
  queuePosition: number,
): string => {
  switch (status) {
    case "pending":
      return queuePosition === 1
        ? `${factionName} will propose this motion next`
        : `${factionName} has queued this motion (position ${queuePosition})`
    case "building":
      return `${factionName} is building this motion`
    case "voting":
      return `${factionName}'s motion is being voted on`
    case "passed":
      return `${factionName}'s motion passed`
    case "rejected":
      return `${factionName}'s motion was rejected`
    case "vetoed":
      return `${factionName}'s motion was vetoed`
    case "suspended":
    case "interrupted":
      return `${factionName}'s motion was suspended`
    case "invalidated":
      return `${factionName}'s motion was invalidated`
    case "accused freed":
      return `${factionName}'s accused was freed`
    case "accused killed":
      return `${factionName}'s accused was killed`
    default:
      return `${factionName}'s motion`
  }
}

const ALL_MEASURE_GROUPS: MeasureTypeGroup[] = [
  ...PROCEDURAL_GROUPS,
  OTHER_BUSINESS_GROUP,
]

const AddMeasurePopover = ({
  measureTypeInfo,
  loading,
  onAdd,
}: {
  measureTypeInfo: Record<string, { available: boolean; reasons: string[] }>
  loading?: boolean
  onAdd: (type: string) => void
}) => (
  <Popover
    mode="click"
    trigger={({ open }) => (
      <span
        className={`flex items-center gap-1.5 rounded-md border border-blue-600 px-2 py-1 text-sm text-blue-600 hover:bg-blue-100 ${open ? "bg-blue-100" : ""}`}
      >
        <FaPlus className="text-xs" /> Add measure
      </span>
    )}
  >
    {({ close }) => (
      <div className="max-h-96 min-w-max overflow-auto rounded-md border border-neutral-200 bg-white py-1 shadow-lg">
        {ALL_MEASURE_GROUPS.map((group) => (
          <div key={group.label}>
            <div className="px-3 py-1 text-sm tracking-wide text-neutral-400">
              {group.label}
            </div>
            {group.types.map(([type, label]) => {
              const info = measureTypeInfo[type]
              const available = (info?.available ?? false) && !loading
              const reasons = info?.reasons ?? []

              if (!available) {
                return (
                  <div key={type}>
                    <Tooltip
                      content={reasons.length > 0 ? reasons : undefined}
                      delay={200}
                    >
                      <span className="block w-full cursor-not-allowed select-none px-3 py-1.5 text-left text-neutral-400">
                        {label}
                      </span>
                    </Tooltip>
                  </div>
                )
              }

              return (
                <button
                  key={type}
                  type="button"
                  onClick={() => {
                    onAdd(type)
                    close()
                  }}
                  className="block w-full px-3 py-1.5 text-left hover:bg-blue-50"
                >
                  {label}
                </button>
              )
            })}
          </div>
        ))}
      </div>
    )}
  </Popover>
)

const MotionContent = ({
  motion,
  publicGameState,
  localMeasures,
  updateMotionMeasures,
  measuresLoading,
  myFactionId,
  measureTypeInfo,
}: {
  motion: Motion
  publicGameState: PublicGameState
  localMeasures: Measure[]
  updateMotionMeasures: (
    measures: { type: string; parameters: Record<string, unknown> }[],
  ) => void
  measuresLoading?: boolean
  myFactionId?: number
  measureTypeInfo: Record<string, { available: boolean; reasons: string[] }>
}) => {
  const proposingFaction = publicGameState.factions.find(
    (f) => f.id === motion.owner,
  )

  const isBuilding = motion.status === "building"
  const isOwner = myFactionId !== undefined && motion.owner === myFactionId
  const editable = isBuilding && isOwner
  const isUndecided = [
    "pending",
    "building",
    "voting",
    "suspended",
    "interrupted",
  ].includes(motion.status)

  const handleRemoveMeasure = (index: number) => {
    const updated = localMeasures.map((m) => ({
      type: m.type,
      parameters: m.parameters,
    }))
    updated.splice(index, 1)
    updateMotionMeasures(updated)
  }

  const handleUpdateMeasureParameters = (
    index: number,
    parameters: Record<string, unknown>,
  ) => {
    const updated = localMeasures.map((m) => ({
      type: m.type,
      parameters: m.parameters,
    }))
    updated[index].parameters = parameters
    updateMotionMeasures(updated)
  }

  const handleAddMeasure = (type: string) => {
    const newGroup = getMeasureGroup(type)
    const existing = localMeasures.map((m) => ({
      type: m.type,
      parameters: m.parameters,
    }))

    const compatible =
      newGroup === "none"
        ? []
        : existing.filter((m) => getMeasureGroup(m.type) === newGroup)

    updateMotionMeasures([...compatible, { type, parameters: {} }])
  }

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-6">
      <p className="shrink-0 text-center text-sm text-neutral-500">
        {statusSentence(
          proposingFaction?.displayName ?? "Unknown",
          motion.status,
          publicGameState.motions.filter(
            (m) => m.status === "pending" && m.id <= motion.id,
          ).length,
        )}
      </p>

      <div className="flex min-h-0 flex-1 flex-col gap-2">
        <span className="shrink-0 font-semibold">Measures</span>
        {!editable && localMeasures.length === 0 && (
          <p className="py-4 text-center text-sm text-neutral-500">
            No measures added yet.
          </p>
        )}
        <ol className="flex min-h-0 flex-col gap-2 overflow-y-auto">
          {localMeasures.map((measure: Measure, index: number) => (
            <li key={measure.position}>
              <MeasureItem
                measure={measure}
                publicGameState={publicGameState}
                showValidation={isBuilding}
                matchingWarWarning={
                  isUndecided
                    ? getMatchingWarWarning(
                        measure,
                        localMeasures,
                        publicGameState,
                      )
                    : null
                }
                onRemove={
                  editable && !measuresLoading
                    ? () => handleRemoveMeasure(index)
                    : undefined
                }
                onUpdateParameters={
                  editable && !measuresLoading
                    ? (params) => handleUpdateMeasureParameters(index, params)
                    : undefined
                }
                disabled={(isBuilding && !isOwner) || !!measuresLoading}
              />
            </li>
          ))}
        </ol>
        {editable && (
          <div className="flex shrink-0 justify-center pt-2">
            <AddMeasurePopover
              measureTypeInfo={measureTypeInfo}
              loading={measuresLoading}
              onAdd={handleAddMeasure}
            />
          </div>
        )}
      </div>
    </div>
  )
}

const SenateDialog = forwardRef<SenateDialogHandle, SenateDialogProps>(
  function SenateDialog(
    {
      publicGameState,
      localMeasures,
      localAvailableMeasureTypes,
      activeMotionId,
      updateMotionMeasures,
      measuresLoading,
      myFactionId,
    },
    ref,
  ) {
    const dialogRef = useDraggableDialog(ref)
    const [selectedIndex, setSelectedIndex] = useState<number | null>(null)

    const motions = useMemo(
      () => [...publicGameState.motions].sort((a, b) => a.id - b.id),
      [publicGameState.motions],
    )

    const activeIndex = motions.findLastIndex((m) =>
      ["building", "voting"].includes(m.status),
    )
    const defaultIndex = activeIndex >= 0 ? activeIndex : motions.length - 1
    const currentIndex =
      selectedIndex !== null &&
      selectedIndex >= 0 &&
      selectedIndex < motions.length
        ? selectedIndex
        : defaultIndex >= 0
          ? defaultIndex
          : null

    const currentMotion = currentIndex !== null ? motions[currentIndex] : null

    const activeMeasures =
      currentMotion && currentMotion.id === activeMotionId
        ? localMeasures
        : currentMotion
          ? publicGameState.measures
              .filter((m) => m.motion === currentMotion.id)
              .sort((a, b) => a.position - b.position)
          : []

    const activeMeasureTypes =
      currentMotion && currentMotion.id === activeMotionId
        ? localAvailableMeasureTypes
        : (currentMotion?.availableMeasureTypes ?? {})

    return (
      <Dialog ref={dialogRef} title="Senate" width={680} scrollable={false}>
        <div className="flex min-h-0 flex-1 flex-col px-6 pb-6">
          {/* Motion navigation bar */}
          <div className="mx-[-24px] flex items-center justify-center gap-4 bg-neutral-100 px-6 py-2">
            <button
              type="button"
              aria-label="Previous motion"
              disabled={currentIndex === null || currentIndex === 0}
              onClick={() =>
                currentIndex !== null && setSelectedIndex(currentIndex - 1)
              }
              className="flex h-8 w-8 items-center justify-center rounded-full text-neutral-600 hover:bg-neutral-200 disabled:text-neutral-300 disabled:hover:bg-transparent"
            >
              <FaChevronLeft className="text-sm" />
            </button>
            <span className="font-semibold">
              {motions.length > 0
                ? `Motion ${(currentIndex ?? 0) + 1} of ${motions.length}`
                : "No motions"}
            </span>
            <button
              type="button"
              aria-label="Next motion"
              disabled={
                currentIndex === null || currentIndex === motions.length - 1
              }
              onClick={() =>
                currentIndex !== null && setSelectedIndex(currentIndex + 1)
              }
              className="flex h-8 w-8 items-center justify-center rounded-full text-neutral-600 hover:bg-neutral-200 disabled:text-neutral-300 disabled:hover:bg-transparent"
            >
              <FaChevronRight className="text-sm" />
            </button>
          </div>

          {/* Motion content */}
          <div className="flex min-h-0 flex-1 flex-col pt-6">
            {currentMotion ? (
              <MotionContent
                motion={currentMotion}
                publicGameState={publicGameState}
                localMeasures={activeMeasures}
                updateMotionMeasures={updateMotionMeasures}
                measuresLoading={
                  currentMotion.id === activeMotionId
                    ? measuresLoading
                    : false
                }
                myFactionId={myFactionId}
                measureTypeInfo={activeMeasureTypes}
              />
            ) : (
              <p className="text-center text-sm text-neutral-500">
                No motions have been created yet.
              </p>
            )}
          </div>
        </div>
      </Dialog>
    )
  },
)

export default SenateDialog
