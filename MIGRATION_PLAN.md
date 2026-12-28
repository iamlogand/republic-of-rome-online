# Motion State Migration Plan

The Motion model already has `senator_roles`, `senator_votes`, `faction_voting_states` JSONFields and methods like `faction_vote_yea()`, `faction_vote_nay()`, `faction_abstain()`, `faction_advanced_vote()`, `call_faction_to_vote()`, `add_senator_role()`, `has_senator_role()`. What's missing is the read helpers and all the production call site updates.

---

## 1. Add read methods to Motion model

**File:** `backend/rorapp/models/motion.py`

Add after `clear_senator_roles`:

```python
def get_senator_id_with_role(self, role: SenatorRole) -> Optional[int]:
    for senator_id_str, roles in self.senator_roles.items():
        if role.value in roles:
            return int(senator_id_str)
    return None

def is_faction_done_voting(self, faction_id: int) -> bool:
    state = self.faction_voting_states.get(str(faction_id), {})
    return state.get("done", False)

def is_faction_called_to_vote(self, faction_id: int) -> bool:
    state = self.faction_voting_states.get(str(faction_id), {})
    return state.get("called_to_vote", False)

def any_faction_called_to_vote(self) -> bool:
    return any(
        state.get("called_to_vote", False)
        for state in self.faction_voting_states.values()
    )
```

---

## 2. Add hot helpers to `active_motion.py`

**File:** `backend/rorapp/helpers/hot/active_motion.py`

