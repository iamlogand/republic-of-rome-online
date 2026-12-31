import { useCallback } from "react"

import CombatCalculation from "@/classes/CombatCalculation"
import CheckboxField from "@/components/fields/CheckboxField"
import NumberField from "@/components/fields/NumberField"
import PublicGameState from "@/classes/PublicGameState"
import Senator from "@/classes/Senator"
import War from "@/classes/War"
import SelectSenatorField from "@/components/fields/SelectSenatorField"
import SelectWarField from "@/components/fields/SelectWarField"
import WarStrength from "@/components/WarStrength"
import { SERIES_NULLIFIERS } from "@/data/statesmen"
import getDiceProbability from "@/helpers/dice"
import { getEvilOmensLevel } from "@/helpers/gameEffects"
import {
  compareWars,
  getActiveLeaders,
  getWarStrengthBreakdown,
} from "@/helpers/wars"

interface CombatCalculatorItemProps {
  publicGameState: PublicGameState
  combatCalculation: CombatCalculation
  updateCombatCalculation: (combatCalculation: CombatCalculation) => void
  isReadOnly?: boolean
}

const CombatCalculatorItem = ({
  publicGameState,
  combatCalculation,
  updateCombatCalculation,
  isReadOnly = false,
}: CombatCalculatorItemProps) => {
  const commander = publicGameState.senators.find(
    (commander: Senator) => commander.id === combatCalculation.commander,
  )

  const setCommander = (commander: number | null) => {
    if (combatCalculation.commander !== commander) {
      const masterOfHorse =
        combatCalculation.masterOfHorse === commander
          ? null
          : combatCalculation.masterOfHorse
      updateCombatCalculation({
        ...combatCalculation,
        commander,
        masterOfHorse,
      })
    }
  }

  const war = publicGameState.wars.find(
    (war: War) => war.id === combatCalculation.war,
  )

  const enemyLeaders = war
    ? getActiveLeaders(war, publicGameState.enemyLeaders)
    : []

  const setWar = (warId: number | null) => {
    if (combatCalculation.war !== warId) {
      const newWar =
        warId !== null
          ? publicGameState.wars.find((w: War) => w.id === warId)
          : undefined
      const newBattle: "land" | "naval" = newWar
        ? newWar.navalStrength > 0
          ? "naval"
          : "land"
        : combatCalculation.battle
      updateCombatCalculation({
        ...combatCalculation,
        war: warId,
        battle: newBattle,
      })
    }
  }

  const setRegularLegions = (value: number) => {
    if (combatCalculation.regularLegions !== value) {
      updateCombatCalculation({ ...combatCalculation, regularLegions: value })
    }
  }

  const setVeteranLegions = (value: number) => {
    if (combatCalculation.veteranLegions !== value) {
      updateCombatCalculation({
        ...combatCalculation,
        veteranLegions: value,
      })
    }
  }

  const setFleets = (value: number) => {
    if (combatCalculation.fleets !== value) {
      updateCombatCalculation({ ...combatCalculation, fleets: value })
    }
  }

  const setIsDictator = (value: boolean) => {
    updateCombatCalculation({
      ...combatCalculation,
      isDictator: value,
      masterOfHorse: value ? combatCalculation.masterOfHorse : null,
    })
  }

  const setMasterOfHorse = (value: number | null) => {
    updateCombatCalculation({ ...combatCalculation, masterOfHorse: value })
  }

  const mohSenator =
    combatCalculation.isDictator && combatCalculation.masterOfHorse
      ? (publicGameState.senators.find(
          (s: Senator) => s.id === combatCalculation.masterOfHorse,
        ) ?? null)
      : null

  const setBattle = useCallback(
    (value: "land" | "naval", currentCalculation: CombatCalculation) => {
      if (currentCalculation.battle !== value) {
        updateCombatCalculation({ ...currentCalculation, battle: value })
      }
    },
    [updateCombatCalculation],
  )

  let forceStrength =
    combatCalculation.battle === "land"
      ? combatCalculation.regularLegions + combatCalculation.veteranLegions * 2
      : combatCalculation.fleets
  const combinedMilitary =
    (commander?.military ?? 0) + (mohSenator?.military ?? 0)
  forceStrength += Math.min(combinedMilitary, forceStrength)
  // Attacking an imminent war makes it active (§1.07.3321)
  const warsOnceAttacked = publicGameState.wars.map((w: War) =>
    w.id === war?.id ? { ...w, status: "active" as const } : w,
  )
  const warStrengthBreakdown = war
    ? getWarStrengthBreakdown(
        war,
        combatCalculation.battle,
        warsOnceAttacked,
        publicGameState.enemyLeaders,
      )
    : null
  const warStrength = warStrengthBreakdown?.total ?? 0
  const evilOmensLevel = combatCalculation.evilOmens ?? 0

  const actualEvilOmensLevel = getEvilOmensLevel(
    publicGameState.game?.effects ?? [],
  )

  const setEvilOmens = (value: number) => {
    if (combatCalculation.evilOmens !== value) {
      updateCombatCalculation({ ...combatCalculation, evilOmens: value })
    }
  }

  const modifier = forceStrength - warStrength - evilOmensLevel

  const disastersNullified =
    !!commander?.statesmanName &&
    !!war?.seriesName &&
    SERIES_NULLIFIERS[commander.code] === war.seriesName

  const effectiveDisasterNumbers = [
    ...(disastersNullified ? [] : (war?.disasterNumbers ?? [])),
    ...enemyLeaders.map((l) => l.disasterNumber),
  ]
  const effectiveStandoffNumbers = [
    ...(disastersNullified ? [] : (war?.standoffNumbers ?? [])),
    ...enemyLeaders.map((l) => l.standoffNumber),
  ]

  const ignoredNumbers = [
    ...effectiveStandoffNumbers,
    ...effectiveDisasterNumbers,
  ]
  const getResultProbability = (
    range: { min?: number; max?: number },
    rollModifier: number,
  ) =>
    Math.round(getDiceProbability(3, rollModifier, range, ignoredNumbers) * 100)
  const standoffProbability = Math.round(
    getDiceProbability(3, 0, { exacts: effectiveStandoffNumbers }) * 100,
  )
  const disasterProbability = Math.round(
    getDiceProbability(3, 0, { exacts: effectiveDisasterNumbers }) * 100,
  )

  const renderResultProbability = (
    label: string,
    range: { min?: number; max?: number },
  ) => {
    const probability = getResultProbability(range, modifier)
    const probabilityWithoutOmens = getResultProbability(
      range,
      modifier + evilOmensLevel,
    )
    return (
      <div className="whitespace-nowrap rounded-md bg-neutral-100 px-2 py-1 text-neutral-600">
        {label}:{" "}
        {probability === probabilityWithoutOmens ? (
          <>{probability}%</>
        ) : (
          <>
            <s>{probabilityWithoutOmens}%</s>{" "}
            <span className="font-semibold text-red-600">{probability}%</span>
          </>
        )}
      </div>
    )
  }

  const renderNumberField = (
    label: string,
    value: number,
    onChange: (newValue: number) => void,
    max = 25,
  ) => (
    <NumberField
      variant="form"
      label={label}
      value={value}
      onChange={onChange}
      min={0}
      max={max}
      disabled={isReadOnly}
      required
    />
  )

  return (
    <div className="flex flex-col gap-12 py-6 md:flex-row">
      <div className="flex flex-col gap-6">
        <div className="flex flex-col gap-2">
          <SelectSenatorField
            variant="form"
            label="Commander (military skill)"
            value={combatCalculation.commander}
            senators={publicGameState.senators}
            factions={publicGameState.factions}
            onChange={(id) => setCommander(id)}
            disabled={isReadOnly}
          />
          <CheckboxField
            checked={combatCalculation.isDictator}
            onChange={(checked) => setIsDictator(checked)}
            disabled={isReadOnly}
          >
            Dictator
          </CheckboxField>
          {combatCalculation.isDictator && (
            <SelectSenatorField
              variant="form"
              label="Master of Horse (military skill)"
              value={combatCalculation.masterOfHorse}
              senators={publicGameState.senators.filter(
                (s: Senator) => s.id !== combatCalculation.commander,
              )}
              factions={publicGameState.factions}
              onChange={(id) => setMasterOfHorse(id)}
              disabled={isReadOnly}
            />
          )}
        </div>
        <SelectWarField
          variant="form"
          label="Target war"
          value={combatCalculation.war}
          wars={[...publicGameState.wars].sort(compareWars)}
          onChange={(id) => setWar(id)}
          disabled={isReadOnly}
        />
        <div className="flex gap-2">
          {war?.navalStrength !== 0 && (
            <button
              className={`select-none rounded-md border px-4 py-1 ${
                combatCalculation.battle === "naval"
                  ? "border-blue-600 bg-blue-100 text-blue-800"
                  : "border-neutral-400 text-neutral-600 hover:bg-neutral-100 disabled:hover:bg-transparent"
              }`}
              onClick={() => setBattle("naval", combatCalculation)}
              disabled={combatCalculation.battle === "naval" || isReadOnly}
            >
              Naval battle
            </button>
          )}
          <button
            className={`select-none rounded-md border px-4 py-1 ${
              combatCalculation.battle === "land"
                ? "border-green-600 bg-green-100 text-green-800"
                : "border-neutral-400 text-neutral-600 hover:bg-neutral-100 disabled:hover:bg-transparent"
            }`}
            onClick={() => setBattle("land", combatCalculation)}
            disabled={combatCalculation.battle === "land" || isReadOnly}
          >
            Land battle
          </button>
        </div>
        {renderNumberField(
          "Regular legions",
          combatCalculation.regularLegions,
          setRegularLegions,
        )}
        {renderNumberField(
          "Veteran legions",
          combatCalculation.veteranLegions,
          setVeteranLegions,
        )}
        {renderNumberField("Fleets", combatCalculation.fleets, setFleets)}
        {actualEvilOmensLevel > 0 &&
          renderNumberField(
            "Evil omens",
            combatCalculation.evilOmens,
            setEvilOmens,
            actualEvilOmensLevel,
          )}
      </div>
      <div className="flex max-w-[350px] flex-col items-start gap-6">
        <div className="flex flex-col items-start gap-1">
          <div className="font-semibold">Strengths</div>
          <div>Roman force strength: {forceStrength}</div>
          {warStrengthBreakdown && warStrength > 0 && (
            <div className="flex items-baseline gap-1">
              <span>War strength:</span>
              <WarStrength
                label={
                  combatCalculation.battle === "land"
                    ? "Land strength"
                    : "Naval strength"
                }
                breakdown={warStrengthBreakdown}
              />
            </div>
          )}
        </div>
        {warStrength > 0 && (
          <div className="flex flex-col items-start gap-1">
            <div className="font-semibold">Probabilities</div>
            <div className="flex gap-1">
              <div className="flex min-w-[135px] flex-col items-start gap-2">
                {renderResultProbability("Victory", { min: 14 })}
                {renderResultProbability("Stalemate", { min: 8, max: 13 })}
                {renderResultProbability("Defeat", { max: 7 })}
              </div>
              <div className="flex min-w-[135px] flex-col items-start gap-2">
                <div className="rounded-md bg-neutral-100 px-2 py-1 text-neutral-600">
                  Disaster: {disasterProbability}%
                </div>
                <div className="rounded-md bg-neutral-100 px-2 py-1 text-neutral-600">
                  Standoff: {standoffProbability}%
                </div>
              </div>
            </div>
          </div>
        )}
        {((combatCalculation.battle === "land" &&
          (war?.fleetSupport ?? 0) > combatCalculation.fleets) ||
          (warStrength > 0 && evilOmensLevel > 0) ||
          (forceStrength < warStrength &&
            combatCalculation.commander !== null &&
            combatCalculation.war !== null)) && (
          <div className="flex flex-col gap-1">
            <div className="font-semibold">Issues</div>
            <div className="flex flex-col gap-2 text-sm">
              {combatCalculation.battle === "land" &&
                (war?.fleetSupport ?? 0) > combatCalculation.fleets && (
                  <>
                    <div className="rounded-md bg-red-50 px-2 py-1 text-red-600">
                      <strong className="font-semibold">
                        Insufficient fleet support
                      </strong>
                      : a minimum of {war?.fleetSupport} fleets are required to
                      prosecute this war
                    </div>
                  </>
                )}
              {warStrength > 0 && evilOmensLevel > 0 && (
                <div className="rounded-md bg-red-50 px-2 py-1 text-red-600">
                  <strong className="font-semibold">Evil omens</strong>: the
                  combat roll is reduced by {evilOmensLevel}
                </div>
              )}
              {forceStrength < warStrength &&
                combatCalculation.commander !== null &&
                combatCalculation.war !== null && (
                  <>
                    <div className="rounded-md bg-red-50 px-2 py-1 text-red-600">
                      <strong className="font-semibold">Risky command</strong>:
                      commander consent is required for such a dangerous
                      deployment
                    </div>
                  </>
                )}
            </div>
          </div>
        )}
      </div>
    </div>
  )
}

export default CombatCalculatorItem
