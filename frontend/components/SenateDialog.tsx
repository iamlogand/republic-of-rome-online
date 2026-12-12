"use client"

import {
  forwardRef,
  useImperativeHandle,
  useMemo,
  useRef,
  useState,
} from "react"

import Motion from "@/classes/Motion"
import PublicGameState from "@/classes/PublicGameState"
import DraggableDialog, {
  DraggableDialogHandle,
} from "@/components/DraggableDialog"
import Button from "@/components/Button"
import MeasureItem from "@/components/MeasureItem"
import getCSRFToken from "@/helpers/csrf"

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
      ["special major prosecution", "Special major prosecution"],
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

interface Props {
  publicGameState: PublicGameState
  zIndex?: number
  onFocus?: () => void
}

export type SenateDialogHandle = DraggableDialogHandle

const BACKEND = process.env.NEXT_PUBLIC_BACKEND_ORIGIN

const STATUS_LABELS: Record<string, string> = {
  building: "Building",
  voting: "Voting",
  passed: "Passed",
  rejected: "Rejected",
  vetoed: "Vetoed",
  suspended: "Suspended",
  invalidated: "Invalidated",
  "accused freed": "Accused freed",
  "accused killed": "Accused killed",
}

const statusBadgeClass = (status: string): string => {
  if (status === "passed") return "bg-green-100 text-green-800"
  if (status === "rejected" || status === "vetoed")
    return "bg-red-100 text-red-800"
  if (status === "voting") return "bg-blue-100 text-blue-800"
  if (status === "building") return "bg-amber-100 text-amber-800"
  return "bg-neutral-100 text-neutral-700"
}

const MeasureTypeButton = ({
  type,
  label,
  available,
  reasons,
  saving,
  onAdd,
}: {
  type: string
  label: string
  available: boolean
  reasons: string[]
  saving: boolean
  onAdd: (type: string) => void
}) => (
  <li>
    <Button
      onClick={() => onAdd(type)}
      disabled={saving || !available}
      disabledReason={reasons.length > 0 ? reasons.join(". ") : undefined}
      className={`w-full select-none rounded-md border px-4 py-1 text-left ${
        available
          ? "border-blue-600 text-blue-600 hover:bg-blue-100"
          : "border-neutral-300 text-neutral-400 disabled:cursor-not-allowed"
      }`}
    >
      {label}
    </Button>
  </li>
)

const MeasureTypeGroupList = ({
  group,
  measureTypeInfo,
  saving,
  onAdd,
}: {
  group: MeasureTypeGroup
  measureTypeInfo: Record<string, { available: boolean; reasons: string[] }>
  saving: boolean
  onAdd: (type: string) => void
}) => (
  <div className="flex flex-col gap-2">
    <span className="text-xs font-medium uppercase tracking-wide">
      {group.label}
    </span>
    <ul className="flex flex-col gap-1">
      {group.types.map(([type, label]) => {
        const info = measureTypeInfo[type]
        return (
          <MeasureTypeButton
            key={type}
            type={type}
            label={label}
            available={info?.available ?? false}
            reasons={info?.reasons ?? []}
            saving={saving}
            onAdd={onAdd}
          />
        )
      })}
    </ul>
  </div>
)

interface MeasureEntry {
  type: string
  parameters: Record<string, unknown>
}

const serializeMeasures = (
  measures: { type: string; parameters: Record<string, unknown> }[],
): MeasureEntry[] =>
  measures.map((m) => ({ type: m.type, parameters: m.parameters }))