Add these functions (they operate on the in-memory snapshot's motion list):

```python
from rorapp.models.senator import Senator  # add to existing imports

def faction_is_done_voting(motions: List[Motion], faction_id: int) -> bool:
    motion = get_voting_motion(motions)
    return motion is not None and motion.is_faction_done_voting(faction_id)

def all_factions_done_voting(motions: List[Motion], factions) -> bool:
    motion = get_voting_motion(motions)
    if not motion:
        return False
    return all(motion.is_faction_done_voting(f.id) for f in factions)

def any_faction_called_to_vote(motions: List[Motion]) -> bool:
    motion = get_voting_motion(motions)
    return motion is not None and motion.any_faction_called_to_vote()

def faction_is_called_to_vote(motions: List[Motion], faction_id: int) -> bool:
    motion = get_voting_motion(motions)
    return motion is not None and motion.is_faction_called_to_vote(faction_id)

def get_senator_with_role(
    senators: List[Senator], motions: List[Motion], role: Motion.SenatorRole
) -> Optional[Senator]:
    motion = get_voting_motion(motions)
    if not motion:
        return None
    senator_id = motion.get_senator_id_with_role(role)
    if senator_id is None:
        return None
    return next((s for s in senators if s.id == senator_id), None)

def senator_has_role_in_voting_motion(
    motions: List[Motion], senator_id: int, role: Motion.SenatorRole
) -> bool:
    motion = get_voting_motion(motions)
    return motion is not None and motion.has_senator_role(senator_id, role)

def senator_is_named_in_active_motion(motions: List[Motion], senator_id: int) -> bool:
    """Check BUILDING or VOTING motions for NAMED_IN_PROPOSAL role."""
    for m in motions:
        if m.status in (Motion.Status.BUILDING, Motion.Status.VOTING):
            if m.has_senator_role(senator_id, Motion.SenatorRole.NAMED_IN_PROPOSAL):
                return True
    return False

def senator_voted_nay(motions: List[Motion], senator_id: int) -> bool:
    motion = get_voting_motion(motions)
    if not motion:
        return False
    vote = motion.senator_votes.get(str(senator_id), {})
    return vote.get("choice") == "nay"
```

---

## 3. Update `consul_for_life` helpers

**File:** `backend/rorapp/helpers/hot/consul_for_life.py`

### 3a. `consul_for_life_vote_bonus` (line 36)

Currently reads `senator.has_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)`. Change signature to accept `motion` and check `motion.has_senator_role()` instead:

```python
def consul_for_life_vote_bonus(
    senator: Senator, is_consul_for_life_vote: bool, motion: Optional["Motion"] = None
) -> int:
    if (
        is_consul_for_life_vote
        and motion is not None
        and motion.has_senator_role(senator.id, Motion.SenatorRole.NAMED_IN_PROPOSAL)
    ):
        return senator.influence
    return 0
```

Add `from rorapp.models.motion import Motion` import (or TYPE_CHECKING import to avoid circular).

### 3b. `consul_for_life_vote_bonus_message` (line 47)

Same signature change -- pass `motion` through so the internal call to `consul_for_life_vote_bonus` can use it:

```python
def consul_for_life_vote_bonus_message(
    voting_senators: Iterable[Senator], is_consul_for_life_vote: bool, motion: Optional["Motion"] = None
) -> str:
```

Update the internal call on line 57 to pass `motion`.

### 3c. Update all call sites for `consul_for_life_vote_bonus`

These files call `consul_for_life_vote_bonus` or `consul_for_life_vote_bonus_message` and need `motion` passed:

- `backend/rorapp/actions/advanced_vote.py` -- lines 177, 234, 282
- `backend/rorapp/actions/helpers/cold/senate_voting.py` -- lines 72, 86, 98
- `backend/rorapp/serializers/helpers/cold/game_properties.py` -- line 29

---

## 4. Update `senate_voting.py` helper

**File:** `backend/rorapp/actions/helpers/cold/senate_voting.py`

- Remove `"status_item"` keys from `_LAND_BILL_VOTE_CONFIG` (lines 17, 24). These referenced `Senator.StatusItem.VOTED_YEA` and `VOTED_NAY`.
- Remove `senator.add_status_item(config["status_item"])` on line 71.
- Remove `"status_items"` from the `bulk_update` fields list on line 78. Keep `["popularity"]` when `land_bill_pop is not None`, otherwise the bulk_update can be skipped entirely.
- Update `consul_for_life_vote_bonus` calls (lines 72, 86) to pass `motion`.
- Update `consul_for_life_vote_bonus_message` call (line 98) to pass `motion`.

---

## 5. Update voting actions

### 5a. `backend/rorapp/actions/vote_yea.py`

- **is_allowed**: Replace `faction.has_status_item(FactionStatusItem.CALLED_TO_VOTE)` with `faction_is_called_to_vote(game_state.motions, faction.id)`
- **is_allowed**: Replace `faction.has_status_item(FactionStatusItem.DONE)` with `faction_is_done_voting(game_state.motions, faction.id)`
- **execute**: Remove `faction.remove_status_item(FactionStatusItem.CALLED_TO_VOTE)` + `faction.add_status_item(FactionStatusItem.DONE)` + `faction.save()`. The vote recording is now done by `motion.faction_vote_yea(faction_id, senator_vote_counts)` + `motion.save(update_fields=["senator_votes", "faction_voting_states"])`.
- Remove `FactionStatusItem` import if no longer used.
- Import the new hot helpers.

### 5b. `backend/rorapp/actions/vote_nay.py`

Same pattern as vote_yea but uses `motion.faction_vote_nay()`.

### 5c. `backend/rorapp/actions/abstain.py`

- Same CALLED_TO_VOTE/DONE read pattern as above.
- **execute**: Remove `senator.add_status_item(Senator.StatusItem.ABSTAINED)` write (line 119). Remove `faction.remove_status_item(FactionStatusItem.CALLED_TO_VOTE)` + `faction.add_status_item(FactionStatusItem.DONE)` + `faction.save()`. Uses `motion.faction_abstain()`.

### 5d. `backend/rorapp/actions/advanced_vote.py`

- **is_allowed**: Same CALLED_TO_VOTE/DONE reads as above.
- **execute**: Remove all `senator.add_status_item(VOTED_YEA/VOTED_NAY/ABSTAINED)` writes (lines 184, 189, 194). Remove `"status_items"` from senator `bulk_update` fields (keep `["talents"]`). Remove `faction.remove_status_item(FactionStatusItem.CALLED_TO_VOTE)` + `faction.add_status_item(FactionStatusItem.DONE)` + `faction.save()`.
- Uses `motion.faction_advanced_vote()`.
- Update `consul_for_life_vote_bonus` calls to pass `motion` parameter (see section 3c).

### 5e. `backend/rorapp/actions/vote_call_faction.py`

- **is_allowed**: Replace `any(f.has_status_item(CALLED_TO_VOTE) for f in ...)` with `any_faction_called_to_vote(game_state.motions)`. Replace DONE read with `faction_is_done_voting()`.
- **execute**: Replace `selected_faction.add_status_item(FactionStatusItem.CALLED_TO_VOTE)` + `selected_faction.save()` with `motion.call_faction_to_vote(target_faction_id)` + `motion.save(update_fields=["faction_voting_states"])`.

### 5f. `backend/rorapp/actions/veto_with_tribune.py`

- Replace DONE read with `faction_is_done_voting()`.
- Keep `FactionStatusItem.PROPOSED_VIA_TRIBUNE` usage (non-voting).

---

## 6. Update `call_popular_appeal.py`

**File:** `backend/rorapp/actions/call_popular_appeal.py`

- **is_allowed**: Replace `faction.has_status_item(FactionStatusItem.CALLED_TO_VOTE)` with `faction_is_called_to_vote(game_state.motions, faction.id)`. Replace `s.has_status_item(Senator.StatusItem.ACCUSED)` with `motion.has_senator_role(s.id, Motion.SenatorRole.ACCUSED)`. Replace `s.has_status_item(Senator.StatusItem.APPEALED_TO_PEOPLE)` with `motion.has_senator_role(s.id, Motion.SenatorRole.APPEALED_TO_PEOPLE)`.
- **execute**: Replace senator status item lookups for ACCUSED/PROSECUTOR (lines 89-94) with `motion.get_senator_id_with_role(Motion.SenatorRole.ACCUSED)` / `.PROSECUTOR` then `Senator.objects.get(id=...)`.
- **execute (ACCUSED_KILLED/ACCUSED_FREED branches)**: Remove the `FactionStatusItem.DONE` bulk writes entirely (lines 131-135, 166-170) -- they're not needed because `finish_prosecution` handles the state transition and the motion status is already set to ACCUSED_KILLED/ACCUSED_FREED which prevents re-entry.
- **execute (vote modifier branch)**: Replace `accused.add_status_item(Senator.StatusItem.APPEALED_TO_PEOPLE)` + `accused.save()` (lines 201-202) with `motion.add_senator_role(accused.id, Motion.SenatorRole.APPEALED_TO_PEOPLE)` + `motion.save(update_fields=["senator_roles"])`.

---

## 7. Migrate WRITE sites for senator status items

These files WRITE senator status items that are being moved to the Motion model. The writes need to be removed since the Motion role is already being set (or needs to be set) in the same code path.

### 7a. `backend/rorapp/engine/motion_submission.py` (lines 86-91)

Currently writes `NAMED_IN_PROPOSAL` to both senators AND `motion.senator_roles` (lines 94-98). Remove the senator status item writes:
- Remove `senator.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)` (line 88)
- Remove the `Senator.objects.bulk_update(...)` for status_items (lines 89-91)
- Keep the `motion.add_senator_role()` block (lines 94-98) -- that's the new canonical location.

### 7b. `backend/rorapp/measures/helpers/cold/prosecution_voting.py` (line 22)

Currently writes `Senator.StatusItem.ACCUSED` to the accused senator AND `motion.add_senator_role(accused.id, Motion.SenatorRole.ACCUSED)` (line 25). Remove:
- Remove `accused.add_status_item(Senator.StatusItem.ACCUSED)` (line 22)
- Remove `accused.save()` (line 23)
- Keep the `motion.add_senator_role()` lines (25-27).

### 7c. `backend/rorapp/helpers/cold/special_major_prosecution.py` (line 289)

Same pattern as 7b. Already writes to `motion.senator_roles` on line 285. Remove:
- Remove `accused.add_status_item(Senator.StatusItem.ACCUSED)` (line 289)
- Remove `accused.save()` (line 290)
- Remove `accused.refresh_from_db()` (line 288) if no longer needed.

### 7d. `backend/rorapp/measures/deploy_forces.py` (lines 306-309)

Writes `NAMED_IN_PROPOSAL` to `master_of_horse` senator when dictator is deployed. Change to write to the motion's senator_roles instead:
- Replace `master_of_horse.add_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)` + `master_of_horse.save()` with `motion.add_senator_role(master_of_horse.id, Motion.SenatorRole.NAMED_IN_PROPOSAL)` + `motion.save(update_fields=["senator_roles"])`.
- Need to have the motion available in this code path (check if it's passed or can be queried).

### 7e. `backend/rorapp/measures/special_major_prosecution.py` (line 118)

Writes `Senator.StatusItem.ACCUSED`. Check if motion role is also being set nearby. If so, remove the senator status write. If not, add the motion role write and remove the senator status write.

### 7f. `backend/rorapp/effects/special_major_prosecution_appeal.py` (line 201)

Writes `Senator.StatusItem.APPEALED_TO_PEOPLE` to accused. Replace with `motion.add_senator_role(accused.id, Motion.SenatorRole.APPEALED_TO_PEOPLE)` + `motion.save(update_fields=["senator_roles"])`.

---

## 8. Migrate remaining READ sites for senator status items

These files READ senator status items that are moving to the Motion model.

### 8a. `backend/rorapp/effects/resolve_prosecution.py` -- execute method (lines 68, 71)

The **validate** method is covered in section 9b. The **execute** method also reads ACCUSED/PROSECUTOR from senator status items:
- Replace `next((s for s in senators if s.has_status_item(Senator.StatusItem.ACCUSED)), None)` with `motion.get_senator_id_with_role(Motion.SenatorRole.ACCUSED)` then `Senator.objects.get(id=...)`.
- Same for PROSECUTOR on line 71.

### 8b. `backend/rorapp/effects/resolve_special_major_prosecution.py` (line 40)

Reads `Senator.StatusItem.ACCUSED` in validate. Replace with `get_senator_with_role(game_state.senators, game_state.motions, Motion.SenatorRole.ACCUSED)`.

### 8c. `backend/rorapp/effects/special_major_prosecution_appeal.py` (lines 46-47, 83)

Reads ACCUSED and APPEALED_TO_PEOPLE from senator status items. Replace with motion role checks via `motion.has_senator_role()`.

### 8d. `backend/rorapp/effects/cancel_special_major_prosecution.py` (line 24)

Reads `Senator.StatusItem.ACCUSED` to check if the accused senator is still alive. Replace with `get_senator_with_role(game_state.senators, game_state.motions, Motion.SenatorRole.ACCUSED)` and check if the result is None.

### 8e. `backend/rorapp/helpers/hot/governor_election.py` (line 39)

Reads `senator.has_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)` to filter eligible governor candidates. Replace with `senator_is_named_in_active_motion(motions, senator.id)`. This function needs `motions` added to its parameter list -- check all call sites and pass `snapshot.motions` or equivalent.

### 8f. `backend/rorapp/measures/elect_governor.py` (line 93)

Reads `s.has_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)` in `get_options` for ineligibility check. This runs inside a `GameStateProjection` context. Replace with `senator_is_named_in_active_motion(projection.motions, s.id)` (verify that `GameStateProjection` exposes motions).

### 8g. `backend/rorapp/measures/elect_governor.py` (line 248) and `backend/rorapp/effects/helpers/cold/elect_governor.py` (line 22)

Both call `senator.remove_status_item(Senator.StatusItem.NAMED_IN_PROPOSAL)`. Remove these lines entirely -- NAMED_IN_PROPOSAL is now on the motion, not the senator, so there's nothing to clean up on the senator.

### 8h. `backend/rorapp/helpers/cold/assassination_proposal_consequences.py` (line 14)

Stale comment referencing `Senator.StatusItem.NAMED_IN_PROPOSAL`. Update the comment text to reference `Motion.SenatorRole.NAMED_IN_PROPOSAL` or reword to describe the new approach.

---

## 9. Update effects

### 9a. `backend/rorapp/effects/resolve_motion.py`

- **validate**: Replace `all(f.has_status_item(FactionStatusItem.DONE) for f in game_state.factions)` with `all_factions_done_voting(game_state.motions, game_state.factions)`.
- **execute**: Pass `motion` to `handle_unanimous_defeat(game_id, motion)`.

### 9b. `backend/rorapp/effects/resolve_prosecution.py`

- **validate**: Same DONE pattern replaced with `all_factions_done_voting()`. Replace ACCUSED/PROSECUTOR senator status checks with `get_senator_with_role(game_state.senators, game_state.motions, Motion.SenatorRole.ACCUSED)`.
- **execute**: See also section 8a for ACCUSED/PROSECUTOR reads in execute.

### 9c. `backend/rorapp/effects/resolve_special_major_prosecution.py`

- **validate**: Same DONE replaced with `all_factions_done_voting()`. Also see section 8b for ACCUSED read.

### 9d. `backend/rorapp/effects/special_major_prosecution_appeal.py`

- **validate**: Replace CALLED_TO_VOTE check using status items with `faction_is_called_to_vote(game_state.motions, faction.id)`. Replace DONE with `faction_is_done_voting()`. Replace ACCUSED senator status check with `get_senator_with_role()`.
- Also check APPEALED_TO_PEOPLE via `motion.has_senator_role()` instead of senator status item.
- **execute**: See sections 7f (APPEALED_TO_PEOPLE write) and 8c (ACCUSED/APPEALED_TO_PEOPLE reads).

### 9e. `backend/rorapp/effects/helpers/cold/unanimous_defeat.py`

- Change signature: `handle_unanimous_defeat(game_id: int)` to `handle_unanimous_defeat(game_id: int, motion: Motion)`.
- Replace `s.has_status_item(Senator.StatusItem.VOTED_NAY)` with `motion.senator_votes.get(str(s.id), {}).get("choice") == "nay"`.

### 9f. `backend/rorapp/effects/cancel_special_major_prosecution.py`

- See section 8d. Replace ACCUSED senator status check with motion role check.

### 9g. Auto-close / governor effects

These files all replace `any(f.has_status_item(FactionStatusItem.CALLED_TO_VOTE) ...)` with `any_faction_called_to_vote(game_state.motions)`:
- `backend/rorapp/effects/auto_close_governor_elections.py`
- `backend/rorapp/effects/auto_close_prosecutions.py`
- `backend/rorapp/effects/governor_election_start.py`
- `backend/rorapp/effects/auto_appoint_governor.py`

---

## 10. Update pending decisions, close actions, helpers

### 10a. `backend/rorapp/pending_decisions/call_faction_to_vote.py`

- Replace CALLED_TO_VOTE read with `any_faction_called_to_vote(snapshot.motions)`.
- Replace DONE reads with `faction_is_done_voting(snapshot.motions, faction.id)`.

### 10b. `backend/rorapp/pending_decisions/cast_vote.py`

- Replace CALLED_TO_VOTE read with `faction_is_called_to_vote(snapshot.motions, faction.id)`.
- Replace DONE reads with `faction_is_done_voting(snapshot.motions, faction.id)`.

### 10c. `backend/rorapp/actions/close_prosecutions.py` and `close_governor_elections.py`

- Replace CALLED_TO_VOTE reads with `any_faction_called_to_vote()`.

### 10d. `backend/rorapp/helpers/cold/proposal_available.py`

- Replace 3 CALLED_TO_VOTE checks with `any_faction_called_to_vote(game_state.motions)`.

### 10e. `backend/rorapp/serializers/helpers/cold/game_properties.py`

- Replace `faction.has_status_item(FactionStatusItem.DONE)` with `motion.is_faction_done_voting(faction.id)`.
- Add early return if `motion is None` (return 0 -- no votes pending if nothing is being voted on).
- Update `consul_for_life_vote_bonus` call to pass `motion` (see section 3c).

---

## 11. Update `clear_proposal_state.py`

**File:** `backend/rorapp/helpers/cold/clear_proposal_state.py`

Remove the status item removals for items now tracked on Motion:
- Remove `FactionStatusItem.CALLED_TO_VOTE` removal
- Remove `FactionStatusItem.DONE` removal
- Remove all senator status item removals (ACCUSED, APPEALED_TO_PEOPLE, NAMED_IN_PROPOSAL, PROSECUTOR, VOTED_NAY, VOTED_YEA, ABSTAINED)
- Keep `FactionStatusItem.PROPOSED_VIA_TRIBUNE` removal (non-voting)
- Remove Senator import and bulk_update if no senator changes remain

---

## 12. Clean up enums

### 12a. `backend/rorapp/models/senator.py` -- StatusItem enum

Remove: `ABSTAINED`, `ACCUSED`, `APPEALED_TO_PEOPLE`, `PROSECUTOR`, `VOTED_NAY`, `VOTED_YEA`, `NAMED_IN_PROPOSAL`

### 12b. `backend/rorapp/classes/faction_status_item.py`

Remove: `CALLED_TO_VOTE`

**Do NOT remove `DONE`** -- it's still used for non-voting contexts (card trading, redistribution, dictator appointment, combat, etc.).

---

## 13. Update frontend

**File:** `frontend/components/actionForms/AdvancedVoteForm.tsx`

Change consul-for-life bonus display check from:
```ts
senator.statusItems.includes("named in proposal")
```
to:
```ts
votingMotion?.senatorRoles[String(senator.id)]?.includes("named in proposal")
```

The frontend Motion class already has `senatorRoles` and `factionVotingStates` available.

---

## 14. Update tests

Tests that set `FactionStatusItem.DONE` to simulate completed voting should use public Motion methods instead. The pattern:

```python
# OLD
for faction in game.factions.all():
    faction.add_status_item(FactionStatusItem.DONE)
    faction.save()

# NEW -- use a public vote method
motion = Motion.objects.get(game=game, status=Motion.Status.VOTING)
for faction in game.factions.all():
    motion.faction_abstain(faction.id, [])
motion.save(update_fields=["faction_voting_states"])
```

**Do NOT call `motion._mark_faction_done()` from outside the model** -- it's private. Use `faction_abstain(faction_id, [])` when the test just needs the faction marked done without caring about individual senator votes.

Similarly, tests that set `FactionStatusItem.CALLED_TO_VOTE` should use `motion.call_faction_to_vote(faction.id)` + `motion.save(update_fields=["faction_voting_states"])`.

Tests that set `Senator.StatusItem.NAMED_IN_PROPOSAL`, `ACCUSED`, `PROSECUTOR`, `VOTED_YEA`, `VOTED_NAY`, or `ABSTAINED` should use the corresponding Motion methods (`add_senator_role`, `faction_vote_yea`, etc.).

The affected test files are all in `tests/s1_basic_game/s1_09_senate_phase/` plus a few in `tests/internals/`. Non-voting DONE usage (redistribution, card trading, revolution, combat) stays as-is.

Note: background agents from a previous session made some test file changes (17 files modified) using `_mark_faction_done`. Those all need to be reworked to use public methods instead. Check `git diff HEAD -- backend/tests/` to see what they changed.

---

## 15. Verify

Run the senate phase and internals tests to confirm everything works:
```
pytest tests/s1_basic_game/s1_09_senate_phase/ tests/internals/
```

Also verify imports:
```
python manage.py shell -c "from rorapp.pending_decisions.cast_vote import CastVotePendingDecision; print('OK')"
```
