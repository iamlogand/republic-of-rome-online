"use client"

import Campaign from "@/classes/Campaign"
import Senator from "@/classes/Senator"
import ActionDescription from "@/components/ActionDescription"
import Dialog from "@/components/elements/Dialog"
import SelectCampaignField from "@/components/fields/SelectCampaignField"
import SelectSenatorField from "@/components/fields/SelectSenatorField"
import { getEligibleCommanders } from "@/helpers/commanderEligibility"

import { ActionProps } from "./meta/types"

const ProposeReplacingProconsulForm = ({
  availableAction,
  publicGameState,
  selection,
  setSelection,
  onCancel,
  loading,
  feedback,
  submit,
  dialogRef,
  onDialogClose,
}: ActionProps) => {
  // Replaceable campaigns: those commanded by a Proconsul
  const proconsulIds = new Set(
    publicGameState.senators
      .filter((s: Senator) => s.titles.includes("Proconsul"))
      .map((s: Senator) => s.id),
  )
  const replaceableCampaigns: Campaign[] = publicGameState.campaigns
    .filter(
      (c: Campaign) =>
        !c.dissolved && c.commander !== null && proconsulIds.has(c.commander),
    )
    .sort((a: Campaign, b: Campaign) => a.id - b.id)

  const availableCommanders = getEligibleCommanders(publicGameState.senators)

  const selectedReplacementId = selection["Replacement commander"]
    ? Number(selection["Replacement commander"])
    : null
  const selectedReplacement = selectedReplacementId
    ? publicGameState.senators.find(
        (s: Senator) => s.id === selectedReplacementId,
      )
    : null
  const isDictator = selectedReplacement?.titles?.includes("Dictator") ?? false
  const masterOfHorse = isDictator
    ? publicGameState.senators.find((s: Senator) =>
        s.titles?.includes("Master of Horse"),
      )
    : null

  const handleSubmit = async (e: React.SyntheticEvent<HTMLFormElement>) => {
    e.preventDefault()
    await submit(selection as object)
  }

  return (
    <Dialog
      ref={dialogRef}
      title={availableAction.name}
      width={420}
      onClose={onDialogClose}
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
            {/* Campaign select */}
            <SelectCampaignField
              variant="form"
              label="Campaign"
              value={
                selection["Campaign"] ? Number(selection["Campaign"]) : null
              }
              campaigns={replaceableCampaigns}
              onChange={(id) =>
                setSelection((prev) => ({
                  ...(prev ?? {}),
                  Campaign: id !== null ? String(id) : "",
                }))
              }
            />

            {/* Replacement commander select */}
            <SelectSenatorField
              variant="form"
              label="Replacement commander"
              value={selectedReplacementId}
              senators={availableCommanders}
              factions={publicGameState.factions}
              onChange={(id) =>
                setSelection((prev) => ({
                  ...(prev ?? {}),
                  "Replacement commander": id !== null ? String(id) : "",
                }))
              }
            />

            {/* MoH info banner (when Dictator selected as replacement) */}
            {isDictator && masterOfHorse && (
              <div className="flex w-0 min-w-full rounded-md text-sm">
                The Dictator will be joined by the Master of Horse
              </div>
            )}
          </div>

          <div className="mt-4 flex justify-end gap-4">
            <button
              type="button"
              onClick={onCancel}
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
    </Dialog>
  )
}

export default ProposeReplacingProconsulForm
