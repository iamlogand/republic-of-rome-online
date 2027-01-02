import { Fragment } from "react"

import Campaign from "@/classes/Campaign"
import EnemyLeader from "@/classes/EnemyLeader"
import Faction from "@/classes/Faction"
import PrivateGameState from "@/classes/PrivateGameState"
import Province from "@/classes/Province"
import PublicGameState from "@/classes/PublicGameState"
import Senator from "@/classes/Senator"
import War from "@/classes/War"
import SenatorDisplay from "@/components/SenatorDisplay"
import WarStrength from "@/components/WarStrength"
import Popover from "@/components/elements/Popover"
import { CONCESSION_INCOME } from "@/data/concessions"
import getDiceProbability from "@/helpers/dice"
import { forceListToString } from "@/helpers/forceLists"
import {
  pluralize,
  toFamilyAdjective,
  toSentenceCase,
  toTitleCase,
} from "@/helpers/text"
import { compareWars, getWarStrengthBreakdown } from "@/helpers/wars"

interface GameMainProps {
  publicGameState: PublicGameState
  privateGameState: PrivateGameState | undefined
}

const ConcessionList = ({ concessions }: { concessions: string[] }) => (
  <ul className="flex flex-col gap-1">
    {concessions.map((concession, index) => (
      <li
        key={index}
        className="flex flex-col rounded border border-neutral-400 px-3 py-2"
      >
        <span>{toTitleCase(concession)}</span>
        {CONCESSION_INCOME[concession] && (
          <span className="text-sm text-neutral-600">
            {CONCESSION_INCOME[concession]}
          </span>
        )}
      </li>
    ))}
  </ul>
)

