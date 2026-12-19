"use client"

import PublicGameState from "@/classes/PublicGameState"
import NumberField from "@/components/fields/NumberField"
import SelectSenatorField from "@/components/fields/SelectSenatorField"
import { getEvilOmensLevel } from "@/helpers/gameEffects"
import { calculatePersuasion } from "@/helpers/persuasion"

import CheckboxField from "./fields/CheckboxField"

export interface PersuasionCalculationState {
  id: number
  persuaderId: number | null
  targetId: number | null
  persuaderBribe: number
  counterBribes: number
  evilOmens: number
  eraEnds: boolean
}

interface PersuasionCalculationPanelProps {
  calculation: PersuasionCalculationState
  publicGameState: PublicGameState
  updateCalculation: (
    update: Partial<Omit<PersuasionCalculationState, "id">>,
  ) => void
}

const PersuasionCalculationPanel = ({
  calculation,
  publicGameState,
  updateCalculation,
}: PersuasionCalculationPanelProps) => {
  const eligibleSenators = publicGameState.senators.filter(
    (s) => s.alive && s.location === "Rome",
  )
  const eligiblePersuaders = eligibleSenators.filter((s) => s.faction !== null)

  const persuader =
    eligiblePersuaders.find((s) => s.id === calculation.persuaderId) ?? null
  const target =
    eligibleSenators.find((s) => s.id === calculation.targetId) ?? null

  const actualEvilOmens = getEvilOmensLevel(publicGameState.game?.effects ?? [])

  const availableTargets = eligibleSenators.filter(
    (s) =>
      s.id !== calculation.persuaderId &&
      !(
        persuader !== null &&
        persuader.faction !== null &&
        s.faction === persuader.faction
      ),
  )

  const result =
    persuader && target
      ? calculatePersuasion({
          oratory: persuader.oratory,
          influence: persuader.influence,
          loyalty: target.loyalty,
          targetTalents: 0,
          alignedTarget: target.faction !== null,
          persuaderBribe: calculation.persuaderBribe,
          counterBribes: calculation.counterBribes,
          evilOmens: calculation.evilOmens,
          eraEnds: calculation.eraEnds,
        })
      : null

  const clampValue = (value: number, maximum?: number) =>
    Math.max(
      0,
      Math.min(maximum ?? Number.MAX_SAFE_INTEGER, Math.floor(value || 0)),
    )

  return (
    <>
      <div className="grid grid-cols-2 gap-12">
        <div className="flex flex-col gap-6">
          <SelectSenatorField
            variant="form"
            label="Persuader"
            value={calculation.persuaderId}
            senators={eligiblePersuaders}
            factions={publicGameState.factions}
            onChange={(id) => {
              const newPersuader =
                id !== null
                  ? (eligibleSenators.find((s) => s.id === id) ?? null)
                  : null
              const targetBecomesInvalid =
                newPersuader !== null &&
                newPersuader.faction !== null &&
                target?.faction === newPersuader.faction
              updateCalculation({
                persuaderId: id,
                ...(targetBecomesInvalid ? { targetId: null } : {}),
              })
            }}
          />

          <div className="flex flex-col gap-1">
            <NumberField
              variant="form"
              id={`persuader-bribe-${calculation.id}`}
              label="Persuader bribe"
              value={calculation.persuaderBribe}
              min={0}
              onChange={(value) =>
                updateCalculation({ persuaderBribe: clampValue(value) })
              }
            />
            {persuader && (
              <p className="text-sm text-neutral-500">
                Selected persuader has{" "}
                <button
                  type="button"
                  className="text-blue-600 hover:underline"
                  onClick={() =>
                    updateCalculation({ persuaderBribe: persuader.talents })
                  }
                >
                  {persuader.talents}T
                </button>
              </p>
            )}
          </div>

          <CheckboxField
            checked={calculation.eraEnds}
            onChange={(checked) => updateCalculation({ eraEnds: checked })}
          >
            Era Ends
          </CheckboxField>

          {actualEvilOmens > 0 && (
            <NumberField
              variant="form"
              id={`evil-omens-${calculation.id}`}
              label="Evil omens"
              value={calculation.evilOmens}
              min={0}
              max={actualEvilOmens}
              onChange={(value) =>
                updateCalculation({
                  evilOmens: clampValue(value, actualEvilOmens),
                })
              }
            />
          )}
        </div>

        <div className="flex flex-col gap-6">
          <SelectSenatorField
            variant="form"
            label="Target"
            value={calculation.targetId}
            senators={availableTargets}
            factions={publicGameState.factions}
            onChange={(id) => updateCalculation({ targetId: id })}
          />

          <div className="flex flex-col gap-1">
            <NumberField
              variant="form"
              id={`counter-bribe-${calculation.id}`}
              label="Talents and counter-bribes"
              value={calculation.counterBribes}
              min={0}
              onChange={(value) =>
                updateCalculation({ counterBribes: clampValue(value) })
              }
            />
            {target && (
              <p className="text-sm text-neutral-500">
                Selected target has{" "}
                <button
                  type="button"
                  className="text-blue-600 hover:underline"
                  onClick={() =>
                    updateCalculation({ counterBribes: target.talents })
                  }
                >
                  {target.talents}T
                </button>
              </p>
            )}
          </div>
        </div>
      </div>

      <div
        aria-live="polite"
        className="mt-6 rounded-md bg-blue-50 px-4 py-4 text-center text-blue-700"
      >
        <div className="text-sm">Chance of success</div>
        <strong className="text-3xl">
          {result ? `${result.chancePercent}%` : "—"}
        </strong>
      </div>
    </>
  )
}

export default PersuasionCalculationPanel
