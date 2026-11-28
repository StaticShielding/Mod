# We The People 4.2.1 — OOS-Safe Multiplayer Build

This is a fork of [We the People](https://github.com/We-the-People-civ4col-mod/Mod) (Civ4 Colonization mod), branched directly off the official **4.2.1 release tag**. It fixes the multiplayer out-of-sync (OOS) errors we hit in a 2-human simultaneous-turns campaign, speeds up the between-turn AI processing, and adds a handful of MP correctness fixes and OOS-safe quality-of-life features (per-city auto domestic trade, live city KPI display, central expert queue for schools).

Apart from the opt-in features listed below, **no intended gameplay was changed.** Full technical detail of every fix is in [OOS_WORK_SUMMARY.md](OOS_WORK_SUMMARY.md).

Status: no OOS in any session since the fixes landed (multi-month MP campaign, simultaneous turns, 2 humans + AI). The current release (`4.2.1-oos-2`) was play-tested in the same campaign in November 2026.

> **Disclaimer:** All analysis, code changes, and documentation on this branch were produced by AI coding agents (Anthropic's Claude, run via Claude Code) working under human direction. Every build was play-tested by humans in a live multiplayer campaign, but the code has not been reviewed by the We The People team — review it yourself before relying on it or merging it elsewhere.

---

## Download

You don't need to build anything: the **[Releases page](../../releases)** has a ready-to-copy zip with every changed file. (The DLL itself is not committed to the repo — `.gitignore` excludes DLLs, as in the original.)

DLL MD5 (release `4.2.1-oos-2`, FinalRelease): `3F82363D9A94101415BCA46056819B68` (5,238,784 bytes). `BUILDINFO.txt` in the zip lists the MD5 of every file.

## Files changed from the original 4.2.1 mod

Only these runtime files differ from a stock WTP 4.2.1 install:

| File | What changed |
|---|---|
| `Assets/CvGameCoreDLL.dll` | Rebuilt game DLL — all OOS fixes, MP fixes, performance work and the features live here |
| `Assets/Python/Screens/CvMainInterface.py` | City screen: live KPI values, expert queue buttons/hints, upstream city-view clipping fix |
| `Assets/Python/Screens/CvDomesticAdvisor.py` | Advisor tables read live KPI values |
| `Assets/Python/Screens/Domestic Advisor/HappinessAdvisor.py` | Happiness advisor reads live KPI values |
| `Assets/Python/Screens/CvExpertQueueScreen.py` | New: Expert Queue screen |
| `Assets/Python/Screens/CvScreenEnums.py` | Registers the Expert Queue screen |
| `Assets/Python/EntryPoints/CvScreensInterface.py` | Opens the Expert Queue screen |
| `Assets/XML/GlobalTypes.xml` | New popup/widget types for the expert queue |
| `Assets/XML/Text/ButtonPopup_utf8.xml` | Texts for the auto-trade and expert queue popups |

Everything else in this branch is untouched 4.2.1, apart from the DLL/tooling sources under `Project Files/` used to build the DLL above.

## How to install

1. Install the official **WeThePeople 4.2.1** release as usual (including its standard requirement of `tbb.dll`/`tbbmalloc.dll` next to `Colonization.exe` — the official installer/readme covers this).
2. Download the patch zip from the [Releases page](../../releases) and unpack it.
3. (Optional) Back up the files listed above from your mod folder.
4. Copy the `Assets` folder from the zip into your mod folder, e.g.
   `...\Civilization IV Colonization\Mods\WeThePeople-4.2.1\`, overwriting when asked.
5. Repeat on **every machine** that joins the multiplayer game.

### Rules that keep you OOS-free

- **Always copy all files together.** Mixing an old DLL with new Python/XML files (or the other way round) crashes the city screen and advisors with Python `AttributeError`s.
- **All players must run identical files.** Different DLLs between machines will desync immediately. `BUILDINFO.txt` in the zip lists the MD5 of every file, so you can compare.

## Savegame compatibility

- Saves made with **original 4.2.1** or with **`4.2.1-oos-1`** load fine in this build (a one-time automatic migration fixes the shared-king tax split; the expert queue starts empty).
- Saves made with **this build** can **not** be loaded by the original 4.2.1 DLL **nor by the `4.2.1-oos-1` DLL**: the savegame format was extended again (expert queue and per-school settings). Back up your saves before switching, and keep the new files installed once you continue a campaign with them.

## What you get on top of stock 4.2.1

- **OOS fixes** — UI code no longer writes into synced game state, AI worker assignment is deterministic, ghost/temporary units no longer flip spawn decisions, the shared pathfinder can no longer reuse a stale search on one machine only. Details and root causes: [OOS_WORK_SUMMARY.md](OOS_WORK_SUMMARY.md).
- **Faster turns** — trade-route automation skips pointless path searches and the pathfinder no longer spawns a thread task per node (measured: path searching ~2.7× faster, worst single update ~40% shorter in our 20-player game). Same decisions as before; only ties between two equally good paths may resolve differently (deterministic on all machines).
- **Shared-king tax fix** — two human players under the same king are now taxed equally (stock 4.2.1 always taxed only one of them).
- **Per-city auto domestic trade** — an optional per-city toggle that automatically imports/exports domestic-market goods and construction materials (fully synced network task, savegame-safe).
- **Live city KPIs** — Happiness/Unhappiness/Law/Crime shown in the city screen and advisors update immediately when you change anything in the city (display-only computation per machine; the synced per-turn values that drive gameplay are untouched).
- **Expert queue for schools** — one player-wide, ordered list of experts you want trained. Right-click a citizen, building slot or field in the colony screen to queue an expert for that job (or queue soldiers, pioneers etc. for a colony). A graduating student becomes the first queued expert its school can teach and gets a go-to order to the target colony. Per-school settings (minimum teach level, maximum travel time on foot), an Expert Queue screen (button in the colony screen) to reorder/remove entries, and "Select from the expert queue..." / "Wait one turn" in the education popup. Empty queue = stock behaviour.
- **Backports** — 9 post-4.2.1 upstream bugfixes (incl. the city-view fix so the outer plots' yield icons are no longer clipped).

## Building the DLL yourself (optional)

Follow the official WTP compile instructions for `Project Files/` (VS2003 toolchain + Perl); the entry point is `Project Files/bin/Compile.bat`. Release zips are built with the `FinalRelease` target. The release zip already contains the built DLL.

## Credits & license

All game content and the underlying mod are the work of the **We The People team** (and Firaxis for Civ4 Colonization); this fork only contains the targeted changes described above and in [OOS_WORK_SUMMARY.md](OOS_WORK_SUMMARY.md). Per the original mod's terms (see `readme.html` in this repo): We The People is a **non-commercial** project; use and distribution are allowed as long as it remains non-commercial, and derived work must say so and point out its changes to the original — which is the purpose of this README and the summary document. This fork is and stays non-commercial.
