"use client"

import { forwardRef, useMemo, useState } from "react"
import { FaChevronLeft, FaChevronRight, FaPlus } from "react-icons/fa"

import Measure from "@/classes/Measure"
import Motion from "@/classes/Motion"
import PublicGameState from "@/classes/PublicGameState"
import MeasureItem from "@/components/MeasureItem"
import Button from "@/components/elements/Button"
import Dialog, { DraggableDialogHandle } from "@/components/elements/Dialog"
import useDraggableDialog from "@/hooks/useDraggableDialog"

/**
 * Grouping rules for measures within a motion. Measures with group "none" are
 * standalone (only one per motion). Measures sharing a named group can coexist
 * but are incompatible with other groups. Must match the backend GroupType enum.
 */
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

const statusSentence = (factionName: string, status: string): string => {
  switch (status) {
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

const MeasureTypeButton = ({
  type,
  label,
  disabled,
  disabledReason,
  onAdd,
}: {
  type: string
  label: string
  disabled?: boolean
  disabledReason?: string | string[]
  onAdd: (type: string) => void
}) => (
  <li>
    <Button
      onClick={() => onAdd(type)}
      disabled={!!disabled}
      disabledReason={disabledReason}
      className={`w-full select-none rounded-md border px-2 py-1 text-left text-sm ${
        disabled
          ? "border-neutral-300 text-neutral-400 disabled:cursor-not-allowed"
          : "border-blue-600 text-blue-600 hover:bg-blue-100"
      }`}
    >
      <span className="flex items-center gap-1.5">
        <FaPlus className="text-xs" /> {label}
      </span>
    </Button>
  </li>
)

const MeasureTypeGroupList = ({
  group,
  measureTypeInfo,
  editable,
  loading,
  onAdd,
}: {
  group: MeasureTypeGroup
  measureTypeInfo: Record<string, { available: boolean; reasons: string[] }>
  editable: boolean
  loading?: boolean
  onAdd: (type: string) => void
}) => (
  <div className="flex flex-col gap-2">
    <span className="text-sm font-medium tracking-wide">{group.label}</span>
    <ul className="flex flex-col gap-1">
      {group.types.map(([type, label]) => {
        const info = measureTypeInfo[type]
        const available = info?.available ?? false
        const reasons = info?.reasons ?? []
        const disabled = !available || !editable || !!loading
        const allReasons = [...reasons]
        const disabledReason =
          !loading && allReasons.length > 0 ? allReasons : undefined
        return (
          <MeasureTypeButton
            key={type}
            type={type}
            label={label}
            disabled={disabled}
            disabledReason={disabledReason}
            onAdd={onAdd}
          />
        )
      })}
    </ul>
  </div>
)

const MotionContent = ({
  motion,
  publicGameState,
  localMeasures,
  localAvailableMeasureTypes,
  updateMotionMeasures,
  measuresLoading,
  myFactionId,
}: {
  motion: Motion
  publicGameState: PublicGameState
  localMeasures: Measure[]
  localAvailableMeasureTypes: Record<
    string,
    { available: boolean; reasons: string[] }
  >
  updateMotionMeasures: (
    measures: { type: string; parameters: Record<string, unknown> }[],
  ) => void
  measuresLoading?: boolean
  myFactionId?: number
}) => {
  const proposingFaction = publicGameState.factions.find(
    (f) => f.id === motion.owner,
  )

  const isBuilding = motion.status === "building"
  const isOwner = myFactionId !== undefined && motion.owner === myFactionId

  const handleAddMeasure = (type: string) => {
    const newGroup = getMeasureGroup(type)
    const existing = localMeasures.map((m) => ({
      type: m.type,
      parameters: m.parameters,
    }))

    // Standalone measure: replace everything
    // Named group: keep only compatible measures
    const compatible =
      newGroup === "none"
        ? []
        : existing.filter((m) => getMeasureGroup(m.type) === newGroup)

    updateMotionMeasures([...compatible, { type, parameters: {} }])
  }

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

  return (
    <div className="flex min-h-0 flex-1 flex-col gap-6">
      <p className="shrink-0 text-center text-sm text-neutral-500">
        {statusSentence(
          proposingFaction?.displayName ?? "Unknown",
          motion.status,
        )}
      </p>

      <div className="flex min-h-0 flex-1 gap-6">
        <div className="flex min-h-0 min-w-0 flex-1 flex-col gap-2">
          <span className="shrink-0 font-semibold">Measures</span>
          {localMeasures.length > 0 ? (
            <ol className="flex min-h-0 flex-col gap-2 overflow-y-auto">
              {localMeasures.map((measure: Measure, index: number) => (
                <li key={measure.position}>
                  <MeasureItem
                    measure={measure}
                    publicGameState={publicGameState}
                    showValidation={isBuilding}
                    onRemove={
                      isBuilding && isOwner && !measuresLoading
                        ? () => handleRemoveMeasure(index)
                        : undefined
                    }
                    onUpdateParameters={
                      isBuilding && isOwner && !measuresLoading
                        ? (params) =>
                            handleUpdateMeasureParameters(index, params)
                        : undefined
                    }
                    disabled={(isBuilding && !isOwner) || !!measuresLoading}
                    disabledReason={
                      isBuilding && !isOwner
                        ? `Only ${proposingFaction?.displayName ?? "the motion owner"} can edit measures`
                        : undefined
                    }
                  />
                </li>
              ))}
            </ol>
          ) : (
            <p className="py-4 text-center text-sm text-neutral-500">
              No measures added yet.
            </p>
          )}
        </div>

        {isBuilding && isOwner && (
          <div className="flex w-[28rem] shrink-0 gap-4">
            <div className="flex flex-1 flex-col gap-4">
              {PROCEDURAL_GROUPS.map((group) => (
                <MeasureTypeGroupList
                  key={group.label}
                  group={group}
                  measureTypeInfo={localAvailableMeasureTypes}
                  editable={isOwner}
                  loading={measuresLoading}
                  onAdd={handleAddMeasure}
                />
              ))}
            </div>
            <div className="flex flex-1 flex-col">
              <MeasureTypeGroupList
                group={OTHER_BUSINESS_GROUP}
                measureTypeInfo={localAvailableMeasureTypes}
                editable={isOwner}
                loading={measuresLoading}
                onAdd={handleAddMeasure}
              />
            </div>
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

    const currentIndex =
      selectedIndex !== null &&
      selectedIndex >= 0 &&
      selectedIndex < motions.length
        ? selectedIndex
        : motions.length > 0
          ? motions.length - 1
          : null

    const currentMotion = currentIndex !== null ? motions[currentIndex] : null

    const showMeasureTypes =
      currentMotion?.status === "building" &&
      myFactionId !== undefined &&
      currentMotion.owner === myFactionId

    return (
      <Dialog
        ref={dialogRef}
        title="Senate"
        width={showMeasureTypes ? 1200 : 728}
        scrollable={false}
      >
        <div className="flex min-h-0 flex-1 flex-col px-6 pb-6">
          {/* Motion navigation bar */}
          <div className="mx-[-24px] flex items-center justify-center gap-4 bg-neutral-100 px-6 py-2">
            <button
              type="button"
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
                localMeasures={
                  currentMotion.id === activeMotionId
                    ? localMeasures
                    : publicGameState.measures
                        .filter((m) => m.motion === currentMotion.id)
                        .sort((a, b) => a.position - b.position)
                }
                localAvailableMeasureTypes={
                  currentMotion.id === activeMotionId
                    ? localAvailableMeasureTypes
                    : currentMotion.availableMeasureTypes
                }
                updateMotionMeasures={updateMotionMeasures}
                measuresLoading={
                  currentMotion.id === activeMotionId ? measuresLoading : false
                }
                myFactionId={myFactionId}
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
