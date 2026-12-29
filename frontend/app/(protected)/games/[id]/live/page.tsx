"use client"

import { useCallback, useEffect, useRef, useState } from "react"

import { DebouncedFunc, debounce } from "lodash"
import { useParams, useRouter } from "next/navigation"

import CombatCalculation, {
  CombatCalculationData,
} from "@/classes/CombatCalculation"
import Measure, { MeasureData } from "@/classes/Measure"
import Motion from "@/classes/Motion"
import PublicGameState from "@/classes/PublicGameState"
import CombatCalculator, {
  CombatCalculatorHandle,
} from "@/components/CombatCalculator"
import DebugPanel, { DebugPanelHandle } from "@/components/DebugPanel"
import GameBar from "@/components/GameBar"
import GameMain from "@/components/GameMain"
import LogList from "@/components/LogList"
import PersuasionCalculator, {
  PersuasionCalculatorHandle,
} from "@/components/PersuasionCalculator"
import SenateBar from "@/components/SenateBar"
import WaitingForBanner from "@/components/WaitingForBanner"
import { ActionSelection } from "@/components/actionForms/meta/types"
import ActionBar from "@/components/actionForms/meta/ActionBar"
import { useGameContext } from "@/contexts/GameContext"
import { getDeployedForces } from "@/helpers/deploymentProposal"
import { getEvilOmensLevel } from "@/helpers/gameEffects"
import useIsViewportSupported from "@/hooks/useIsViewportSupported"

/** Stringify parameters for comparison, stripping null/undefined values and
 *  sorting keys so that key-order differences (e.g. from PostgreSQL's jsonb
 *  alphabetical sorting) don't cause false mismatches. */
const normalizeParameters = (params: Record<string, unknown>): string => {
  const stripped: Record<string, unknown> = {}
  for (const key of Object.keys(params).sort()) {
    if (params[key] !== null && params[key] !== undefined) stripped[key] = params[key]
  }
  return JSON.stringify(stripped)
}

