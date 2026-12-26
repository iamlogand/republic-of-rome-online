"use client"

import React from "react"

import Link from "next/link"
import { useRouter } from "next/navigation"

import PrivateGameState from "@/classes/PrivateGameState"
import PublicGameState from "@/classes/PublicGameState"
import FactionCards from "@/components/FactionCards"
import GameEffects from "@/components/GameEffects"
import PlayerPicker from "@/components/PlayerPicker"
import Popover from "@/components/elements/Popover"
import { useAppContext } from "@/contexts/AppContext"
import { forceListToString } from "@/helpers/forceLists"
import { pluralize, toSentenceCase } from "@/helpers/text"

interface GameBarProps {
  publicGameState: PublicGameState
  privateGameState: PrivateGameState | undefined
  onCombatCalculatorOpen: () => void
  onPersuasionCalculatorOpen?: () => void
  onDebugPanelOpen?: () => void
  showPlayerButtons?: boolean
}

const Cell = ({ children }: { children: React.ReactNode }) => (
  <div className="flex h-full items-stretch">{children}</div>
)

const GameBar = ({
  publicGameState,
  privateGameState,
  onCombatCalculatorOpen,
  onPersuasionCalculatorOpen,
  onDebugPanelOpen,
  showPlayerButtons,
}: GameBarProps) => {
  const { user } = useAppContext()
  const router = useRouter()

  const game = publicGameState.game!

  const hrao = publicGameState.senators.find((s) => s.titles.includes("HRAO"))

  const reserveLegions = publicGameState.legions.filter(
    (l) => !l.destroyed && !l.veteran && l.campaign == null,
  )
  const campaignLegions = publicGameState.legions.filter(
    (l) => !l.destroyed && !l.veteran && l.campaign != null,
  )
  const reserveVeterans = publicGameState.legions.filter(
    (l) => !l.destroyed && l.veteran && l.campaign == null,
  )
  const campaignVeterans = publicGameState.legions.filter(
    (l) => !l.destroyed && l.veteran && l.campaign != null,
  )
  const reserveFleets = publicGameState.fleets.filter(
    (f) => !f.destroyed && f.campaign == null,
  )
  const campaignFleets = publicGameState.fleets.filter(
    (f) => !f.destroyed && f.campaign != null,
  )

  const isHost = user?.id === game.host.id

  return (
    <div className="flex h-16 shrink-0 items-stretch divide-x divide-neutral-300">
      {/* Turn */}
      <Cell>
        <Popover
          trigger={
            <div className="flex h-full w-36 flex-col items-center justify-center">
              <span className="shrink-0 tabular-nums">Turn {game.turn}</span>
              <span className="text-sm">
                {toSentenceCase(game.phase)} phase
              </span>
            </div>
          }
        >
          <div className="flex w-max flex-col gap-2 rounded border border-neutral-300 bg-white p-4 shadow-lg">
            {pluralize(game.deckCount, "card")} in the deck
          </div>
        </Popover>
      </Cell>

      {/* State treasury */}
      <Cell>
        <span className="flex flex-col items-center justify-center px-4">
          <span className="text-nowrap text-sm text-neutral-600">
            State treasury
          </span>
          <span className="tabular-nums">{game.stateTreasury}T</span>
        </span>
      </Cell>

      {/* Legions */}
      <Cell>
        <Popover
          trigger={
            <div className="flex h-full flex-col items-center justify-center px-4">
              <span className="text-sm text-neutral-600">Legions</span>
              <span className="tabular-nums">
                {reserveLegions.length}
                {campaignLegions.length > 0 && (
                  <span className="text-neutral-600">
                    {" "}
                    / {campaignLegions.length}
                  </span>
                )}
              </span>
            </div>
          }
        >
          <div className="flex w-max flex-col gap-2 rounded border border-neutral-300 bg-white p-4 shadow-lg">
            {reserveLegions.length > 0 && (
              <div className="flex flex-col gap-1">
                <span>
                  {pluralize(reserveLegions.length, "legion")} in reserve
                </span>
                <div className="text-sm text-neutral-600">
                  {forceListToString(reserveLegions)}
                </div>
              </div>
            )}
            {campaignLegions.length > 0 && (
              <div className="flex flex-col gap-1">
                <span>
                  {pluralize(campaignLegions.length, "legion")} on campaign
                </span>
                <div className="text-sm text-neutral-600">
                  {forceListToString(campaignLegions)}
                </div>
              </div>
            )}
            {reserveLegions.length + campaignLegions.length === 0 && (
              <span className="text-neutral-600">No legions</span>
            )}
          </div>
        </Popover>
      </Cell>

      {/* Veterans */}
      <Cell>
        <Popover
          trigger={
            <div className="flex h-full flex-col items-center justify-center px-4">
              <span className="text-sm text-neutral-600">Veteran Legions</span>
              <span className="tabular-nums">
                {reserveVeterans.length}
                {campaignVeterans.length > 0 && (
                  <span className="text-neutral-600">
                    {" "}
                    / {campaignVeterans.length}
                  </span>
                )}
              </span>
            </div>
          }
        >
          <div className="flex w-max flex-col gap-2 rounded border border-neutral-300 bg-white p-4 shadow-lg">
            {reserveVeterans.length > 0 && (
              <div className="flex flex-col gap-1">
                <span>
                  {pluralize(reserveVeterans.length, "Veteran Legion")} in
                  reserve
                </span>
                <div className="text-sm text-neutral-600">
                  {forceListToString(reserveVeterans)}
                </div>
              </div>
            )}
            {campaignVeterans.length > 0 && (
              <div className="flex flex-col gap-1">
                <span>
                  {pluralize(campaignVeterans.length, "Veteran Legion")} on
                  campaign
                </span>
                <div className="text-sm text-neutral-600">
                  {forceListToString(campaignVeterans)}
                </div>
              </div>
            )}
            {reserveVeterans.length + campaignVeterans.length === 0 && (
              <span className="text-neutral-600">No Veteran Legions</span>
            )}
          </div>
        </Popover>
      </Cell>

      {/* Fleets */}
      <Cell>
        <Popover
          trigger={
            <div className="flex h-full flex-col items-center justify-center px-4">
              <span className="text-sm text-neutral-600">Fleets</span>
              <span className="tabular-nums">
                {reserveFleets.length}
                {campaignFleets.length > 0 && (
                  <span className="text-neutral-600">
                    {" "}
                    / {campaignFleets.length}
                  </span>
                )}
              </span>
            </div>
          }
        >
          <div className="flex w-max flex-col gap-2 rounded border border-neutral-300 bg-white p-4 shadow-lg">
            {reserveFleets.length > 0 && (
              <div className="flex flex-col gap-1">
                <span>
                  {pluralize(reserveFleets.length, "fleet")} in reserve
                </span>

                <div className="text-sm text-neutral-600">
                  {forceListToString(reserveFleets)}
                </div>
              </div>
            )}
            {campaignFleets.length > 0 && (
              <div className="flex flex-col gap-1">
                <span>
                  {pluralize(campaignFleets.length, "fleet")} on campaign
                </span>
                <div className="text-sm text-neutral-600">
                  {forceListToString(campaignFleets)}
                </div>
              </div>
            )}
            {reserveFleets.length + campaignFleets.length === 0 && (
              <span className="text-neutral-600">No fleets</span>
            )}
          </div>
        </Popover>
      </Cell>

      {/* Unrest */}
      <Cell>
        <Popover
          trigger={
            <div className="flex h-full flex-col items-center justify-center px-4">
              <span className="text-sm text-neutral-600">Unrest</span>
              <span className="tabular-nums">{game.unrest}</span>
            </div>
          }
        >
          <div className="flex w-max flex-col gap-2 rounded border border-neutral-300 bg-white p-4 shadow-lg">
            {game.famineSeverity === 0 && game.unprosecutedWars === 0 ? (
              <span className="text-neutral-600">No modifiers</span>
            ) : (
              <ul className="flex flex-col gap-1">
                {game.famineSeverity > 0 && (
                  <li>Famine severity: {game.famineSeverity}</li>
                )}
                {game.unprosecutedWars > 0 && (
                  <li>Unprosecuted wars: {game.unprosecutedWars}</li>
                )}
              </ul>
            )}
          </div>
        </Popover>
      </Cell>

      {/* Effects */}
      <Cell>
        <Popover
          trigger={
            <div className="flex h-full flex-col items-center justify-center px-4">
              <span className="text-sm text-neutral-600">Effects</span>
              <span>{game.effects.length}</span>
            </div>
          }
        >
          <div className="flex w-max flex-col gap-2 rounded border border-neutral-300 bg-white p-4 shadow-lg">
            {game.effects.length > 0 ? (
              <GameEffects effects={game.effects} />
            ) : (
              <span className="text-neutral-600">No effects</span>
            )}
          </div>
        </Popover>
      </Cell>

      {/* HRAO */}
      <Cell>
        <span className="flex flex-col justify-center px-4">
          <span className="text-sm text-neutral-600">HRAO</span>
          {hrao ? (
            <span>{hrao.displayName}</span>
          ) : (
            <span className="text-neutral-600">None</span>
          )}
        </span>
      </Cell>

      {/* Faction */}
      {privateGameState?.faction && (
        <Cell>
          <Popover
            trigger={
              <div className="flex h-full flex-col items-center justify-center px-4">
                <span>{privateGameState?.faction?.displayName}</span>
                <span className="text-sm">{user?.username}</span>
              </div>
            }
          >
            <div className="flex w-max max-w-96 flex-col gap-3 rounded border border-neutral-300 bg-white p-4 shadow-lg">
              <div className="flex justify-between gap-4">
                <span>
                  {pluralize(privateGameState.faction.cards.length, "card")}
                </span>
                <span>
                  {privateGameState.faction.treasury}T in faction treasury
                </span>
              </div>
              <hr className="-mx-4 border-neutral-300" />
              <FactionCards cards={privateGameState.faction.cards} />
            </div>
          </Popover>
        </Cell>
      )}

      {/* Spacer */}
      <div className="flex-1" />

      {/* Persuasion Calculator */}
      {onPersuasionCalculatorOpen && (
        <Cell>
          <button
            type="button"
            onClick={onPersuasionCalculatorOpen}
            className="flex h-full flex-col justify-center px-4 text-sm hover:bg-neutral-100"
          >
            <span>Persuasion</span>
            <span>Calculator</span>
          </button>
        </Cell>
      )}

      {/* Combat Calculator */}
      <Cell>
        <button
          type="button"
          onClick={onCombatCalculatorOpen}
          className="flex h-full flex-col justify-center px-4 text-sm hover:bg-neutral-100"
        >
          <span>Combat</span>
          <span>Calculator</span>
        </button>
      </Cell>

      {/* Player buttons, turned on from the debug panel (dev/test only) */}
      {showPlayerButtons && (
        <PlayerPicker factions={publicGameState.factions} />
      )}

      {/* Debug tools (only in dev/test environments) */}
      {onDebugPanelOpen && (
        <Cell>
          <button
            type="button"
            onClick={onDebugPanelOpen}
            className="flex h-full flex-col justify-center px-4 text-sm hover:bg-neutral-100"
          >
            <span>Debug</span>
            <span>Tools</span>
          </button>
        </Cell>
      )}

      {/* Menu */}
      <Cell>
        <Popover
          trigger={
            <div className="flex h-full w-16 items-center justify-center">
              ☰
            </div>
          }
        >
          <div className="flex min-w-64 flex-col gap-3 rounded border border-neutral-300 bg-white p-4 shadow-lg">
            <div className="flex flex-col gap-1">
              <div className="text-lg font-medium">{game.name}</div>
              <div>Hosted by: {game.host.username}</div>
              {game.startedOn && (
                <div className="text-sm text-neutral-500">
                  Started: {new Date(game.startedOn).toLocaleString()}
                </div>
              )}
            </div>
            {isHost && (
              <>
                <hr className="-mx-4 border-neutral-300" />
                <Link
                  href={`/games/${game.id}/edit`}
                  className="block px-2 py-1.5 text-sm hover:bg-neutral-100"
                >
                  Edit game
                </Link>
              </>
            )}
            <hr className="-mx-4 border-neutral-300" />
            <div className="flex flex-col">
              <button
                onClick={() => router.push("/games")}
                className="block w-full px-2 py-1.5 text-left text-sm hover:bg-neutral-100"
              >
                Back to games
              </button>
              <Link
                href="/auth/logout"
                className="block px-2 py-1.5 text-sm hover:bg-neutral-100"
              >
                Sign out
              </Link>
            </div>
          </div>
        </Popover>
      </Cell>
    </div>
  )
}

export default GameBar
