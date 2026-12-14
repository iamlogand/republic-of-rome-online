"use client"

import DraggableDialog from "@/components/DraggableDialog"
import { getEvilOmensLevel } from "@/helpers/gameEffects"

import { ActionProps } from "./meta/types"
import PersuasionPanel from "./sharedPanels/PersuasionPanel"

const CounterBribeForm = ({
  availableAction,
  publicGameState,
  privateGameState,
  selection,
  setSelection,
  onCancel,
  loading,
  feedback,
  submit,
  dialogRef,
  onDialogClose,
}: ActionProps) => {
  const threshold = publicGameState.game?.eraEnds ? 9 : 10
  const maxTalents = privateGameState.faction?.treasury ?? 0

  const newCounterBribe = parseInt((selection["Talents"] as string) ?? "0")

  const setTalents = (value: number) => {
    const clamped = Math.max(0, Math.min(maxTalents, value))
    setSelection((prev) => ({ ...(prev ?? {}), Talents: String(clamped) }))
  }

  const persuader = publicGameState.senators.find((s) =>
    s.statusItems.includes("persuader"),
  )
  const target = publicGameState.senators.find((s) =>
    s.statusItems.includes("persuasion target"),
  )
  const bribe = (() => {
    const item = persuader?.statusItems.find((s) => s.startsWith("bribed "))
    return item ? parseInt(item.split(" ")[1]) : 0
  })()
  const evilOmensLevel = getEvilOmensLevel(publicGameState.game?.effects ?? [])
  const modifier =
    persuader && target
      ? persuader.oratory +
        persuader.influence +
        2 * bribe +
        evilOmensLevel -
        target.loyalty -
        target.talents -
        (target.faction ? 7 : 0) -
        newCounterBribe
      : 0

  const handleSubmit = async (e: React.SyntheticEvent<HTMLFormElement>) => {
    e.preventDefault()
    await submit(selection)
  }

  return (
    <DraggableDialog
      ref={dialogRef}
      title={availableAction.name}
      width={420}
      onClose={onDialogClose}
    >
      <form onSubmit={handleSubmit}>
        <div className="flex flex-col gap-6 px-6 pb-6">
          <p>
            Prevent persuasion by transferring talents from your faction
            treasury to {target?.displayName} as a counter-bribe.
          </p>
          {feedback && (
            <div className="inline-flex rounded-md bg-red-50 px-2 py-1 text-red-600">
              <p>{feedback}</p>
            </div>
          )}
          <PersuasionPanel
            bribe={newCounterBribe}
            setBribe={setTalents}
            maxBribe={maxTalents}
            modifier={modifier}
            threshold={threshold}
            label="Talents"
          />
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
              disabled={loading || newCounterBribe < 1}
              className="select-none rounded-md border border-blue-600 px-4 py-1 text-blue-600 hover:bg-blue-100 disabled:border-neutral-300 disabled:text-neutral-400 disabled:hover:bg-transparent"
            >
              Confirm
            </button>
          </div>
        </div>
      </form>
    </DraggableDialog>
  )
}

export default CounterBribeForm
