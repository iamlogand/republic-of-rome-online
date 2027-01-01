import Senator from "@/classes/Senator"
import Popover from "@/components/elements/Popover"
import { CONCESSION_INCOME } from "@/data/concessions"
import { STATESMAN_ABILITIES, STATESMAN_OPPONENTS } from "@/data/statesmen"
import { formatSigned } from "@/helpers/numbers"
import {
  formatList,
  toFamilyAdjective,
  toSentenceCase,
  toTitleCase,
} from "@/helpers/text"

interface SenatorDisplayProps {
  senator: Senator
  factionSenators?: Senator[]
}

const majorOffices = [
  "Dictator",
  "Rome Consul",
  "Field Consul",
  "Censor",
  "Master of Horse",
]

const SenatorDisplay = ({
  senator,
  factionSenators = [],
}: SenatorDisplayProps) => {
  const opponents = STATESMAN_OPPONENTS[senator.code]
  const opponentsInFaction = factionSenators
    .map((s) => opponents?.[s.code])
    .filter(Boolean)

  return (
    <div>
      <div className="flex flex-col gap-x-4 gap-y-2 py-2 pl-3 pr-4 lg:pl-5 lg:pr-6">
        <div className="flex items-baseline justify-between gap-4">
          <div className="flex flex-wrap gap-x-4">
            <span>
              <h5 className="font-semibold">{senator.displayName}</h5>
            </span>
            {senator.titles.length > 0 && (
              <>
                {senator.titles.map((title: string, index: number) => (
                  <div
                    key={index}
                    className={
                      majorOffices.includes(title)
                        ? "underline underline-offset-2"
                        : ""
                    }
                  >
                    {toSentenceCase(title)}
                  </div>
                ))}
              </>
            )}
            {senator.concessions.length > 0 && (
              <>
                {senator.concessions.map(
                  (concession: string, index: number) => {
                    const income = CONCESSION_INCOME[concession]

                    return (
                      <div key={index} className="flex items-center gap-1">
                        {income ? (
                          <Popover
                            trigger={
                              <span className="text-yellow-900">
                                {toTitleCase(concession)}
                              </span>
                            }
                          >
                            <div className="w-max rounded border border-neutral-300 bg-white p-4 shadow-lg">
                              <span>{income}</span>
                            </div>
                          </Popover>
                        ) : (
                          <span className="text-yellow-900">
                            {toTitleCase(concession)}
                          </span>
                        )}
                        {senator.corruptConcessions.includes(concession) && (
                          <span className="flex text-sm text-red-600">
                            (Corrupt)
                          </span>
                        )}
                      </div>
                    )
                  },
                )}
              </>
            )}
            {senator.rebel && (
              <div className="flex items-center rounded-full bg-red-100 px-2 py-0.5 text-center text-sm text-red-600">
                Rebel
              </div>
            )}
            {senator.captor !== null && (
              <div className="flex items-center rounded-full bg-orange-100 px-2 py-0.5 text-center text-sm text-orange-800">
                Captive, ransom {senator.ransom}T
              </div>
            )}
            {senator.statusItems.includes("major corrupt") && (
              <div className="flex items-center rounded-full bg-red-100 px-2 py-0.5 text-center text-sm text-red-600">
                Major Corrupt
              </div>
            )}
            {senator.statusItems.filter((s) => s !== "major corrupt").length >
              0 && (
              <>
                {senator.statusItems
                  .filter((s) => s !== "major corrupt")
                  .map((status: string, index: number) => (
                    <div
                      key={index}
                      className="flex items-center rounded-full bg-neutral-200 px-2 py-0.5 text-center text-sm text-neutral-600"
                    >
                      <span>{toSentenceCase(status)}</span>
                    </div>
                  ))}
              </>
            )}
          </div>
          {senator.location !== "Rome" && <div>In {senator.location}</div>}
        </div>
        {senator.statesmanName && (
          <div className="flex flex-wrap gap-x-4 text-sm">
            {STATESMAN_ABILITIES[senator.code] && (
              <span>{STATESMAN_ABILITIES[senator.code]}</span>
            )}
            {opponentsInFaction.length > 0 ? (
              <span className="text-red-600">
                Loyalty 0 while in a faction with{" "}
                {formatList(opponentsInFaction)}
              </span>
            ) : (
              opponents && (
                <span>Opposes {formatList(Object.values(opponents))}</span>
              )
            )}
            {senator.family && (
              <span className="text-neutral-600">
                Part of the {toFamilyAdjective(senator.familyName)} family
              </span>
            )}
          </div>
        )}
        <div className="flex flex-wrap gap-x-4 gap-y-2 text-neutral-600">
          <div>
            <span className="text-sm">Military</span>{" "}
            <span className="inline-block w-3 tabular-nums">
              {senator.military}
            </span>
          </div>
          <div>
            <span className="text-sm">Oratory</span>{" "}
            <span className="inline-block w-3 tabular-nums">
              {senator.oratory}
            </span>
          </div>
          <div>
            <span className="text-sm">Loyalty</span>{" "}
            <span className="inline-block w-5 tabular-nums">
              {senator.loyalty}
            </span>
          </div>
          <div>
            <span className="text-sm">Influence</span>{" "}
            <span className="inline-block w-5 tabular-nums">
              {senator.influence}
            </span>
          </div>
          <div>
            <span className="text-sm">Popularity</span>{" "}
            <span className="inline-block w-5 tabular-nums">
              {formatSigned(senator.popularity)}
            </span>
          </div>
          <div>
            <span className="text-sm">Knights</span>{" "}
            <span className="inline-block w-3 tabular-nums">
              {senator.knights}
            </span>
          </div>
          <div>
            <span className="text-sm">Votes</span>{" "}
            <span className="inline-block w-3 tabular-nums">
              {senator.votes}
            </span>
          </div>
          <div className="w-7 tabular-nums" dir="rtl">
            {senator.talents}T
          </div>
        </div>
      </div>
    </div>
  )
}

export default SenatorDisplay
