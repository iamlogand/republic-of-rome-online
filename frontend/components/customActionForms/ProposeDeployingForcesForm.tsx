"use client"

import Fleet from "@/classes/Fleet"
import Legion from "@/classes/Legion"
import Senator from "@/classes/Senator"
import War from "@/classes/War"
import { compareWars } from "@/helpers/wars"
import useCustomActionForm from "@/hooks/useCustomActionForm"

import { CustomActionFormProps } from "../ActionBar"
import ActionDescription from "../ActionDescription"
import DraggableDialog from "../DraggableDialog"
import SelectForces from "../SelectForces"
import SelectSenator from "../SelectSenator"
import SelectWar from "../SelectWar"

const ProposeDeployingForcesForm = ({
  availableAction,
  publicGameState,
  selection,
  setSelection,
  isExpanded,
  setIsExpanded,
  onSubmitSuccess,
}: CustomActionFormProps) => {
  const {
    dialogRef,
    feedback,
    loading,
    openDialog,
    closeDialog,
    handleDialogClose,
    submit,
  } = useCustomActionForm({
    availableAction,
    publicGameState,
    isExpanded,
    setIsExpanded,
    onSubmitSuccess,
  })

  // Build eligible commanders from publicGameState
  const mohExists = publicGameState.senators.some((s: Senator) =>
    s.titles.includes("Master of Horse"),
  )
  let availableCommanders: Senator[] = publicGameState.senators
    .filter(
      (s: Senator) =>
        s.alive &&
        s.faction !== null &&
        s.location === "Rome" &&
        (s.titles.includes("Rome Consul") ||
          s.titles.includes("Field Consul") ||
          (s.titles.includes("Dictator") && mohExists)),
    )
    .sort((a: Senator, b: Senator) => a.familyName.localeCompare(b.familyName))

  // Field Consul ordering restriction (consuls only, Dictator is exempt)
  const fieldConsuls = availableCommanders.filter((s: Senator) =>
    s.titles.includes("Field Consul"),
  )
  if (fieldConsuls.length === 1 && fieldConsuls[0].location === "Rome") {
    availableCommanders = availableCommanders.filter(
      (s: Senator) => !s.titles.includes("Rome Consul"),
    )
  }

  const availableLegions: Legion[] = publicGameState.legions
    .filter((l: Legion) => l.campaign === null)
    .sort((a: Legion, b: Legion) => a.number - b.number)

  const availableFleets: Fleet[] = publicGameState.fleets
    .filter((f: Fleet) => f.campaign === null)
    .sort((a: Fleet, b: Fleet) => a.number - b.number)

  const wars: War[] = [...publicGameState.wars].sort(compareWars)

  const selectedCommanderId = selection["Commander"]
    ? Number(selection["Commander"])
    : null
  const selectedCommander = selectedCommanderId
    ? publicGameState.senators.find(
        (s: Senator) => s.id === selectedCommanderId,
      )
    : null
  const isDictator = selectedCommander?.titles?.includes("Dictator") ?? false
  const masterOfHorse = isDictator
    ? publicGameState.senators.find((s: Senator) =>
        s.titles?.includes("Master of Horse"),
      )
    : null


  const handleSubmit = async (e: React.SyntheticEvent<HTMLFormElement>) => {
    e.preventDefault()
    await submit(selection as object)
  }

  const selectedLegions = (selection["Legions"] ?? []) as number[]
  const selectedFleets = (selection["Fleets"] ?? []) as number[]

  return (
    <>
      <button
        type="button"
        onClick={openDialog}
        className="select-none rounded-md border border-blue-600 bg-white px-4 py-1 text-blue-600 hover:bg-blue-100"
      >
        {availableAction.name}...
      </button>

      <DraggableDialog
        ref={dialogRef}
        title={availableAction.name}
        width={540}
        onClose={handleDialogClose}
      >
        <form onSubmit={handleSubmit}>
          <div className="flex flex-col gap-6 px-6 pb-6">
            <ActionDescription
              actionName={availableAction.name}
              context={availableAction.context}
            />

            {feedback && (
              <div className="inline-flex rounded-md bg-red-50 px-2 py-1 text-red-600">
                <p>{feedback}</p>
              </div>
            )}

          <div className="flex flex-col gap-6">
            {/* Commander select */}
            <div className="flex flex-col gap-2">
              <SelectSenator
                variant="form"
                label="Commander"
                value={selectedCommanderId}
                senators={availableCommanders}
                factions={publicGameState.factions}
                onChange={(id) =>
                  setSelection((prev) => ({
                    ...(prev ?? {}),
                    Commander: id !== null ? String(id) : "",
                  }))
                }
              />
              {isDictator && masterOfHorse && (
                <div className="flex w-0 min-w-full rounded-md text-sm">
                  The Dictator will be joined by the Master of Horse
                </div>
              )}
            </div>

            {/* Target war select */}
            <SelectWar
              variant="form"
              label="Target war"
              value={
                selection["Target war"]
                  ? Number(selection["Target war"])
                  : null
              }
              wars={wars}
              onChange={(id) =>
                setSelection((prev) => ({
                  ...(prev ?? {}),
                  "Target war": id !== null ? String(id) : "",
                }))
              }
            />

            {/* Forces select */}
            <SelectForces
              variant="form"
              label="Forces"
              legionIds={selectedLegions}
              fleetIds={selectedFleets}
              availableLegions={availableLegions}
              availableFleets={availableFleets}
              onChange={(legionIds, fleetIds) =>
                setSelection((prev) => ({
                  ...(prev ?? {}),
                  Legions: legionIds,
                  Fleets: fleetIds,
                }))
              }
            />
          </div>

          <div className="mt-4 flex justify-end gap-4">
            <button
              type="button"
              onClick={closeDialog}
              className="select-none rounded-md border border-neutral-600 px-4 py-1 text-neutral-600 hover:bg-neutral-100"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={loading}
              className="select-none rounded-md border border-blue-600 px-4 py-1 text-blue-600 hover:bg-blue-100 disabled:border-neutral-300 disabled:text-neutral-400 disabled:hover:bg-transparent"
            >
              Confirm
            </button>
          </div>
          </div>
        </form>
      </DraggableDialog>
    </>
  )
}

export default ProposeDeployingForcesForm