const GameMain = ({ publicGameState, privateGameState }: GameMainProps) => {
  const game = publicGameState.game!

  const deceasedSenators = publicGameState.senators
    .filter((s) => !s.alive)
    .sort((a, b) => a.familyName.localeCompare(b.familyName))

  const unalignedSenators = publicGameState.senators
    .filter((s) => s.faction === null && s.alive)
    .sort((a, b) => a.familyName.localeCompare(b.familyName))

  const showConflictsSection =
    publicGameState.wars.length > 0 ||
    publicGameState.enemyLeaders.some((l) => !l.dead)

  // Destroyed concessions are left out of the count, being irrelevant until restored
  const concessionCount = (
    <span className="px-2 text-sm text-neutral-600">
      {pluralize(game.concessions.length, "unawarded Concession")}
    </span>
  )

  const concessionSections = [
    {
      heading: "Available",
      concessions: game.concessions.filter((c) =>
        game.availableConcessions.includes(c),
      ),
    },
    {
      heading: "Unavailable",
      concessions: game.concessions.filter(
        (c) => !game.availableConcessions.includes(c),
      ),
    },
    { heading: "Destroyed", concessions: game.destroyedConcessions },
  ].filter((section) => section.concessions.length > 0)

  return (
    <div className="flex flex-1 flex-col divide-y divide-neutral-300 overflow-y-auto py-6">
      {/* Factions */}
      <div className="flex flex-col gap-2 px-10 pb-6 pt-0">
        <div className="flex items-baseline justify-between">
          <h3 className="text-sm text-neutral-600">Factions</h3>
          <div className="flex items-baseline">
            {concessionSections.length > 0 ? (
              <Popover trigger={concessionCount}>
                <div className="flex w-max flex-col gap-2 rounded border border-neutral-300 bg-white p-4 shadow-lg">
                  {concessionSections.map((section, index) => (
                    <Fragment key={section.heading}>
                      {index > 0 && <hr className="-mx-4 border-neutral-300" />}
                      <div>{section.heading}</div>
                      <ConcessionList concessions={section.concessions} />
                    </Fragment>
                  ))}
                </div>
              </Popover>
            ) : (
              concessionCount
            )}
          </div>
        </div>
        <div className="grid grid-cols-[repeat(auto-fill,minmax(700px,1fr))] gap-4">
          {publicGameState.factions
            .sort((a, b) => a.position - b.position)
            .map((faction: Faction, index: number) => {
              const senators = publicGameState.senators
                .filter((s) => s.faction === faction.id && s.alive)
                .sort((a, b) => a.familyName.localeCompare(b.familyName))
              const myFaction = privateGameState?.faction?.id === faction.id
              const votes = senators
                .filter((s) => s.location == "Rome")
                .reduce((v, s) => v + s.votes, 0)
              return (
                <div
                  key={index}
                  className="relative rounded border border-neutral-400"
                >
                  {myFaction && (
                    <div className="absolute inset-y-[-1px] left-[-1px] w-1 bg-[#630330]" />
                  )}
                  <div className="py-0.5">
                    <div className="flex flex-wrap items-baseline gap-x-4 gap-y-2 py-2 pl-5 pr-6 text-[#630330]">
                      <h4 className="text-xl font-semibold">
                        {faction.displayName}
                      </h4>
                      <div>{faction.player.username}</div>
                      {faction.statusItems.map((status: string, i: number) => (
                        <div
                          key={i}
                          className="flex items-center rounded-full bg-neutral-200 px-2 py-0.5 text-center text-sm text-neutral-600"
                        >
                          <span>{toSentenceCase(status)}</span>
                        </div>
                      ))}
                      <div className="ml-auto flex items-baseline gap-x-4 text-neutral-600">
                        {votes > 0 && (
                          <div>
                            <span className="text-lg tabular-nums">
                              {votes}
                            </span>{" "}
                            <span className="text-sm">
                              Vote{votes !== 1 && "s"} in Rome
                            </span>
                          </div>
                        )}
                        <div>
                          <span className="text-lg tabular-nums">
                            {faction.cardCount}
                          </span>{" "}
                          <span className="text-sm">
                            card{faction.cardCount !== 1 && "s"}
                          </span>
                        </div>
                      </div>
                    </div>
                    <div className="divide-y divide-neutral-300 border-t border-neutral-300">
                      {senators.map((senator: Senator, i: number) => (
                        <SenatorDisplay
                          key={i}
                          senator={senator}
                          factionSenators={senators}
                        />
                      ))}
                    </div>
                  </div>
                </div>
              )
            })}
        </div>
      </div>

      {/* Unaligned senators + families that may return */}
      <div className="flex flex-col gap-2 px-10 py-6">
        <div className="flex items-baseline justify-between">
          <h3 className="text-sm text-neutral-600">Unaligned senators</h3>
          {deceasedSenators.length > 0 && (
            <Popover
              trigger={
                <span className="px-2 text-sm text-neutral-600">
                  {pluralize(deceasedSenators.length, "deceased senator")}
                </span>
              }
            >
              <div className="flex w-max flex-col gap-1 rounded border border-neutral-300 bg-white p-4 shadow-lg">
                <span>Families that may return to politics:</span>
                <ul className="flex flex-col gap-1">
                  {deceasedSenators.map((senator, index) => (
                    <li key={index} className="ml-6 list-disc">
                      {toFamilyAdjective(senator.familyName)} family
                    </li>
                  ))}
                </ul>
              </div>
            </Popover>
          )}
        </div>
        <div className="grid grid-cols-[repeat(auto-fill,minmax(700px,1fr))] gap-4">
          <div className="rounded border border-neutral-400">
            <div className="divide-y divide-neutral-300 py-0.5">
              {unalignedSenators.length > 0 ? (
                unalignedSenators.map((senator: Senator, index: number) => (
                  <SenatorDisplay key={index} senator={senator} />
                ))
              ) : (
                <div className="py-2 pl-3 pr-4 text-neutral-600 lg:pl-5 lg:pr-6">
                  There are no Unaligned senators right now
                </div>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Wars + enemy leaders */}
      {showConflictsSection && (
        <div className="flex flex-col gap-2 px-10 py-6">
          <div className="flex items-baseline justify-between">
            <h3 className="text-sm text-neutral-600">Wars</h3>
            {game.militaryCrisis && (
              <span className="pr-2 text-sm text-red-600">Military crisis</span>
            )}
          </div>
          <div className="grid grid-cols-[repeat(auto-fill,minmax(400px,1fr))] gap-4">
            {publicGameState.wars
              .slice()
              .sort(compareWars)
              .map((war: War) => {
                const landStrength = getWarStrengthBreakdown(
                  war,
                  "land",
                  publicGameState.wars,
                  publicGameState.enemyLeaders.filter((l) => !l.dead),
                )
                const navalStrength = getWarStrengthBreakdown(
                  war,
                  "naval",
                  publicGameState.wars,
                  publicGameState.enemyLeaders.filter((l) => !l.dead),
                )
                return (
                  <div
                    key={war.id}
                    className="flex flex-col gap-4 rounded border border-neutral-400 px-6 py-4"
                  >
                    <div className="flex w-full justify-between gap-4">
                      <div className="flex flex-col gap-2">
                        <h4 className="text-lg font-semibold">
                          {war.name}{" "}
                          <span className="text-base font-normal text-neutral-600">
                            in {war.location}
                          </span>
                        </h4>
                        <div className="flex flex-wrap gap-x-2 gap-y-2">
                          <div
                            className={`flex items-center rounded-full px-2 py-0.5 text-center text-sm ${
                              (war.status === "inactive" ||
                                war.status === "defeated") &&
                              "bg-neutral-200 text-neutral-600"
                            } ${war.status === "active" && "bg-red-100 text-red-600"} ${war.status === "imminent" && "bg-amber-200 text-amber-900"}`}
                          >
                            <span>{toSentenceCase(war.status)}</span>
                          </div>
                          {war.unprosecuted && (
                            <div className="flex items-center rounded-full bg-purple-100 px-2 py-0.5 text-center text-sm text-purple-600">
                              Unprosecuted
                            </div>
                          )}
                          {war.famine && (
                            <div className="flex items-center rounded-full bg-purple-100 px-2 py-0.5 text-center text-sm text-purple-600">
                              Famine severity +1
                            </div>
                          )}
                          {war.navalStrength > 0 && (
                            <div className="flex items-center rounded-full bg-neutral-200 px-2 py-0.5 text-center text-sm text-neutral-600">
                              Undefeated navy
                            </div>
                          )}
                          {war.rhodianAlliance && (
                            <div className="flex items-center rounded-full bg-neutral-200 px-2 py-0.5 text-center text-sm text-neutral-600">
                              Rhodian alliance
                            </div>
                          )}
                        </div>
                      </div>
                      <div>
                        <span className="text-sm/7 text-neutral-600">
                          Spoils
                        </span>{" "}
                        {war.spoils}T
                      </div>
                    </div>
                    {war.seriesName && <div>Series: {war.seriesName} Wars</div>}
                    <div className="grid grid-cols-2">
                      <div className="flex flex-col gap-1">
                        <div className="flex items-baseline gap-1">
                          <span className="text-sm text-neutral-600">
                            Land strength
                          </span>
                          <WarStrength
                            label="Land strength"
                            breakdown={landStrength}
                          />
                        </div>
                        {war.fleetSupport > 0 && (
                          <div>
                            <span className="text-sm text-neutral-600">
                              Fleet support
                            </span>{" "}
                            {war.fleetSupport}
                          </div>
                        )}
                        {war.navalStrength > 0 && (
                          <div className="flex items-baseline gap-1">
                            <span className="text-sm text-neutral-600">
                              Naval strength
                            </span>
                            <WarStrength
                              label="Naval strength"
                              breakdown={navalStrength}
                            />
                          </div>
                        )}
                      </div>
                      <div className="flex flex-col gap-1">
                        <div>
                          <span className="text-sm text-neutral-600">
                            Disaster chance
                          </span>{" "}
                          {Math.round(
                            war.disasterNumbers.reduce(
                              (t, n) =>
                                t + getDiceProbability(3, 0, { exacts: [n] }),
                              0,
                            ) * 100,
                          )}
                          %
                        </div>
                        <div>
                          <span className="text-sm text-neutral-600">
                            Standoff chance
                          </span>{" "}
                          {Math.round(
                            war.standoffNumbers.reduce(
                              (t, n) =>
                                t + getDiceProbability(3, 0, { exacts: [n] }),
                              0,
                            ) * 100,
                          )}
                          %
                        </div>
                      </div>
                    </div>
                  </div>
                )
              })}

            {/* Enemy leaders */}
            {publicGameState.enemyLeaders
              .filter((l) => !l.dead)
              .sort((a, b) => a.id - b.id)
              .map((leader: EnemyLeader, index: number) => (
                <div
                  key={`leader-${index}`}
                  className="flex gap-4 rounded border border-neutral-400 px-6 py-4"
                >
                  <div className="flex grow flex-col items-start justify-between gap-4">
                    <div className="flex flex-col gap-2">
                      <h4 className="text-lg font-semibold">{leader.name}</h4>
                      <div className="flex">
                        <div
                          className={`flex items-center rounded-full px-2 py-0.5 text-center text-sm ${
                            leader.active
                              ? "bg-red-100 text-red-600"
                              : "bg-neutral-200 text-neutral-600"
                          }`}
                        >
                          {leader.active ? "Active" : "Inactive"}
                        </div>
                      </div>
                    </div>
                    {leader.warName ? (
                      <div>War: {leader.warName}</div>
                    ) : leader.seriesName ? (
                      <div>Series: {leader.seriesName} Wars</div>
                    ) : null}
                  </div>
                  <div className="flex flex-col gap-1">
                    <div>
                      <span className="text-sm text-neutral-600">Strength</span>{" "}
                      {leader.strength}
                    </div>
                    <div>
                      <span className="text-sm text-neutral-600">
                        Disaster chance
                      </span>{" "}
                      {Math.round(
                        getDiceProbability(3, 0, {
                          exacts: [leader.disasterNumber],
                        }) * 100,
                      )}
                      %
                    </div>
                    <div>
                      <span className="text-sm text-neutral-600">
                        Standoff chance
                      </span>{" "}
                      {Math.round(
                        getDiceProbability(3, 0, {
                          exacts: [leader.standoffNumber],
                        }) * 100,
                      )}
                      %
                    </div>
                  </div>
                </div>
              ))}
          </div>
        </div>
      )}

      {/* Provinces */}
      {publicGameState.provinces.length > 0 && (
        <div className="flex flex-col gap-2 px-10 py-6">
          <h3 className="text-sm text-neutral-600">Provinces</h3>
          <div className="grid grid-cols-[repeat(auto-fill,minmax(400px,1fr))] gap-4">
            {publicGameState.provinces
              .sort((a, b) => a.name.localeCompare(b.name))
              .map((province: Province) => {
                const governor = publicGameState.senators.find(
                  (s) => s.id === province.governor,
                )
                return (
                  <div
                    key={province.id}
                    className="flex flex-col gap-2 rounded border border-neutral-400 px-6 py-4"
                  >
                    <h4 className="text-lg font-semibold">{province.name}</h4>
                    <div className="flex flex-wrap gap-x-2 gap-y-2">
                      <div
                        className={`flex items-center rounded-full px-2 py-0.5 text-center text-sm ${
                          province.developed
                            ? "bg-emerald-100 text-emerald-800"
                            : "bg-amber-100 text-amber-900"
                        }`}
                      >
                        {province.developed ? "Developed" : "Undeveloped"}
                      </div>
                      {province.frontier && (
                        <div className="flex items-center rounded-full bg-orange-100 px-2 py-0.5 text-center text-sm text-orange-800">
                          Frontier
                        </div>
                      )}
                      <div className="flex items-center rounded-full bg-neutral-100 px-2 py-0.5 text-center text-sm text-neutral-700">
                        {governor
                          ? `Governed by ${toSentenceCase(governor.displayName)}, ${province.term} ${province.term === 1 ? "turn" : "turns"} remaining`
                          : "Vacant"}
                      </div>
                    </div>
                  </div>
                )
              })}
          </div>
        </div>
      )}

      {/* Campaigns */}
      {publicGameState.campaigns.some((c) => !c.dissolved) && (
        <div className="flex flex-col gap-2 px-10 py-6">
          <h3 className="text-sm text-neutral-600">Campaigns</h3>
          <div className="grid grid-cols-[repeat(auto-fill,minmax(400px,1fr))] gap-4">
            {publicGameState.campaigns
              .filter((c) => !c.dissolved)
              .sort((a, b) => a.id - b.id)
              .map((campaign: Campaign, index: number) => {
                const war = publicGameState.wars.find(
                  (w) => w.id === campaign.war,
                )
                const commander = publicGameState.senators.find(
                  (s) => s.id === campaign.commander,
                )
                const masterOfHorse =
                  campaign.masterOfHorse !== null
                    ? publicGameState.senators.find(
                        (s) => s.id === campaign.masterOfHorse,
                      )
                    : null
                const legions = publicGameState.legions
                  .filter((l) => l.campaign === campaign.id && !l.destroyed)
                  .sort((a, b) => a.number - b.number)
                const fleets = publicGameState.fleets
                  .filter((f) => f.campaign === campaign.id && !f.destroyed)
                  .sort((a, b) => a.number - b.number)

                let recallReason = ""
                if (war && !commander?.rebel) {
                  if (!commander) {
                    recallReason = "lack of a commander"
                  } else if (war.navalStrength === 0) {
                    if (legions.length === 0) {
                      recallReason = "lack of Legions"
                    } else if (fleets.length < war.fleetSupport) {
                      recallReason = "insufficient Fleet support"
                    }
                  } else if (fleets.length === 0) {
                    recallReason = "lack of Fleets"
                  }
                }

                let campaignStatus =
                  "Awaiting the Revolution Phase to lay down command"
                if (commander?.rebel) {
                  campaignStatus = "Marching on Rome"
                } else if (war) {
                  campaignStatus = `Preparing for a ${
                    war.navalStrength === 0 ? "land" : "naval"
                  } battle`
                }

                return (
                  <div
                    key={index}
                    className="flex flex-col gap-4 rounded border border-neutral-400 px-6 py-4"
                  >
                    <div className="flex w-full items-baseline justify-between gap-4">
                      <h4 className="text-lg font-semibold">
                        {toSentenceCase(campaign.displayName)}{" "}
                        <span className="text-base font-normal text-neutral-600">
                          in {war ? war.location : commander?.location}
                        </span>
                      </h4>
                      <div className="text-nowrap">
                        {war ? war.name : "Victorious"}
                      </div>
                    </div>
                    <div className="flex flex-col gap-1">
                      {masterOfHorse && (
                        <p className="text-sm">
                          Master of Horse: {masterOfHorse.displayName}
                        </p>
                      )}
                      <p>
                        {commander && (
                          <span>
                            The general{" "}
                            {masterOfHorse ? (
                              <span>
                                and his Master of Horse{" "}
                                {masterOfHorse.displayName} command{" "}
                              </span>
                            ) : (
                              <span>commands </span>
                            )}
                          </span>
                        )}
                        {legions.length > 0 && (
                          <span>
                            {pluralize(legions.length, "Legion")}
                            <> ({forceListToString(legions)})</>
                          </span>
                        )}
                        {fleets.length > 0 && legions.length > 0 && (
                          <span> and </span>
                        )}
                        {fleets.length > 0 && (
                          <span>
                            {pluralize(fleets.length, "Fleet")}
                            <> ({forceListToString(fleets)})</>
                          </span>
                        )}
                        {legions.length === 0 && fleets.length === 0 && (
                          <span>only a few loyal men</span>
                        )}
                      </p>
                      {recallReason ? (
                        <p className="text-sm text-red-600">
                          Will be automatically recalled due to {recallReason}
                        </p>
                      ) : (
                        <p className="text-sm text-neutral-600">
                          {campaignStatus}
                        </p>
                      )}
                    </div>
                  </div>
                )
              })}
          </div>
        </div>
      )}
    </div>
  )
}

export default GameMain
