"use client"

import Senator from "@/classes/Senator"
import ActionDescription from "@/components/ActionDescription"
import Dialog from "@/components/elements/Dialog"
import NumberField from "@/components/fields/NumberField"
import SelectSenatorField from "@/components/fields/SelectSenatorField"
import { getEvilOmensLevel } from "@/helpers/gameEffects"

import { ActionProps } from "./meta/types"

interface AssassinationRow {
  result: string
  description: string
  chance: (modifier: number) => string
}

const percentage = (lo: number, hi: number): string => {
  const clamped_lo = Math.max(1, lo)
  const clamped_hi = Math.min(6, hi)
  if (clamped_lo > clamped_hi) return "0%"
  const count = clamped_hi - clamped_lo + 1
  return `${Math.round((count / 6) * 100)}%`
}

const ASSASSINATION_TABLE: AssassinationRow[] = [
  {
    result: "Caught",
    description: "Assassin is executed",
    chance: (mod) => percentage(1, 2 - mod),
  },
  {
    result: "No Effect",
    description: "Target survives",
    chance: (mod) => percentage(3 - mod, 4 - mod),
  },
  {
    result: "Killed",
    description: "Target is assassinated",
    chance: (mod) => percentage(5 - mod, 6),
  },
]

const AttemptAssassinationForm = ({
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
  const myFactionId = availableAction.faction

  const ownSenators = publicGameState.senators
    .filter(
      (s: Senator) =>
        s.alive && s.location === "Rome" && s.faction === myFactionId,
    )
    .sort((a: Senator, b: Senator) => a.familyName.localeCompare(b.familyName))

  // Build targetable senators grouped by faction, excluding already-targeted factions
  const targetableFactions = publicGameState.factions.filter(
    (f) =>
      f.id !== myFactionId && !f.statusItems.includes("assassination targeted"),
  )

  const targetableSenators = publicGameState.senators
    .filter(
      (s: Senator) =>
        s.alive &&
        s.location === "Rome" &&
        s.faction !== null &&
        s.faction !== myFactionId &&
        !s.titles.includes("Consul for Life") &&
        targetableFactions.some((f) => f.id === s.faction),
    )
    .sort((a: Senator, b: Senator) => a.familyName.localeCompare(b.familyName))

  const assassinCardCount =
    privateGameState.faction?.cards.filter((c) => c === "assassin").length ?? 0

  const assassinId = (selection["Assassin"] as string) ?? ""
  const targetId = (selection["Target"] as string) ?? ""
  const assassinCards = parseInt((selection["Assassin cards"] as string) ?? "0")

  const setAssassinCards = (val: number) => {
    const clamped = Math.max(0, Math.min(assassinCardCount, val))
    setSelection((prev) => ({
      ...(prev ?? {}),
      "Assassin cards": String(clamped),
    }))
  }

  const evilOmensLevel = getEvilOmensLevel(publicGameState.game?.effects ?? [])

  const modifier = assassinCards - evilOmensLevel

  const targetSenator = targetId
    ? publicGameState.senators.find((s: Senator) => String(s.id) === targetId)
    : null
  const targetFactionCardCount = targetSenator
    ? (publicGameState.factions.find((f) => f.id === targetSenator.faction)
        ?.cardCount ?? 0)
    : 0

  const canSubmit = !!assassinId && !!targetId

  const handleSubmit = async (e: React.SyntheticEvent<HTMLFormElement>) => {
    e.preventDefault()
    if (!canSubmit) return
    const payload: Record<string, unknown> = {
      Assassin: assassinId,
      Target: targetId,
    }
    if (assassinCardCount > 0) {
      payload["Assassin cards"] = String(assassinCards)
    }
    await submit(payload)
  }

  return (
    <Dialog
      ref={dialogRef}
      title={availableAction.name}
      width={480}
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

          <div className="flex w-0 min-w-full flex-col gap-6">
            {/* Assassin selector */}
            <SelectSenatorField
              variant="form"
              label="Assassin"
              value={assassinId ? parseInt(assassinId) : null}
              senators={ownSenators}
              factions={publicGameState.factions}
              onChange={(id) =>
                setSelection((prev) => {
                  if (id === null) {
                    const { Assassin: _Assassin, ...rest } = prev ?? {}
                    return rest
                  }
                  return { ...(prev ?? {}), Assassin: String(id) }
                })
              }
            />

            {/* Target selector, grouped by faction */}
            <SelectSenatorField
              variant="form"
              label="Target"
              value={targetId ? parseInt(targetId) : null}
              senators={targetableSenators}
              factions={targetableFactions}
              onChange={(id) =>
                setSelection((prev) => {
                  if (id === null) {
                    const { Target: _Target, ...rest } = prev ?? {}
                    return rest
                  }
                  return { ...(prev ?? {}), Target: String(id) }
                })
              }
            />

            {/* Assassin cards input */}
            {assassinCardCount > 0 && (
              <NumberField
                variant="form"
                label="Assassin cards to play"
                value={assassinCards}
                onChange={setAssassinCards}
                min={0}
                max={assassinCardCount}
              />
            )}

            {/* Assassination table */}
            <div className="flex flex-col gap-1">
              <p className="font-semibold">
                Assassination table
                {modifier !== 0 && (
                  <span className="ml-1 font-normal text-neutral-500">
                    ({modifier > 0 ? "+" : ""}
                    {modifier} modifier)
                  </span>
                )}
              </p>
              <table className="w-full border-collapse text-sm">
                <thead>
                  <tr className="border-b border-neutral-300">
                    <th className="py-1 pr-4 text-left font-semibold">
                      Chance
                    </th>
                    <th className="py-1 pr-4 text-left font-semibold">
                      Result
                    </th>
                    <th className="py-1 text-left font-semibold">Effect</th>
                  </tr>
                </thead>
                <tbody>
                  {ASSASSINATION_TABLE.map((row) => (
                    <tr key={row.result} className="">
                      <td className="py-1 pr-4">{row.chance(modifier)}</td>
                      <td className="py-1 pr-4">{row.result}</td>
                      <td className="py-1 text-neutral-600">
                        {row.description}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {targetFactionCardCount > 0 && (
                <p className="mt-2 text-sm text-neutral-500">
                  The target&apos;s faction may hold a Secret Bodyguard that
                  could change the outcome.
                </p>
              )}
            </div>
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
              disabled={loading || !canSubmit}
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

export default AttemptAssassinationForm
