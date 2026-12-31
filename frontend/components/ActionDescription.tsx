import { ContextField } from "@/classes/AvailableAction"
import Accordion from "@/components/elements/Accordion"
import { pluralize } from "@/helpers/text"

const factionLeaderDescription = (
  <p>Your Faction Leader will be immune from persuasion attempts.</p>
)

interface ActionDescriptionProps {
  actionName: string
  context: ContextField
}

const ActionDescription = ({ actionName, context }: ActionDescriptionProps) => {
  if (actionName === "Appoint Dictator") {
    return (
      <p>
        When Rome faces a military crisis, Consuls may appoint a Dictator, who
        takes over as HRAO and Presiding Magistrate. The Dictator must appoint a
        Master of Horse, and together they may be deployed to a single war.
      </p>
    )
  }
  if (actionName === "Attract Knight") {
    return (
      <p>
        A senator may attempt to attract a Knight. Each Knight a senator
        controls increases their personal revenue and votes by +1.
      </p>
    )
  }
  if (actionName === "Change Faction Leader") {
    return factionLeaderDescription
  }
  if (actionName === "Contribute") {
    return (
      <>
        <p>
          Senators may contribute Talents to the State Treasury, which increases
          their Influence.
        </p>
        <div className="text-sm">
          <p>10 Talents = +1 Influence</p>
          <p>25 Talents = +3 Influence</p>
          <p>50 Talents = +7 Influence</p>
        </div>
      </>
    )
  }
  if (actionName === "Declare revolt") {
    return (
      <p>
        Your commander keeps his Legions and marches on Rome. His Fleets return
        to the reserve.
      </p>
    )
  }
  if (actionName === "Lay down command") {
    return (
      <p>
        Your commander returns to Rome and his forces to the reserve, giving up
        the chance to revolt this turn.
      </p>
    )
  }
  if (actionName === "Disband released Legions") {
    return (
      <p>
        A Rebel could not afford to maintain all his Legions, and they have
        returned to the reserve. As HRAO, select which Legions to disband. Any
        Legions you do not disband will be maintained by the State at 2T each.
      </p>
    )
  }
  if (actionName === "Nominate Censor") {
    return (
      <p>
        The Censor oversees prosecutions of Corrupt senators. Candidates must be
        Prior Consuls. The current Censor is eligible for re-election.
      </p>
    )
  }
  if (actionName === "Nominate Consul for Life") {
    return (
      <p>
        Any Aligned senator in Rome with at least 21 Influence may be nominated
        Consul for Life, even one already holding an office. The nominee adds
        his Influence to his own vote. This can be proposed only once per turn
        and cannot be vetoed. Once elected, he cannot be assassinated, and his
        faction wins the game if he is still alive at the end of a revolution
        phase.
      </p>
    )
  }
  if (actionName === "Nominate consuls") {
    return (
      <p>
        Nominate two Consuls for election. If the proposal passes, one will
        serve as Rome Consul and the other Field Consul.
      </p>
    )
  }
  if (actionName === "Pay for initiative") {
    return <p>Select a senator to pay {context.talents}T for the initiative.</p>
  }
  if (actionName === "Pay ransom") {
    return (
      <>
        <p>
          Bring a Captive senator home to Rome. The ransom is paid from his own
          treasury and your Faction Treasury, and he is killed if his war is
          defeated first.
        </p>
        <p className="text-sm">
          The ransom is 10T or 2T per point of his Influence, whichever is
          greater.
        </p>
      </>
    )
  }
  if (actionName === "Place bid") {
    return (
      <p>
        If you win, one of your senators must pay the bid after the auction.
      </p>
    )
  }
  if (actionName === "Play Influence Peddling") {
    return <p>Steal a random unplayed card from a rival faction&apos;s hand.</p>
  }
  if (actionName === "Pressure Knight") {
    return (
      <p>
        Instead of attempting to attract a Knight, you may pressure your
        senators&apos; Knights. Each pressured Knight adds Talents to its
        controlling senator&apos;s Personal Treasury, then is removed and no
        longer provides personal revenue or votes.
      </p>
    )
  }
  if (actionName === "Propose disbanding forces") {
    return (
      <p>
        Disbanding a Legion or Fleet saves the State 2T per turn in maintenance.
        You may only disband reserve forces, and cannot disband forces raised
        this turn.
      </p>
    )
  }
  if (actionName === "Propose major prosecution") {
    return (
      <p>
        If convicted, the accused will be executed and the Prosecutor will gain
        Influence.
      </p>
    )
  }
  if (actionName === "Propose minor prosecution") {
    return (
      <p>
        If convicted, the accused will lose Popularity, Influence, Concessions
        and Prior Consul status, and the Prosecutor will gain Influence.
      </p>
    )
  }
  if (actionName === "Propose passing land bill") {
    return (
      <>
        <p>
          Land Bills reduce Unrest and increase the Popularity of the Sponsor
          and Co-sponsor, at a cost to the State Treasury.
        </p>
        <Accordion
          items={[
            {
              label: (
                <div className="flex items-baseline gap-2">
                  <span className="font-semibold">Type I</span>
                  <span className="text-sm">(−1 Unrest)</span>
                </div>
              ),
              content: (
                <ul className="ml-10 list-disc text-sm">
                  <li>Costs 20T once</li>
                  <li>Sponsor gains 2 Popularity</li>
                  <li>Co-sponsor gains 1 Popularity</li>
                  <li>Allowed up to 1 bill of this type</li>
                </ul>
              ),
            },
            {
              label: (
                <div className="flex items-baseline gap-2">
                  <span className="font-semibold">Type II</span>
                  <span className="text-sm">(−2 Unrest)</span>
                </div>
              ),
              content: (
                <ul className="ml-10 list-disc text-sm">
                  <li>Costs 5T/turn</li>
                  <li>Sponsor gains 2 Popularity</li>
                  <li>Co-sponsor gains 1 Popularity</li>
                  <li>Allowed up to 2 bills of this type</li>
                </ul>
              ),
            },
            {
              label: (
                <div className="flex items-baseline gap-2">
                  <span className="font-semibold">Type III</span>
                  <span className="text-sm">(−3 Unrest)</span>
                </div>
              ),
              content: (
                <ul className="ml-10 list-disc text-sm">
                  <li>Costs 10T/turn</li>
                  <li>Sponsor gains 4 Popularity</li>
                  <li>Co-sponsor gains 2 Popularity</li>
                  <li>Allowed up to 3 bills of this type</li>
                </ul>
              ),
            },
          ]}
        />
      </>
    )
  }
  if (actionName === "Propose raising forces") {
    return (
      <p>
        Raising a Legion or Fleet costs the State {context.cost_per_unit}T
        {context.manpower_shortage === "True"
          ? ", increased from 10T due to a Manpower Shortage"
          : ""}
        , with a maintenance cost of 2T per turn.
      </p>
    )
  }
  if (actionName === "Propose repealing land bill") {
    return (
      <>
        <p>
          Repealing a Land Bill removes its treasury cost but raises Unrest and
          reduces the Popularity of the Sponsor and senators who vote for it.
          Only one repeal may be attempted per turn.
        </p>
        <Accordion
          items={[
            {
              label: (
                <div className="flex items-baseline gap-2">
                  <span className="font-semibold">Type II repeal</span>
                  <span className="text-sm">(+2 Unrest)</span>
                </div>
              ),
              content: (
                <ul className="ml-10 list-disc text-sm">
                  <li>Saves 5T/turn</li>
                  <li>Sponsor loses 2 Popularity</li>
                  <li>Senators who vote yea lose 1 Popularity</li>
                </ul>
              ),
            },
            {
              label: (
                <div className="flex items-baseline gap-2">
                  <span className="font-semibold">Type III repeal</span>
                  <span className="text-sm">(+3 Unrest)</span>
                </div>
              ),
              content: (
                <ul className="ml-10 list-disc text-sm">
                  <li>Saves 10T/turn</li>
                  <li>Sponsor loses 4 Popularity</li>
                  <li>Senators who vote yea lose 2 Popularity</li>
                </ul>
              ),
            },
          ]}
        />
      </>
    )
  }
  if (actionName === "Release Rebel Legions") {
    return (
      <p>
        You cannot afford to maintain all your forces. Select{" "}
        {context.legions_to_release === 1
          ? "1 legion"
          : `${context.legions_to_release} Legions`}{" "}
        to release back to the reserve forces.
      </p>
    )
  }
  if (actionName === "Resolve New Alliance") {
    return context.another ? (
      <p>
        The State collects all spoils of the chosen war and the war is defeated.
      </p>
    ) : (
      <p>
        The State collects half the spoils of the chosen war, rounded down, and
        the war may return during any of the next six initiatives.
      </p>
    )
  }
  if (actionName === "Resolve Storm at Sea") {
    return (
      <p>
        Select exactly {pluralize(Number(context.fleet_losses), "Roman Fleet")}{" "}
        to eliminate.
      </p>
    )
  }
  if (actionName === "Select Faction Leader") {
    return factionLeaderDescription
  }
  if (actionName === "Select senator") {
    return (
      <p>
        Rome needs 8 Aligned senators. With fewer than that, the faction with
        the fewest senators gains one, and no senator is waiting to be promoted,
        so you may choose any Unaligned senator to join your faction.
      </p>
    )
  }
  if (actionName === "Sponsor games") {
    return (
      <>
        <p>
          Senators may spend Talents to sponsor games. These games lower
          Rome&apos;s Unrest and increase the sponsor&apos;s Popularity.
        </p>
        <div className="flex flex-col gap-2 text-sm">
          <div>
            <p className="mt-1 font-semibold">Slice and Dice</p>
            <p>Costs 7 Talents, -1 Unrest, +1 Popularity</p>
          </div>
          <div>
            <p className="mt-1 font-semibold">Blood Fest </p>
            <p>Costs 13 Talents, -2 Unrest, +2 Popularity</p>
          </div>
          <div>
            <p className="mt-1 font-semibold">Gladiator Gala </p>
            <p>Costs 18 Talents, -3 Unrest, +3 Popularity</p>
          </div>
        </div>
      </>
    )
  }
  if (actionName === "Sway the Legions") {
    return (
      <>
        <p>
          Before deciding whether to revolt, your commander may sway his
          Legions. Each Legion has a {context.chance}% chance of following him;
          those that refuse return to the reserve. A Talent spent on a Legion
          raises that to {context.chance_bribed}%, and only one Talent may be
          spent on each.
        </p>
        <p className="text-sm">
          Veteran Legions already owing allegiance to him follow without
          question.
        </p>
        {context.talents !== undefined && (
          <p className="text-sm text-neutral-600">
            {context.talents}T available to spend.
          </p>
        )}
      </>
    )
  }
  if (actionName === "Transfer Talents") {
    return <p>Send Talents to a senator in another faction.</p>
  }
  if (actionName === "Select enemy leader to die") {
    return context.sues_for_peace ? (
      <p>
        The chosen leader dies, and the largest active war in his series sues
        for peace. The State receives half its spoils of war.
      </p>
    ) : (
      <p>The chosen leader dies.</p>
    )
  }
  return null
}

export default ActionDescription