const MotionContent = ({
  motion,
  publicGameState,
}: {
  motion: Motion
  publicGameState: PublicGameState
}) => {
  const [saving, setSaving] = useState(false)

  const proposingFaction = publicGameState.factions.find(
    (f) => f.id === motion.owner,
  )
  const measures = publicGameState.measures
    .filter((m) => m.motion === motion.id)
    .sort((a, b) => a.position - b.position)

  const isBuilding = motion.status === "building"
  const gameId = publicGameState.game?.id

  const updateMeasures = async (newMeasures: MeasureEntry[]) => {
    if (!gameId || saving) return
    setSaving(true)
    await fetch(
      `${BACKEND}/api/games/${gameId}/motions/${motion.id}/measures/`,
      {
        method: "PUT",
        credentials: "include",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCSRFToken(),
        },
        body: JSON.stringify({ measures: newMeasures }),
      },
    )
    setSaving(false)
  }

  const handleAddMeasure = (type: string) => {
    updateMeasures([...serializeMeasures(measures), { type, parameters: {} }])
  }

  const handleRemoveMeasure = (position: number) => {
    const updated = serializeMeasures(measures)
    updated.splice(position, 1)
    updateMeasures(updated)
  }

  const handleUpdateMeasureParameters = (
    position: number,
    parameters: Record<string, unknown>,
  ) => {
    const updated = serializeMeasures(measures)
    updated[position].parameters = parameters
    updateMeasures(updated)
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center gap-4">
        <span className="text-neutral-500">
          Created by{" "}
          <span className="text-neutral-900">
            {proposingFaction?.displayName ?? "Unknown"}
          </span>
        </span>
        <span
          className={`rounded-full px-2.5 py-0.5 text-sm ${statusBadgeClass(motion.status)}`}
        >
          {STATUS_LABELS[motion.status] ?? motion.status}
        </span>
      </div>

      <div className="flex gap-6">
        <div className="flex min-w-0 flex-1 flex-col gap-2">
          <span className="font-semibold">Measures</span>
          {measures.length > 0 ? (
            <ol className="flex flex-col gap-2">
              {measures.map((measure, index) => (
                <li key={measure.position}>
                  <MeasureItem
                    measure={measure}
                    publicGameState={publicGameState}
                    onRemove={
                      isBuilding ? () => handleRemoveMeasure(index) : undefined
                    }
                    onUpdateParameters={
                      isBuilding
                        ? (params) =>
                            handleUpdateMeasureParameters(index, params)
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

        {isBuilding && (
          <div className="flex w-[28rem] shrink-0 gap-4">
            <div className="flex flex-1 flex-col gap-4">
              {PROCEDURAL_GROUPS.map((group) => (
                <MeasureTypeGroupList
                  key={group.label}
                  group={group}
                  measureTypeInfo={motion.availableMeasureTypes}
                  saving={saving}
                  onAdd={handleAddMeasure}
                />
              ))}
            </div>
            <div className="flex flex-1 flex-col">
              <MeasureTypeGroupList
                group={OTHER_BUSINESS_GROUP}
                measureTypeInfo={motion.availableMeasureTypes}
                saving={saving}
                onAdd={handleAddMeasure}
              />
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

const SenateDialog = forwardRef<SenateDialogHandle, Props>(
  function SenateDialog({ publicGameState, zIndex, onFocus }, ref) {
    const dialogRef = useRef<DraggableDialogHandle>(null)
    const [selectedIndex, setSelectedIndex] = useState<number | null>(null)

    useImperativeHandle(ref, () => ({
      open: () => dialogRef.current?.open(),
      close: () => dialogRef.current?.close(),
    }))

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

    return (
      <DraggableDialog
        ref={dialogRef}
        title="Senate"
        width={1200}
        zIndex={zIndex}
        onFocus={onFocus}
      >
        <div className="px-6 pb-6">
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
              &#x2039;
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
              &#x203A;
            </button>
          </div>

          {/* Motion content */}
          <div className="pt-6">
            {currentMotion ? (
              <MotionContent
                motion={currentMotion}
                publicGameState={publicGameState}
              />
            ) : (
              <p className="text-center text-sm text-neutral-500">
                No motions have been created yet.
              </p>
            )}
          </div>

          <div className="mt-4 flex justify-end">
            <button
              type="button"
              onClick={() => dialogRef.current?.close()}
              className="select-none rounded-md border border-neutral-600 px-4 py-1 text-neutral-600 hover:bg-neutral-100"
            >
              Close
            </button>
          </div>
        </div>
      </DraggableDialog>
    )
  },
)

export default SenateDialog
