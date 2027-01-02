# Rule interpretations

This document records potentially controversial rule interpretations made for this implementation of Republic of Rome. All interpretations are based on the Valley Games Living Rules v1.07B, which is probably the most comprehensive rule set that exists for Republic of Rome.

## Mortality phase

## Revenue phase

### State bankruptcy is deferred until after contributions (rules 1.06.52–1.06.53, 1.12.1)

State debits are applied before contributions so players can see the balance before deciding. If debits push the treasury negative, players still get a chance to contribute and rescue the state. Bankruptcy only triggers once redistribution and contributions are complete. This avoids surprising players with a game-ending bankruptcy before they've had a chance to act.

### HRAO may keep released rebel legions the state cannot currently afford (rules 1.06.53, 1.11.35)

1.11.35 says released legions "immediately return to the Senate" but references 1.06.53, the state debits section, which comes after redistribution in the printed order. The implementation has the HRAO decide immediately after the rebel releases legions, before redistribution. The state balance may go negative and the HRAO may keep more legions than the state can currently afford, since contributions during redistribution can cover the cost. This lets the HRAO optimistically keep legions that contributions can later pay for, rather than being forced to disband them prematurely.

## Forum phase

### A leader is matched with every active war in his series (rule 1.07.341)

"If, while an Inactive or Active War is in play, a matching Leader card is drawn, the Leader is immediately placed with the War" (1.07.341) describes the case where one war of the series is in play. It does not tie the leader to that card for the rest of the game.

The implementation reads a leader as matched with every active war in his series. Hannibal drawn while only the 1st Punic War is active is matched with the 1st; when the 2nd Punic War becomes active a turn later he is matched with both, and the 2nd Punic War's tax farmer roll (1.07.8) gains Hannibal's second roll from that turn on.

`EnemyLeader` records whether a leader is active. Leaders associated with a war series match every active war in that series; a leader associated with an individual war matches only that war.

### Destroying a concession clears its corrupt marker (rule 1.07.321)

The corrupt bar is printed on the concession card, so when the card is destroyed and moved to the Curia (1.07.321) the evidence goes with it. A senator who collected revenue on the mining concession and then lost it to a natural disaster in the same forum phase is not liable to a minor prosecution for it in the senate phase that follows.

This matches the treatment of a senator's death, where his concessions return to the forum and his corrupt markers are cleared (1.05.3).

### Enemy Leader Dies resolves after Putting Rome in Order (rule 1.07.21)

The event takes effect "at the end of the Forum Phase", which is also when the tax farmer rolls and leader aging rolls happen (1.07.8, 1.07.344). Resolving it first would stop a discarded Hannibal making his tax farmer roll; resolving it last lets the HRAO see which inactive leaders died of age before choosing.

The implementation resolves it last, after every step of Putting Rome in Order, in the same place Era Ends is checked.

### The largest war to sue for peace is measured by current Land plus Fleet Strength (rule 1.07.21)

Enemy Sues for Peace makes "the largest current Matching War" of the discarded leader sue for peace. The 1st Punic War has Land Strength 10 and Fleet Strength 10, and the 2nd Punic War has Land Strength 15, so the answer depends on which numbers are compared.

The implementation adds the war's current Land and Fleet Strength, since both are the war's Strength (1.07.33). So the 1st Punic War sues for peace ahead of the 2nd while its fleet is undefeated, but once Rome has won the naval battle its Fleet Strength is 0 and the 2nd Punic War is the larger.

### Evil omens reduce the extra chits drawn by more mob violence (rule 1.07.21)

Evil omens apply a -1 penalty to "EVERY die or dice roll except for Initiative and further rolls on the Events table" (1.07.21), and the only roll the rules go on to exempt by name is the one that picks a concession for a natural disaster.

The 1d6 that more mob violence adds to the unrest level is a die roll like any other, so the implementation subtracts 1 from it per evil omens card in play, down to a minimum of no extra chits. This does mean that evil omens make a riot less deadly.

### The State picks which fleets to return to Rhodes (rule 1.07.21)

When the Rhodian alliance ends, "8 fleets (or all Rome has, whichever is fewer) must be disbanded". The card does not say who chooses them.

The implementation chooses automatically: reserve fleets go first, and deployed fleets only when the reserve runs out. A campaign that loses fleets this way can fall short of its fleet support and be recalled at the end of the next senate phase. The same applies when the senate rejects the alliance.

Only the fleets Rhodes lent are disbanded. If the State was near the 25 fleet limit and Rhodes could lend fewer than 8, only that many go back.

The alternative would be a decision for the HRAO, as with Storm at Sea.

### Increased Rhodian involvement keeps the original war and can be rejected when it appears (rule 1.13.2)

The dark side of the card is "identical to the Rhodian Maritime Alliance except the State receives 12 free fleets", and 1.13.2 makes that 4 more rather than 12 more. Two questions remain.

The alliance still ends with the war it was tied to when the light side appeared. The implementation does not look again for the war requiring the most fleets when the card flips.

