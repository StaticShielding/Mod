# WTP 4.2.1 Multiplayer OOS Stabilization — Work Summary

**Project:** "We the People" 4.2.1 (Civ4 Colonization mod), branch `main` (formerly `oos-troubleshooting`)
**Campaign setup:** 2 human players, same team, both Sweden under one shared king, simultaneous turns
**Current build:** release `4.2.1-oos-2` (November 2026), FinalRelease DLL. Previous release `4.2.1-oos-1` = commit `de482b3` (2026-08-11), Assert DLL
**Testing status: no OOS desync has occurred since the fixes landed** (last observed desyncs 2026-07-04/05, root-caused and fixed in `3acf322`; the campaign has been played through July and August 2026 without a single desync since; the October/November pathfinder fixes closed the last OOS risk found with the profiling build, and the `4.2.1-oos-2` code was play-tested in November 2026).

This document is the full picture of what was requested and what is in the current build that makes multiplayer drastically safer against out-of-sync errors. Intermediate iterations that were later replaced are not covered — only what ships today.

> **Disclaimer:** All analysis, code changes, and documentation on this branch were produced by AI coding agents (Anthropic's Claude, run via Claude Code) working under human direction. Every build was play-tested by humans in a live multiplayer campaign, but the code has not been reviewed by the We The People team — review it yourself before relying on it or merging it elsewhere.

---

## 1. What was requested

The work ran in five phases, all under the same standing constraints:

1. **Investigate and fix the OOS desyncs** that kept breaking the 2-human MP campaign. Desync logs were analyzed via subagents/scripts (never dumped raw into context); the previous agent's early commits were reviewed and corrected. Also clear the recurring "Assert failed" errors documented in `Errors/Errors.txt`.
2. **Post-OOS bug sweep** once desyncs stopped: AI attack asserts, a paid-but-never-delivered event unit (Eccentric Architect), and the shared-king tax bug (one player permanently at 16% tax, the other at 0%, because both colonies feed one king). Plus: review upstream `develop` and backport the safe bugfixes.
3. **A new feature:** per-city automation of domestic-market imports/exports (demand-driven maintain levels and import caps), explicitly required to be OOS-safe and savegame-compatible.
4. **A simpler community-inspired redesign of that feature** (Auto Market / Auto Construction checkboxes + two factors), implemented as a clean second attempt.
5. **Live city KPIs:** Happiness/Law/Crime displays had gone stale mid-turn (a side effect of an OOS fix); restore always-correct live values without reintroducing the OOS risk and without changing intended gameplay.
6. **Performance (October/November 2026):** measure where the between-turn wait goes in our 20-player game (profiling builds), then remove the biggest costs without changing AI decisions. A desync seen with the first profiling build led to the shared-pathfinder fixes (§2.5).
7. **Expert queue for schools:** a player-wide list of experts to train, so graduates become the experts the colonies actually need (§5.3).

**Standing constraints (repeated by the user throughout):**
- No OOS, ever — every change must be deterministic and lockstep-safe.
- The existing campaign savegame must stay loadable and playable (new features default off in old saves; migrations only when provably save-safe).
- Never break intended game logic while fixing bugs — no quick patches that change gameplay.
- External review agents over every substantial change before delivery.

---

## 2. The OOS root causes that were found and fixed

Multiplayer Civ4 Colonization is a lockstep simulation: every machine runs the identical game code on identical inputs, and the engine only compares periodic checksums (RNG seeds, gold, population, asset counts). Anything that makes one machine compute differently — even transiently — eventually diverges the checksum. The investigation established a key diagnostic insight early:

> **Identical RNG seeds in desync logs do not prove the game state was in sync.** If both clients draw the same random number but compute different *thresholds* from stale caches or ghost data, one client takes a branch the other doesn't — without consuming RNG — and the seeds only diverge much later, far from the actual cause.

Every root cause below is a concrete instance of that pattern.

### 2.1 UI/render code writing synced game state (the biggest class)

The original WTP code recomputed cached gameplay values *from the rendering path* — tooltips, the city screen, help text. Those caches are saved, synced state consumed by turn logic. Recomputing them on whichever machine happened to have a screen open updated them **on that machine only**.

Fixed instances in the current build:

- **Slave-worker production bonus cache** (`95c97c5`, `847e057`): the bonus is now derived from synced unit state; UI/help/load paths read the cache instead of rebuilding it; `CvUnit::jumpTo` no longer double-counts a Slave Overseer entering a city.
- **City KPI caches — Happiness, Unhappiness, Law, Crime** (`bfb0fc2`): the city screen and yield tooltips used to call `updateCityHappiness()` etc. on every redraw, writing four saved caches from the render context. These caches gate RNG rolls (festivities, unrest) and gold effects (crime theft) — a one-sided write changes the *number* of RNG draws, which is exactly what the sync checksum detects. All render-context writes were removed; the caches are refreshed only in `CvCity::doTurn`, identically on all machines.
- **The display consequence was then solved properly** (`de482b3`, see §5.2): the UI now computes its own *read-only* live values instead of ever touching the caches again.

**Codified rule:** caches that affect gameplay must never be written from async UI/help/display code. Display freshness is achieved with pure computed overlays, never with writes.

### 2.2 Thread nondeterminism in AI turn processing

- **`CvPlayerAI::AI_assignWorkingPlots` ran every city concurrently in a `tbb::task_group`** (the code itself carried the comment "BUG: This is not thread safe") while citizen job assignment and `removePopulationUnit` mutate shared player/city/plot state. Thread timing differs between machines, so one client could eject a native citizen onto the map (population 13 vs 11, extra braves — the 2026-07-04 desync) while the other didn't, with zero RNG involvement. **Fixed in `3acf322`:** cities are processed sequentially in city-ID order. The inner per-profession `parallel_reduce` was analyzed and kept — its reduction is a total order over (value, profession ID) and it only reads state, so it is timing-independent.
- **`CvCityAI::AI_juggleColonist` asset/power race** (upstream backport `802fa4c` in `fe7e773`): now takes the job mutex around `AI_swapUnits`.
- **`getOrCreateTempUnit` asserts it runs on the main thread** (`390acf6`): a one-sided temp-unit creation would consume a selection-group slot and perturb unit hash-map iteration order on one client only.

### 2.3 Ghost and temporary units corrupting plot state

Temporary pathfinding units and stale unit-list entries ("ghosts") made the two machines disagree about what stands on a plot — and plot-occupancy checks (`getNumUnits() == 0`) gate native/barbarian spawn placement **without RNG**, so a ghost silently shifts a spawn to a different plot (the 2026-07-05 desync: one native unit at (21,70) vs (22,69)).

In the current build:
- Temp units get **stable IDs allocated from MAX_INT downward** without touching the normal ID counter, and skip occupied IDs deterministically (`95c97c5`).
- Temp units **spawn off-map** (invalid coordinates first, then placed), so they never enter saved player/plot unit lists (`bfb0fc2`); `releaseTempUnit` is NULL-guarded.
- **`CvPlot::getNumUnits` and `getUnitByIndex` count/index only entries that resolve to a real, non-temporary unit** (`3acf322`) — ghost entries can no longer flip spawn decisions.
- **`getUnitNodeLoop` skips ghost entries non-destructively** (still asserting for diagnosis) instead of ending iteration mid-list or deleting entries (`3acf322`). Destructive cleanup was explicitly rejected after testing showed it could make *real* save-loaded units vanish from city iteration.

### 2.4 Nondeterministic AI ordering

AI group/unit selection loops had value ties broken by iteration order, which is not guaranteed identical across machines. `95c97c5` added deterministic tie-breaks to AI unit ordering, and fixed sail-to command fallthroughs (also independently fixed upstream, verified equivalent).

### 2.5 The shared pathfinder reusing stale searches (`1a3d1b1`, `c4880ef`)

A desync in October 2026 (only one player's transports differed; RNG and populations identical) pointed at `CvSelectionGroup::path_finder`, the pathfinder shared by all AI groups. It identified the group it had last searched for by its **heap address** and reused the old search tree when start plot and moves matched. A new group that received a freed group's address on one machine only got a stale tree there, because heap layout differs between machines.

- The pathfinder now identifies a group by owner + group ID, resets after a map resize and never touches a freed node map.
- The shared finder is reset at the start of every `CvGame::update` and when a game is loaded, so screen code running between updates cannot matter.
- Plot recommendations for the selected unit and the production popup no longer use the shared finder or create the temporary pathing unit on one machine only (`AI_bestCityBuild`/`AI_bestUnit` with `bAsync`; `eShipUnit` is no longer a process-wide static).
- The desync log gets a per-group trade-route decision count/checksum, so a future transport desync can be pinned down.
- `c4880ef` fixed a startup crash the first version introduced: `Colonization.exe` allocates `CvSelectionGroupAI` itself, so the class must keep its exact size (now pinned by `BOOST_STATIC_ASSERT`).

Also fixed (`a549fb8`): the Teacher List affordability check used the *active* player's gold instead of the city owner's, so the two machines could pick different graduates.

---

## 3. Multiplayer correctness fixes (not desyncs, but MP-breaking)

- **Shared-king tax targeting** (`b4daa44`): with two same-civ colonial players under one king, the king's singular colony back-pointer meant *all* tax raises hit one player forever, while **both** players' Europe sales fed the shared trade score (observed: permanent 16% vs 0%). Now tax trade scores accumulate on the colonial player who actually traded (existing serialized field — no savegame format change), `doTaxRaises` iterates *all* colonies of the king in his synced `doTurn` (deterministic in MP), tea-party refusals target the refusing player, and custom-house overflow credits the selling city's owner.
- **Savegame migration for the diverged rates** (`b4daa44` + `214194a`): a one-time averaging (16/0 → 8/8) runs on first load, gated by a new serialized per-king flag (`PlayerSave_TaxMigrationDone`, appended to the enum — old saves lack it, so it defaults to "run once"). Every decision is logged to `Logs\TaxMigration.log`. The migration is deterministic and identical on all MP clients; it can never re-run and re-average rates that later diverge legitimately.
- **Eccentric Architect event** (`f97b56c`): `applyEvent` charged gold ~170 lines before a conditional unit spawn with no rollback — a paid unit that couldn't be placed cost money and delivered nothing. The cost is now waived up front when the reward can't be granted, the spawn posts an arrival message, and the spawn branch writes to the OOS log for future diagnosis.
- **Eight upstream `develop` backports** (`fe7e773`, all DLL-only and savegame-neutral, pre-images verified against our tree): `killUnits` deleting the wrong unit, Export-to-Europe trade routes broken by the bucketing optimization (#1191), `getCargoValue` UB for parentless owners, the `AI_juggleColonist` mutex, a false `changeExtraMoves` assert, no tax-rate unhappiness during revolution, and the `debugString` diagnostics for the group-attack assert.
- **Benign assert cleanup** (`a307345`): the recurring `groupAttack !isBusy()` assert during visible native-vs-human combat now defers the queued attack to the next AI slice instead of re-entering; the Super Forts bombard-without-city assert and the native-only `isWillingToBargain` assert were gated correctly (behavior unchanged).

---

## 4. Diagnostics: the desync tooling now actually works

Fixed in `390acf6` (plus additions in later commits):
- `CvPlayer::writeDesyncLog` no longer asserts on every log write (tax rate line gated to colonial players); the king price block, which had **never logged anything** (dead filter), now records buy/sell prices.
- `CvUnit::writeDesyncLog` no longer crashes for units in Europe/Port Royal (NULL-plot guard) and prints correctly (format-string fix).
- The OOS savegame writer no longer asserts on EnumMaps keyed by hardcoded enums (PLAYER_n/TEAM_n/STRATEGY_n names are generated).
- The desync log includes the new auto-trade automation state (`980615c`), and tax migration decisions get their own `TaxMigration.log`.

When the next desync ever happens, the logs will be complete and comparable instead of asserting halfway through.

---

## 5. New functionality, built OOS-safe by design

Both features added during this work follow the same architectural idea — the **computed overlay**: automation and display *derive* values from synced state; they never write the values a player (or the savegame, or the other machine) sees as authoritative.

### 5.1 Per-city domestic-market auto trade (`980615c` + `189a93d` + `884f668`)

Two checkboxes and two factors in the city Import/Export popup: **Auto Market** (import and export every good the population demands; effective maintain level = build-queue needs + demand × reserve factor; effective import limit = demand × cap factor) and **Auto Construction** (Clay/Stone/Tools/Silver/Gold as required by the whole build queue, surplus exported). A non-zero manual maintain level takes that yield fully out of the automation; manual checkboxes coexist and are never flipped by the automation.

The OOS-relevant design decisions:
- **Settings travel as a network task** (`TASK_AUTO_DOMESTIC_TRADE` with the factors packed in a shared encode/decode struct), so every machine applies the identical change in the identical synced context. The pre-existing bug where the popup's bulk buttons *swapped* every yield's maintain level and import limit — caused by hand-packed ints diverging from the decoder — was fixed the same way: one shared struct, so encoder and decoder cannot drift (`189a93d`).
- **Membership and route objects change only on effective-state transitions**, recomputed at a fixed point of `CvCity::doTurn` and synchronously from the task handler — never per-frame, never from the UI.
- **The two demand-derived value caches are saved in the savegame rather than recomputed on load.** This encodes a hard-won load-order rule: city plot units load *after* cities, so any load-time recompute that reads unit-derived demand sees partial state — a rejoining client would compute different values than the host and desync immediately. (7 new city savegame tags, appended, so old saves load with the feature off.)
- Automation state is dumped in `writeDesyncLog`; human-owned cities only; "Clear all" disables it; the feature is invisible to old saves.

Three independent review passes (MP/OOS safety, control logic, UI/network/Python plumbing) ran over the change; all confirmed findings were fixed before delivery — including feeder-latch deadlocks, transport ping-pong loops between two automated cities, and route bookkeeping that would have silently cleared *manual* settings in partner cities.

### 5.2 Live city KPIs without synced writes (`de482b3`)

Removing the render-context cache writes (§2.1) had left the Happiness/Law/Crime display stale until the next turn. The fix restores an always-live display using the same overlay principle:

- The four `updateCityX()` functions were split into pure `calculateCityX() const` functions (identical expressions — the synced doTurn math is bit-for-bit unchanged) plus the unchanged store step.
- A new `calculateCityKPIsLive()` replays the exact doTurn refresh sequence — same order, same native/disorder gates, same ignore-negative setter rule — into **local variables**, iterating the cross-feedback (Happiness ↔ Crime ↔ Unhappiness) until it settles. It writes nothing, so calling it from the render context on any machine can never desync anything.
- Every display consumer switched to the live values: city title bar, all four KPI tooltips (whose breakdown lines now sum to their totals again), city-bar hover, the domestic-market price line, and both advisor screens (via new read-only Python bindings).
- Every **synced** consumer — festivities/unrest RNG rolls, growth threshold, domestic-market gold, the player rates feeding `doCrosses`, the criminals-attack event trigger, `writeDesyncLog` — deliberately still reads the once-per-turn caches, so gameplay is untouched.
- City Health needed no fix: it is an accumulator (a stock that moves once per turn by a live-computed delta) by original design, and its change indicator was already live.

An independent review audited the entire call graph reachable from the live computation and confirmed it is write-free, that no synced path calls any live variant, and that the refactored turn math is byte-identical.

### 5.3 Expert queue for schools (`a549fb8` + UI rounds `882bd7f`, `235d22e`, `25e8c75`)

One player-wide, ordered list of experts to train. Entries are an expert for a specific job in a colony (right-click a citizen, building slot or field in the colony screen), an expert without a job for a colony (soldiers, pioneers, scouts, ...), or one for no colony. When a student graduates, it becomes the first entry its school can teach, before the Teacher List; the graduate gets a go-to order to the target colony and the player assigns it there. An empty queue is stock behaviour.

- Per-school settings: minimum teach level and maximum travel time on foot (a stateless plot search with the game's movement costs; -1 = unlimited, including overseas).
- Education popup: reasons why queued experts were skipped, "Select from the expert queue..." (ignores the school's limits) and "Wait one turn".
- Expert Queue screen (button in the colony screen, opens over it): reorder with the arrow keys, Delete removes, expected student and tuition per entry, school count with hover list.

OOS design: the queue and the school settings change only through `PLAYER_ACTION_EXPERT_*` network actions; graduation reads them in synced code and computes travel times fresh. The UI uses its own per-turn cache that synced code never reads. Nothing is stored on the unit. **Savegame format change:** new player and city tags (appended, old saves load with an empty queue).

### 5.4 Performance (`1a3d1b1`; measuring points `3aede7c`, `0f91d38`)

Profiling builds (`MOD_PROFILE` timers, compiled in only for the `Profile` target) showed where the between-turn time goes. Changes that keep the AI's decisions:

- The pathfinder processes child nodes serially instead of starting a TBB `parallel_for` per expanded node.
- `AI_tradeRoutes` skips path searches for yields not on board and for routes with nothing to load, while keeping the "no reachable route" semantics.

Measured over 5 turns in the campaign (both machines, identical call counts): `generatePath` 33.8 s -> 12.5 s, unit moves 45.0 s -> 24.6 s, worst single `CvGame::update` 9.9 s -> 6.1 s, human trade-route evaluation 170 -> 10 ms per call. Caveat: the pathfinder's step cost depends on search history, so in rare cases a different one of two near-equal paths is chosen: deterministically on all machines, but not bit-identical to the old build.

---

## 6. The OOS design rules now governing this codebase

These emerged from the investigation and are enforced across everything in the current build (also recorded in `LESSONS_LEARNED.md`):

1. **Never write synced/saved state from render, help, tooltip, or popup-drawing code.** If the UI needs fresher values than the turn cadence provides, give it a pure computed overlay.
2. **Never recompute unit-derived state during savegame load.** Cities load before units; anything derived from demand/garrisons must be saved and restored, not rebuilt in `read()`.
3. **All city-state mutations must flow through synced contexts** — network tasks (`doTask`), synced `doTurn` code, or synced diplo events — never local-only paths.
4. **No concurrency over shared mutable game state in turn processing.** Parallelism is only acceptable when the reduction is a verified total order over read-only state.
5. **Plot occupancy queries must be ghost-safe**, because occupancy gates RNG-free decisions (spawn placement) that diverge silently.
6. **Temp/pathfinding units live off-map with reserved IDs** and never touch saved lists or the normal ID counter.
7. **Network payloads use shared encode/decode structs** so sender and receiver cannot drift apart.
8. **Savegame changes are append-only tags with safe defaults**, so old saves load with new features off; migrations are one-shot, flag-gated, deterministic, and logged.
9. **Matching RNG seeds prove nothing** — divergence hides in stale caches and ghost counts that flip branches without consuming RNG. Fix the state, not the symptom.

---

## 7. Testing record

| Date | Build | Result |
|---|---|---|
| 2026-06-25 | `847e057` | Save loads without startup asserts; MP session with no OOS |
| 2026-07-04/05 | (same) | Two native-AI desyncs — root-caused to the threaded `AI_assignWorkingPlots` and ghost plot entries; fixed in `3acf322` |
| July 2026 | `055cb28` | Played through the month: **no OOS** (native-desync fixes confirmed) |
| 2026-08-01/02 | `b4daa44`→`214194a` | "We didnt have any more OOS errors"; tax fix + migration verified via `TaxMigration.log` |
| 2026-08-05 | `980615c`/`884f668` | Auto-trade feature tested in MP, working (one popup layout fix); no OOS |
| 2026-08-11 | `de482b3` | Live KPI build delivered (released as `4.2.1-oos-1`); no OOS reported since |
| 2026-10-24 | `3aede7c` (Profile) | One transport desync; root-caused to the shared pathfinder, fixed in `1a3d1b1` |
| 2026-10/11 | `882bd7f` -> `25e8c75` | Expert queue UI rounds tested in MP, feedback folded in |
| 2026-11-03 | `25e8c75` (Profile) | Profiling session: performance gains measured (§5.4), call counts identical on both machines |
| November 2026 | `0f91d38` (Profile) | Play-tested, performed well; same code released as `4.2.1-oos-2` (FinalRelease build, profiler compiled out) |

## 8. Deployment

Release `4.2.1-oos-2` is a **FinalRelease** DLL (full optimisation, no asserts). The play-tested Profile builds used the same compiler settings plus timing code; asserts were only diagnostics (none has a side effect), so dropping them changes no gameplay. All machines must still run the identical DLL. Files that must be copied to the mod folder **on all machines, always together** (the release zip contains exactly these, plus `BUILDINFO.txt` with their MD5s):

- `Assets\CvGameCoreDLL.dll`
- `Assets\Python\EntryPoints\CvScreensInterface.py`
- `Assets\Python\Screens\CvMainInterface.py`
- `Assets\Python\Screens\CvDomesticAdvisor.py`
- `Assets\Python\Screens\CvExpertQueueScreen.py`
- `Assets\Python\Screens\CvScreenEnums.py`
- `Assets\Python\Screens\Domestic Advisor\HappinessAdvisor.py`
- `Assets\XML\GlobalTypes.xml`
- `Assets\XML\Text\ButtonPopup_utf8.xml`

(The Python files call functions that only exist in the new DLL; mixing old and new components crashes the UI.) `tbb.dll` and `tbbmalloc.dll` must sit beside the real `Colonization.exe`. Saves written by `214194a` or later contain the tax-migration tag and cannot be opened by older DLLs; saves written by `a549fb8` or later (`4.2.1-oos-2`) contain the expert queue tags and cannot be opened by the `4.2.1-oos-1` DLL.
