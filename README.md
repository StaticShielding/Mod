# We The People 4.2.1 — OOS-Safe Multiplayer Build

This is a fork of [We the People](https://github.com/We-the-People-civ4col-mod/Mod) (Civ4 Colonization mod), branched directly off the official **4.2.1 release tag**. It fixes the multiplayer out-of-sync (OOS) errors we hit in a 2-human simultaneous-turns campaign, plus a handful of MP correctness fixes and two OOS-safe quality-of-life additions (per-city auto domestic trade, live city KPI display).

**No intended gameplay was changed.** Full technical detail of every fix is in [OOS_WORK_SUMMARY.md](OOS_WORK_SUMMARY.md).

Status: no OOS in any session since the fixes landed (multi-month MP campaign, simultaneous turns, 2 humans + AI).

> **Disclaimer:** All analysis, code changes, and documentation on this branch were produced by AI coding agents (Anthropic's Claude, run via Claude Code) working under human direction. Every build was play-tested by humans in a live multiplayer campaign, but the code has not been reviewed by the We The People team — review it yourself before relying on it or merging it elsewhere.

---

## Files changed from the original 4.2.1 mod

Only **5 runtime files** differ from a stock WTP 4.2.1 install:

| File | What changed |
|---|---|
| `Assets/CvGameCoreDLL.dll` | Rebuilt game DLL — all OOS fixes, MP fixes, and both features live here |
| `Assets/Python/Screens/CvMainInterface.py` | City screen reads the new live KPI display values |
| `Assets/Python/Screens/CvDomesticAdvisor.py` | Advisor tables read live KPI values |
| `Assets/Python/Screens/Domestic Advisor/HappinessAdvisor.py` | Happiness advisor reads live KPI values |
| `Assets/XML/Text/ButtonPopup_utf8.xml` | Text for the new auto-trade popup |

You don't need to build anything: all 5 files are attached to the **[Releases page](../../releases)** as a ready-to-copy zip. (The DLL itself is not committed to the repo — `.gitignore` excludes DLLs, as in the original.)

DLL MD5: `FF66534078FB8A47FA8EEAA457DC83DB` (5,627,904 bytes)

Everything else in this branch is untouched 4.2.1, apart from the DLL/tooling sources under `Project Files/` used to build the DLL above.

## How to install

1. Install the official **WeThePeople 4.2.1** release as usual (including its standard requirement of `tbb.dll`/`tbbmalloc.dll` next to `Colonization.exe` — the official installer/readme covers this).
2. Download the patch zip from the [Releases page](../../releases) and unpack it.
3. (Optional) Back up the 5 files listed above from your mod folder.
4. Copy the `Assets` folder from the zip into your mod folder, e.g.
   `...\Civilization IV Colonization\Mods\WeThePeople-4.2.1\`, overwriting when asked.
5. Repeat on **every machine** that joins the multiplayer game.

### Rules that keep you OOS-free

- **Always copy all 5 files together.** Mixing the old DLL with the new Python files (or the other way round) crashes the city screen and advisors with Python `AttributeError`s.
- **All players must run identical files.** Different DLLs between machines will desync immediately.

## Savegame compatibility

- Saves made with **original 4.2.1** load fine in this build (a one-time automatic migration fixes the shared-king tax split).
- Saves made with **this build** can **not** be loaded by the original 4.2.1 DLL (the savegame format was extended for the migration flag and the auto-trade state). Keep the patched files installed once you continue a campaign with them.

## What you get on top of stock 4.2.1

- **OOS fixes** — UI code no longer writes into synced game state, AI worker assignment is deterministic, ghost/temporary units no longer flip spawn decisions. Details and root causes: [OOS_WORK_SUMMARY.md](OOS_WORK_SUMMARY.md).
- **Shared-king tax fix** — two human players under the same king are now taxed equally (stock 4.2.1 always taxed only one of them).
- **Per-city auto domestic trade** — an optional per-city toggle that automatically imports/exports domestic-market goods and construction materials (fully synced network task, savegame-safe).
- **Live city KPIs** — Happiness/Unhappiness/Law/Crime shown in the city screen and advisors update immediately when you change anything in the city (display-only computation per machine; the synced per-turn values that drive gameplay are untouched).
- **Backports** — 8 post-4.2.1 upstream bugfixes.

## Building the DLL yourself (optional)

Follow the official WTP compile instructions for `Project Files/` (VS2003 toolchain + Perl); the entry point is `Project Files/bin/Compile.bat`. The release zip already contains the built DLL.

## Credits & license

All game content and the underlying mod are the work of the **We The People team** (and Firaxis for Civ4 Colonization); this fork only contains the targeted changes described above and in [OOS_WORK_SUMMARY.md](OOS_WORK_SUMMARY.md). Per the original mod's terms (see `readme.html` in this repo): We The People is a **non-commercial** project; use and distribution are allowed as long as it remains non-commercial, and derived work must say so and point out its changes to the original — which is the purpose of this README and the summary document. This fork is and stays non-commercial.