The senate may reject the alliance on the turn the card flips, since that is the turn the dark side appears. Rejecting it disbands every fleet Rhodes lent, up to 12.

## Population phase

## Senate phase

### Suspending a vote to send the Presiding Magistrate to war (rules 1.09.642, 1.09.151)

A player who wants another proposal heard before the Presiding Magistrate leaves may play a tribune "before or during his turn to vote", which suspends the vote "until after his proposal has been acted upon". The rules leave a few details open:

- A faction that has already voted can still play a tribune, but it only queues a proposal and does not suspend the vote. If the measure passes, the Senate closes and that proposal is lost.
- Once the vote is suspended, every tribune in the queue is heard before it resumes.
- Votes already cast stand when the vote resumes.
- "A Tribune may not be used to interrupt an already played Tribune" (1.09.151), so the vote cannot be suspended if a tribune raised the measure.
- A suspended measure that "automatically fails" was not voted down, so it does not count as defeated or as a unanimous defeat.

### Playing a tribune once the Senate is adjourned (rules 1.09.151, 1.09.6)

"A Tribune can also be played immediately after the Presiding Magistrate adjourns the Senate" (1.09.151), to keep it open "in order to introduce a single proposal" (1.09.6). The implementation makes three decisions here:

1. Every faction except the presiding magistrate's has to play a tribune or skip, even if it doesn't hold one. Otherwise the wait would reveal who does.
2. The presiding magistrate doesn't get the floor back. Once the tribune's motion has been dealt with the Senate is adjourned again, and every other faction is asked again.
3. The Senate is in session while a tribune keeps it open, so assassinations can be attempted, but not while the factions are deciding.

### Minimum force (rule 1.09.643)

When a presiding magistrate wants to propose deploying forces or recalling forces that results in a commander fighting a war below minimum force, their consent is required. This raises the question of what happens when a commander doesn't give consent due to minimum force concerns.

The implementation makes two decisions here:

1. The would-be proposal doesn't count as a rejected proposal because it was never actually put to the senate for a vote. This means the presiding magistrate can keep asking the same player for consent to the same proposal.
2. The presiding magistrate's requests are public so everyone will see who is responsible for slowing the game down.

### Assassinations during a special major prosecution (rule 1.09.74)