const LiveGamePage = () => {
  const {
    publicGameState,
    privateGameState,
    lastGameMessage,
    sendJsonMessage,
  } = useGameContext()
  const params = useParams()
  const router = useRouter()
  const isViewportSupported = useIsViewportSupported()

  // Combat calculations — local state synced to other players via WebSocket
  const [combatCalculations, setCombatCalculations] = useState<
    CombatCalculation[]
  >([])
  const [combatCalculationsTimestamp, setCombatCalculationsTimestamp] =
    useState<string>(new Date(Date.now() - 60000).toISOString())
  const latestCalculationsRef = useRef<CombatCalculation[]>([])
  const pendingUpdatesRef = useRef<Map<number | "proposal" | null, boolean>>(
    new Map(),
  )
  const debouncedSendRef = useRef<DebouncedFunc<() => void> | null>(null)

  // Active motion measures — local state synced via WebSocket
  const [localMeasures, setLocalMeasures] = useState<Measure[]>([])
  const [localAvailableMeasureTypes, setLocalAvailableMeasureTypes] = useState<
    Record<string, { available: boolean; reasons: string[] }>
  >({})
  const [activeMotionId, setActiveMotionId] = useState<number | null>(null)
  const [motionMeasuresTimestamp, setMotionMeasuresTimestamp] =
    useState<string>(new Date(Date.now() - 60000).toISOString())
  const latestMeasuresRef = useRef<Measure[]>([])
  const draftKeyRef = useRef<string | null>(null)
  const activeMotionIdRef = useRef<number | null>(null)
  const pendingMeasureUpdateRef = useRef(false)
  const [measuresLoading, setMeasuresLoading] = useState(false)
  const sentMeasurePayloadRef = useRef<string | null>(null)
  const measureTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null)
  const debouncedSendMeasuresRef = useRef<DebouncedFunc<() => void> | null>(
    null,
  )

  // Action selection — local UI state, never leaves the browser
  const [selectionMap, setSelectionMap] = useState<
    Record<string, ActionSelection>
  >({})
  const [expandedActionId, setExpandedActionId] = useState<string | null>(null)
  const [actionResetKey, setActionResetKey] = useState(0)

  // Debug panel (only shown when TEST_ENDPOINTS_ENABLED)
  const debugPanelRef = useRef<DebugPanelHandle>(null)
  const [devEndpointsEnabled, setDevEndpointsEnabled] = useState(false)

  // Player buttons are off until turned on from the debug panel. Remembered
  // because switching player reloads the page, which would otherwise hide them
  // again on every switch.
  const [showPlayerButtons, setShowPlayerButtons] = useState(false)

  useEffect(() => {
    try {
      setShowPlayerButtons(
        localStorage.getItem("dev_show_player_buttons") === "true",
      )
    } catch {}
  }, [])

  const handleShowPlayerButtonsChange = useCallback((show: boolean) => {
    setShowPlayerButtons(show)
    try {
      localStorage.setItem("dev_show_player_buttons", String(show))
    } catch {}
  }, [])

  useEffect(() => {
    fetch(`${process.env.NEXT_PUBLIC_BACKEND_ORIGIN}/api/test/presets/`, {
      credentials: "include",
    })
      .then((r) => {
        if (r.ok) setDevEndpointsEnabled(true)
      })
      .catch(() => {})
  }, [])

  useEffect(() => {
    if (publicGameState?.game && publicGameState.game.status === "pending") {
      router.replace(`/games/${params.id}`)
    }
  }, [publicGameState, params.id, router])

  if (!debouncedSendRef.current) {
    debouncedSendRef.current = debounce(() => {
      const timestamp = new Date().toISOString()
      const calculationsJson = latestCalculationsRef.current.map((c) => ({
        id: c.id,
        game: c.game,
        name: c.name,
        commander: c.commander,
        war: c.war,
        land_battle: c.battle === "land",
        regular_legions: c.regularLegions,
        veteran_legions: c.veteranLegions,
        fleets: c.fleets,
        evil_omens: c.evilOmens,
        is_dictator: c.isDictator,
        master_of_horse: c.masterOfHorse,
      }))
      sendJsonMessage({ combat_calculations: calculationsJson, timestamp })
      setCombatCalculationsTimestamp(timestamp)
    }, 100)
  }

  if (!debouncedSendMeasuresRef.current) {
    debouncedSendMeasuresRef.current = debounce(() => {
      if (activeMotionIdRef.current === null) return
      const measures = latestMeasuresRef.current
      sentMeasurePayloadRef.current = JSON.stringify(
        measures.map((m) => ({
          type: m.type,
          params: normalizeParameters(m.parameters),
        })),
      )
      const timestamp = new Date().toISOString()
      sendJsonMessage({
        motion_measures: {
          motion_id: activeMotionIdRef.current,
          measures: measures.map((m) => ({
            type: m.type,
            parameters: m.parameters,
          })),
        },
        timestamp,
      })
      setMotionMeasuresTimestamp(timestamp)
    }, 100)
  }

  useEffect(() => {
    return () => {
      debouncedSendRef.current?.cancel()
      debouncedSendMeasuresRef.current?.cancel()
    }
  }, [])

  useEffect(() => {
    setSelectionMap({})
    setExpandedActionId(null)
    setActionResetKey((k) => k + 1)
  }, [publicGameState?.game?.phase])

  const calculationsMatch = (
    calc1: CombatCalculation,
    calc2: CombatCalculation,
  ): boolean =>
    calc1.commander === calc2.commander &&
    calc1.war === calc2.war &&
    calc1.battle === calc2.battle &&
    calc1.regularLegions === calc2.regularLegions &&
    calc1.veteranLegions === calc2.veteranLegions &&
    calc1.fleets === calc2.fleets

  useEffect(() => {
    const data = lastGameMessage?.data
    if (!data) return
    const parsedData = JSON.parse(data)
    if (!("combat_calculations" in parsedData)) return

    const timestamp = parsedData.timestamp
    if (timestamp < combatCalculationsTimestamp) return

    const incomingCalculations = parsedData.combat_calculations.map(
      (item: CombatCalculationData) => new CombatCalculation(item),
    )

    setCombatCalculations((prevCalculations) => {
      const result: CombatCalculation[] = []
      const matchedIncomingIds = new Set<number | "proposal" | null>()

      prevCalculations.forEach((localCalc) => {
        let incomingCalc = incomingCalculations.find(
          (c: CombatCalculation) => c.id === localCalc.id,
        )
        if (
          !incomingCalc &&
          localCalc.id === null &&
          pendingUpdatesRef.current.has(null)
        ) {
          incomingCalc = incomingCalculations.find(
            (c: CombatCalculation) =>
              !matchedIncomingIds.has(c.id) && calculationsMatch(localCalc, c),
          )
          if (incomingCalc) {
            matchedIncomingIds.add(incomingCalc.id)
            pendingUpdatesRef.current.delete(null)
            pendingUpdatesRef.current.set(incomingCalc.id, true)
          }
        }
        if (incomingCalc) {
          matchedIncomingIds.add(incomingCalc.id)
        }
        if (pendingUpdatesRef.current.has(localCalc.id)) {
          if (
            incomingCalc &&
            (calculationsMatch(localCalc, incomingCalc) ||
              incomingCalc.autoTransformed)
          ) {
            result.push(incomingCalc)
            pendingUpdatesRef.current.delete(localCalc.id)
          } else if (incomingCalc) {
            result.push(localCalc)
          }
        } else {
          if (incomingCalc) {
            result.push(incomingCalc)
          }
        }
      })

      incomingCalculations.forEach((incomingCalc: CombatCalculation) => {
        if (!matchedIncomingIds.has(incomingCalc.id)) {
          result.push(incomingCalc)
        }
      })

      return result
    })

    setCombatCalculationsTimestamp(timestamp)
  }, [lastGameMessage, combatCalculationsTimestamp])

  // Receive motion_measures messages from the WebSocket
  useEffect(() => {
    const data = lastGameMessage?.data
    if (!data) return
    const parsedData = JSON.parse(data)
    if (!("motion_measures" in parsedData)) return

    const timestamp = parsedData.timestamp
    if (timestamp < motionMeasuresTimestamp) return

    const payload = parsedData.motion_measures
    if (!payload) return

    // Echo for a different motion — ignore
    if (
      activeMotionIdRef.current !== null &&
      payload.motion_id !== activeMotionIdRef.current
    ) {
      setMotionMeasuresTimestamp(timestamp)
      return
    }

    const incomingMeasures = payload.measures.map(
      (item: MeasureData) => new Measure(item),
    )

    setLocalMeasures((prev) => {
      let result: Measure[]
      if (pendingMeasureUpdateRef.current) {
        // Check if local state still matches what we last sent.
        // If so, the server response is authoritative (pipeline may have
        // sanitized parameters, updated options, or recomputed validation).
        const localSnapshot = JSON.stringify(
          prev.map((m) => ({
            type: m.type,
            params: normalizeParameters(m.parameters),
          })),
        )
        if (localSnapshot === sentMeasurePayloadRef.current) {
          // No new edits since we sent — accept server's authoritative response
          pendingMeasureUpdateRef.current = false
          setMeasuresLoading(false)
          if (measureTimeoutRef.current) {
            clearTimeout(measureTimeoutRef.current)
            measureTimeoutRef.current = null
          }
          result = incomingMeasures
        } else {
          // User made edits after we sent — keep local, wait for next response
          result = prev
        }
      } else {
        // Not pending — accept incoming (from another player or initial seed)
        result = incomingMeasures
      }
      latestMeasuresRef.current = result
      return result
    })

    activeMotionIdRef.current = payload.motion_id
    setActiveMotionId(payload.motion_id)
    setLocalAvailableMeasureTypes(payload.available_measure_types ?? {})
    setMotionMeasuresTimestamp(timestamp)
  }, [lastGameMessage, motionMeasuresTimestamp])

  // Seed local measure state from publicGameState when no edit is in flight.
  // Handles initial load and transitions (e.g. building → voting).
  const getActiveMotion = (motions: Motion[]): Motion | null => {
    const sorted = [...motions].sort((a, b) => b.id - a.id)
    return (
      sorted.find((m) => m.status === "voting") ??
      sorted.find((m) => m.status === "building") ??
      sorted.find((m) => m.status !== "pending") ??
      null
    )
  }

  useEffect(() => {
    if (!publicGameState) return
    const activeMotion = getActiveMotion(publicGameState.motions)
    // A takeover keeps the motion ID but replaces the draft, even for a PM
    // playing their own tribune. Discard unsent edits from the previous draft.
    const draftKey =
      activeMotion?.status === "building"
        ? `${activeMotion.id}:${activeMotion.owner}:${activeMotion.proposedViaTribune}`
        : null
    if (draftKeyRef.current !== draftKey) {
      draftKeyRef.current = draftKey
      debouncedSendMeasuresRef.current?.cancel()
      pendingMeasureUpdateRef.current = false
      if (measureTimeoutRef.current) clearTimeout(measureTimeoutRef.current)
      setMeasuresLoading(false)
    }
    if (pendingMeasureUpdateRef.current) return
    if (!activeMotion) {
      activeMotionIdRef.current = null
      setActiveMotionId(null)
      return
    }
    const measures = publicGameState.measures
      .filter((m) => m.motion === activeMotion.id)
      .sort((a, b) => a.position - b.position)
    activeMotionIdRef.current = activeMotion.id
    setActiveMotionId(activeMotion.id)
    setLocalMeasures(measures)
    latestMeasuresRef.current = measures
    setLocalAvailableMeasureTypes(activeMotion.availableMeasureTypes)
  }, [publicGameState])

  // Auto-switch naval calculations to land when a war's naval strength reaches 0.
  // Auto-clamp evil omens to the actual game level.
  useEffect(() => {
    if (!publicGameState) return
    const actualEvilOmensLevel = getEvilOmensLevel(
      publicGameState.game?.effects ?? [],
    )
    setCombatCalculations((prev) => {
      let changed = false
      const updated = prev.map((calc) => {
        let next = calc
        const war = publicGameState.wars.find((w) => w.id === calc.war)
        if (
          calc.battle === "naval" &&
          calc.war !== null &&
          war &&
          war.navalStrength === 0
        ) {
          changed = true
          next = new CombatCalculation({
            id: next.id as number | null,
            game: next.game,
            name: next.name,
            commander: next.commander,
            war: next.war,
            land_battle: true,
            regular_legions: next.regularLegions,
            veteran_legions: next.veteranLegions,
            fleets: next.fleets,
            evil_omens: next.evilOmens,
            auto_transformed: next.autoTransformed,
            is_dictator: next.isDictator,
            master_of_horse: next.masterOfHorse,
          })
        }
        if (next.evilOmens > actualEvilOmensLevel) {
          changed = true
          next = new CombatCalculation({
            id: next.id as number | null,
            game: next.game,
            name: next.name,
            commander: next.commander,
            war: next.war,
            land_battle: next.battle === "land",
            regular_legions: next.regularLegions,
            veteran_legions: next.veteranLegions,
            fleets: next.fleets,
            evil_omens: actualEvilOmensLevel,
            auto_transformed: next.autoTransformed,
            is_dictator: next.isDictator,
            master_of_horse: next.masterOfHorse,
          })
        }
        return next
      })
      if (changed) {
        latestCalculationsRef.current = updated
        updated.forEach((calc, i) => {
          if (calc !== prev[i]) {
            pendingUpdatesRef.current.set(calc.id, true)
          }
        })
        debouncedSendRef.current?.()
      }
      return changed ? updated : prev
    })
  }, [publicGameState])

  const updateCombatCalculations = (calculations: CombatCalculation[]) => {
    setCombatCalculations(calculations)
    latestCalculationsRef.current = calculations
    calculations.forEach((calc) => {
      pendingUpdatesRef.current.set(calc.id, true)
    })
    debouncedSendRef.current?.()
  }

  const updateMotionMeasures = useCallback(
    (measures: { type: string; parameters: Record<string, unknown> }[]) => {
      const motionId = activeMotionIdRef.current
      if (motionId === null) return
      const currentMeasures = latestMeasuresRef.current
      const newMeasures = measures.map(
        (m, i) => {
          const current = currentMeasures[i]
          return new Measure({
            id: current?.id ?? 0,
            motion: motionId,
            type: m.type,
            position: i,
            parameters: m.parameters,
            parameter_options: current?.parameterOptions ?? {},
            validation_errors: current?.validationErrors ?? ["Not yet validated"],
            consent_required: current?.consentRequired ?? false,
            consent_requested: current?.consentRequested ?? false,
            consent_granted: current?.consentGranted ?? false,
            consent_senator: current?.consentSenator ?? null,
          })
        },
      )
      setLocalMeasures(newMeasures)
      latestMeasuresRef.current = newMeasures
      pendingMeasureUpdateRef.current = true

      // Safety timeout: reset pending state if no matching response arrives
      if (measureTimeoutRef.current) clearTimeout(measureTimeoutRef.current)
      measureTimeoutRef.current = setTimeout(() => {
        pendingMeasureUpdateRef.current = false
        setMeasuresLoading(false)
      }, 10000)

      // Only show loading state when new measure types are introduced
      // (which need server validation), not on pure deletions or
      // parameter-only changes.
      const currentTypes = new Set(currentMeasures.map((m) => m.type))
      const hasNewTypes = newMeasures.some((m) => !currentTypes.has(m.type))
      if (hasNewTypes) {
        setMeasuresLoading(true)
      }

      debouncedSendMeasuresRef.current?.()
    },
    [],
  )

  const combatCalculatorRef = useRef<CombatCalculatorHandle>(null)
  const persuasionCalculatorRef = useRef<PersuasionCalculatorHandle>(null)

  const handleActionSubmitSuccess = useCallback((id: string) => {
    setSelectionMap((prev) => ({ ...prev, [id]: {} }))
    setActionResetKey((k) => k + 1)
  }, [])

  const updateSelection = useCallback(
    (
      id: string | number,
      newSelection:
        | ActionSelection
        | ((prev: ActionSelection | undefined) => ActionSelection),
    ) => {
      setSelectionMap((prev) => ({
        ...prev,
        [id]:
          typeof newSelection === "function"
            ? newSelection(prev[id] ?? {})
            : newSelection,
      }))
    },
    [],
  )

  const handleTransferToProposal = useCallback(
    (calculation: CombatCalculation) => {
      if (!privateGameState || !publicGameState) return

      const deployed = getDeployedForces(
        publicGameState,
        calculation.commander,
        calculation.war,
      )

      const additionalRegularNeeded = Math.max(
        0,
        calculation.regularLegions - deployed.legions,
      )
      const additionalVeteransNeeded = Math.max(
        0,
        calculation.veteranLegions - deployed.veteranLegions,
      )
      const additionalFleetsNeeded = Math.max(
        0,
        calculation.fleets - deployed.fleets,
      )

      const availableRegularLegions = publicGameState.legions
        .filter((l) => !l.veteran && l.campaign === null)
        .sort((a, b) => a.number - b.number)
        .slice(0, additionalRegularNeeded)
        .map((l) => l.id)

      const availableVeteranLegions = publicGameState.legions
        .filter((l) => l.veteran && l.campaign === null)
        .sort((a, b) => a.number - b.number)
        .slice(0, additionalVeteransNeeded)
        .map((l) => l.id)

      const availableFleets = publicGameState.fleets
        .filter((f) => f.campaign === null)
        .sort((a, b) => a.number - b.number)
        .slice(0, additionalFleetsNeeded)
        .map((f) => f.id)

      const existingCampaign =
        calculation.commander !== null && calculation.war !== null
          ? publicGameState.campaigns.find(
              (c) =>
                c.commander === calculation.commander &&
                c.war === calculation.war,
            )
          : undefined

      if (existingCampaign) {
        const reinforceAction = privateGameState.availableActions.find(
          (action) => action.name === "Propose reinforcing proconsul",
        )
        if (!reinforceAction) return

        const newSelection: ActionSelection = {}
        newSelection["Campaign"] = existingCampaign.id
        if (calculation.regularLegions > 0 || calculation.veteranLegions > 0) {
          newSelection["Legions"] = [
            ...availableRegularLegions,
            ...availableVeteranLegions,
          ]
        }
        if (calculation.fleets > 0) {
          newSelection["Fleets"] = availableFleets
        }
        updateSelection(reinforceAction.identifier, newSelection)
        setExpandedActionId(reinforceAction.identifier)
        return
      }

      const deployAction = privateGameState.availableActions.find(
        (action) => action.name === "Propose deploying forces",
      )
      if (!deployAction) return

      const newSelection: ActionSelection = {}
      if (calculation.commander !== null) {
        newSelection["Commander"] = calculation.commander
      }
      if (calculation.war !== null) {
        newSelection["Target war"] = calculation.war
      }
      if (calculation.regularLegions > 0 || calculation.veteranLegions > 0) {
        newSelection["Legions"] = [
          ...availableRegularLegions,
          ...availableVeteranLegions,
        ]
      }
      if (calculation.fleets > 0) {
        newSelection["Fleets"] = availableFleets
      }
      updateSelection(deployAction.identifier, newSelection)
      setExpandedActionId(deployAction.identifier)
    },
    [privateGameState, publicGameState, updateSelection],
  )

  if (!publicGameState?.game) return null
  if (publicGameState.game.status === "pending") return null

  const game = publicGameState.game

  return (
    <>
      {!isViewportSupported && (
        <div className="flex h-screen items-center justify-center">
          <p className="m-2 text-center text-neutral-600">
            This page requires a larger screen to display correctly
          </p>
        </div>
      )}
      <div
        className={`h-screen flex-col overflow-hidden ${isViewportSupported ? "flex" : "hidden"}`}
      >
        <GameBar
          publicGameState={publicGameState as PublicGameState}
          privateGameState={privateGameState}
          onCombatCalculatorOpen={() => combatCalculatorRef.current?.open()}
          onPersuasionCalculatorOpen={() =>
            persuasionCalculatorRef.current?.open()
          }
          onDebugPanelOpen={
            devEndpointsEnabled
              ? () => debugPanelRef.current?.open()
              : undefined
          }
          showPlayerButtons={showPlayerButtons}
        />
        <WaitingForBanner
          publicGameState={publicGameState as PublicGameState}
          myFactionId={privateGameState?.faction?.id}
        />
        {devEndpointsEnabled && (
          <DebugPanel
            ref={debugPanelRef}
            gameId={game.id}
            showPlayerButtons={showPlayerButtons}
            onShowPlayerButtonsChange={handleShowPlayerButtonsChange}
          />
        )}
        <CombatCalculator
          ref={combatCalculatorRef}
          publicGameState={publicGameState as PublicGameState}
          privateGameState={privateGameState}
          combatCalculations={combatCalculations}
          updateCombatCalculations={updateCombatCalculations}
          onTransferToProposal={handleTransferToProposal}
        />
        <PersuasionCalculator
          ref={persuasionCalculatorRef}
          publicGameState={publicGameState as PublicGameState}
        />
        <div className="flex flex-1 overflow-hidden border-t border-neutral-300">
          <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
            <SenateBar
              publicGameState={publicGameState as PublicGameState}
              localMeasures={localMeasures}
              localAvailableMeasureTypes={localAvailableMeasureTypes}
              activeMotionId={activeMotionId}
              updateMotionMeasures={updateMotionMeasures}
              measuresLoading={measuresLoading}
              myFactionId={privateGameState?.faction?.id}
            />
            <GameMain
              publicGameState={publicGameState as PublicGameState}
              privateGameState={privateGameState}
            />
            {privateGameState && !game.finishedOn && (
              <ActionBar
                privateGameState={privateGameState}
                publicGameState={publicGameState as PublicGameState}
                selectionMap={selectionMap}
                updateSelection={updateSelection}
                expandedActionId={expandedActionId}
                setExpandedActionId={setExpandedActionId}
                actionResetKey={actionResetKey}
                onSubmitSuccess={handleActionSubmitSuccess}
              />
            )}
          </div>
          <div className="border-l border-neutral-300">
            <LogList
              logs={(publicGameState as PublicGameState).logs}
              storageKey={`game-${params.id}`}
            />
          </div>
        </div>
      </div>
    </>
  )
}

export default LiveGamePage