Nothing in the rules forbids an assassination attempt during a special major prosecution, so one is allowed. Alan Richbourg settled the two questions this raises in [a thread on BoardGameGeek](https://boardgamegeek.com/thread/3544272/would-you-allow-assassiation-during-special-major).

An attempt is carried out in one piece: the assassin card, the dice roll, the secret bodyguard and the death of the assassin or the victim all happen before a second "die swine" can take effect. No attempt can be announced while another is being resolved.

The prosecutions those attempts bring about do queue, and are held oldest first. A trial interrupted by an assassination picks up where it left off, and the proposal suspended by the first trial only returns to the floor once every trial has been resolved. The senate can therefore have three things outstanding at once: the trial on the floor punishing the first caught assassin, a trial queued behind it punishing the second, and the proposal the first trial suspended.

A faction still gets only one attempt per turn and can still only be targeted once per turn, so a faction leader is never tried twice, and the faction on trial cannot strike again to save him.

### An accused who dies has no trial (rule 1.09.74)

An assassinated faction leader is replaced by his heir, who did not order the killing the senate is trying his predecessor for. The implementation cancels a special major prosecution whose accused dies before the verdict, and moves on to the next trial or back to the suspended proposal.

### A trial outlives its presiding Censor (rule 1.09.74)

The rules name the Censor as presiding magistrate for a special major prosecution without saying what becomes of the trial if he is assassinated during it (1.09.7).

The implementation holds the trial regardless. The Censor only borrows the meeting for it, so his death passes the gavel to the HRAO the same way any presiding magistrate's would, and the senate reaches its verdict. The accused does not escape prosecution by killing the man holding the trial.

### A Censor outside Rome takes no part in a special major prosecution (rule 1.09.74)

The rules name the Censor as presiding magistrate for a special major prosecution, and as the only senator the mob can reach on a popular appeal with no prosecutor, without saying where he has to be. Everywhere else the senate only involves senators who are in Rome.

Only senators in Rome may be prosecuted, and a faction leader escapes the trial entirely by being away from Rome.

The implementation reads the Censor the same way. A Censor outside Rome neither takes over the meeting nor is exposed to the mob, so the current presiding magistrate runs the trial and the chit draw kills nobody.

### A returned governor's consent (rule 1.09.51)

A governor who returned to Rome or was recalled this turn may not be sent out again without his consent "unless there are no other eligible candidates in Rome". The implementation makes two decisions here.

Another returned governor does not count as an other eligible candidate, since he could not be sent out without consent either, and nor does a senator the senate has already rejected for that province. Once only returned governors remain, none of them needs to consent, so a province is not left vacant while a candidate is available (1.09.5).

An unaligned senator has no player to give his consent, so an unaligned returned governor cannot be nominated while another candidate remains. Land bill sponsors and prosecutors, who also have to consent, are drawn from aligned senators for the same reason.

### A governor may be recalled after the governor elections (rule 1.09.52)

The rules hold elections for open governorships immediately after prosecutions and before other business, and allow recalls to be voted on alongside them (1.09.5), but they do not say whether a recall can also be proposed once those elections are over.

The implementation allows a recall at either point. Reading it the other way would leave a governor impossible to recall on any turn with no vacant province, which is most turns.

### A vetoed proposal may not be proposed again in the same Senate Phase (rule 1.09.152)

A veto cancels the vote "even if it already had enough votes for passage" (1.09.152), so the proposal is never defeated. The rule only goes on to stop a vetoed slate of candidates being nominated again that turn, and a vetoed Accused being prosecuted again for the same reason.

The implementation extends this to every proposal, following rule 9.72 of the Avalon Hill rules, which forbids reintroducing a vetoed proposal in the same Senate Phase. A vetoed proposal is held to the same test as a defeated one (1.09.131): it may come back only with a significant change, and a Concession in it cannot be voted on again that turn (1.09.61). Otherwise the Presiding Magistrate could put a vetoed proposal straight back on the floor, and the veto would achieve nothing.

For example, if a proposal to deploy Fabius to the 1st Punic War with 10 Fleets is vetoed, that proposal may not be made again that Senate Phase. A proposal to send him with 9 or 11 Fleets may, and so may one that groups the same deployment with another measure.

A veto is not a defeat in any other way. The vote never finishes, so a vetoed proposal cannot be defeated unanimously and the Presiding Magistrate never loses Influence for it (1.09.144).

## Combat phase

### An enemy leader counts toward the minimum war strength of 0 (rule 1.07.21)

The Enemy's Ally Deserts event lowers a war's strength on an odd battle roll, and adds that "the minimum Strength it can be lowered to is 0". A leader increases the Land and Fleet Strength of his wars after any multiplier for matching wars (1.07.342), and the desertion lowers them at that same point, so the implementation treats a war and its leaders as one strength for the purpose of that floor.

The Gladiator Revolt has a Land Strength of 6 and fights at 11 while Spartacus is in play. Mercenaries deserting for 11 lower it to 0, not to 5.

The alternative reading would apply the floor to the printed strength alone and then add the leader back, leaving his value untouched by the desertion. Nothing in the rules singles the leader out here, unlike the Disaster and Standoff numbers, which 1.07.343 does keep separate.

### Capture in a revolt battle (rules 1.10.71, 1.11.37)

In a revolt battle the Mortality Chits "can affect either Commander" (1.11.37), and the last of two or more chits drawn in a Stalemate captures its senator instead of killing him (1.10.71). The capture rule does not exclude revolts, so a Senate commander captured this way is held by the revolt as he would be by any other War, and is killed if the revolt fails.

The Primary Rebel has no War to hold him, so when his chit is drawn he is killed rather than captured, and the revolt fails (1.11.372). The alternative would leave the Senate holding him for ransom while his army fights on without him, which the rules never describe.

### A rebel the Senate does not attack wins, even with a Senate force on the revolt (rules 1.11.36, 1.12.2)

1.11.36 says the Primary Rebel's coup succeeds "If the Senate fails to deploy an Army against him", while the Winning Condition in 1.12.2 is that "the Senate fails to attack his Army in a Combat Phase". The two part ways when a Senate force sits on the revolt with no commander to lead it, such as the surviving legions of a Senate commander killed or captured in an earlier battle, since only a commander fights a battle (1.10.1).

The implementation follows 1.12.2: the rebel wins at the end of any Combat Phase in which no land battle was fought against him. The alternative would treat that leaderless force as an army deployed against him and keep the revolt going for another turn.


## Revolution phase

### A Captive cannot join a revolt (rule 1.11.32)

Each other senator in the Primary Rebel's faction must declare his loyalty or join the revolt (1.11.32). The rule only mentions Captives when saying which Military ratings count, so it is unclear whether one may join.

The implementation treats a Captive as loyal. A Secondary Rebel leaves Rome to share the Primary Rebel's fate, and a Captive is not free to go anywhere until his ransom is paid.

### A rebel cannot be given a concession (rules 1.07.32, 1.11.33)

A player may assign a concession card to any of his senators during the Revolution Phase (1.07.32), and the rules do not exclude a senator already in revolt. But each rebel returns his concessions to the Forum, and forfeits all future Personal Revenue (1.11.33).

The implementation does not let a rebel take a concession. The alternative would let him keep one that earns him nothing out of the Senate's reach, or be paid by the State for arming the legions sent against him.

## Victory conditions

### A naval victory keeps the Rebel End Game going (rule 1.12.3)

The rebel attacks Active Wars "one at a time", and must "gain a Victory" in each battle before he attacks again (1.12.3). The rules do not say what happens to a war with a Naval Strength, which takes a naval battle and then a land battle to defeat.

The implementation counts a naval victory as a Victory. The war stays active without its Naval Strength, and the rebel may fight its land battle next or attack another war first. The alternative would force the land battle at once, which could lose the game for everyone when he has enough fleets to win at sea but not to support his legions on land.
