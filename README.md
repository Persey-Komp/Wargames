# WARGAMES v2: two AIs, 24 nations, real provinces

Pick any two of 24 nations (plus coalitions), let two commanders fight it out on a real province map, and watch it
live or as a replay in a gritty Webcore / Michelin-map viewer.

## Run
```
cd w2
cp .env.example .env            # optional: API keys; without them built-in cost-benefit commanders play
python3 sim.py --serve          # lobby + live viewer at http://127.0.0.1:8000
```
Pick nations in the **NEW WAR** lobby (presets: Aegean, Kashmir, Gulf, Levant, Donbas, Taiwan Strait, Korea, Caucasus, Eastern Flank, Pacific),
optionally add coalition members, press **DECLARE WAR**. The sim streams a frame per game day; the viewer follows live.

Headless: `python3 sim.py --a GRC --b TUR --seed 2 [--ea FRA --eb AZE] [--llm]` -> `public/replay.json`.
Load any replay from `samples/` with the file picker in the viewer (the viewer must be served over HTTP).
Pure standard library for the sim. `pip install shapely numpy` is needed only to rebuild the map (`tools/build_map.py`).

## LLM commanders
`.env`: `AI1_PROVIDER` / `AI2_PROVIDER` = `heuristic` | `anthropic` | `openai` (any OpenAI-compatible endpoint; set `AIx_BASE_URL` for local models),
plus `AIx_API_KEY` and `AIx_MODEL`. Choose "LLM (.env)" per side in the lobby (or `--llm`). Each day the engine lists legal orders with
estimated benefit/cost; the model weighs them, writes an analysis of the opponent's pattern and picks up to 6. Failures fall back to the heuristic.

## What is simulated
* **Map**: 4,596 real admin-1 provinces (Natural Earth, public domain) with terrain (mountain/hills/desert/forest from NE regions), cities, ports, airbases, rail hubs; land and sea links form the road/rail/sea graph.
* **Forces** (`data/countries.json`): personnel, reserves, tanks, IFV/APC, artillery+MLRS, aircraft, helicopters, warships, subs, carriers, missiles, drones, sea drones, air-defence, nuclear warheads, cyber/EW ratings, GDP, regime openness, logistics, force quality, doctrine, developments, alliances. **Rough open-source estimates; check IISS/SIPRI.**
* **Ground war**: brigade-scale formations (armour, mech, infantry, artillery, SOF) plus immobile home-guard garrisons. Rail 330 km/day between rail hubs, roads by unit type, terrain slows movement (mountain x0.35), contested advances at ~40% speed, mines/wire/fortification, artillery support, supply tracing from capitals/ports/hubs (cut supply starves units), routs, encirclement, amphibious landings limited by sealift, convoys interdicted by fleets/subs/sea drones/missiles.
* **Air/missile/drone/naval/cyber**: finite stocks and production; air-defence magazines, SEAD, airbase/rail/depot/C2 damage, loitering munitions vs EW, ISR drones, sea-drone raids, blockades, fleet actions, cyber on rail/AD/C2/grid/finance, information ops, mobilisation, arms shipments, nuclear alert/last-resort use.
* **Politics**: war exhaustion (casualties, territory, economy, regime type), international pressure, UN stages (Security Council session, GA condemnation, sanctions with P5 veto, ceasefire demand), **world exhaustion** (armistice imposed at 100%), allies joining by commitment (NATO intra-bloc exemption), pre-selected coalitions.
* **Endings**: exhaustion 100%, capital destroyed, capital occupied twice (counts after 3 days of occupation), hostilities unviable, negotiated ceasefire, forced armistice, turn limit. Treaty severity (4 levels) is set by territory taken, military collapse, capital fate and exhaustion, giving status quo, demilitarised belt, cession of provinces + force caps, or capitulation.
* **Commanders**: every day each AI cost-benefit scores legal orders, runs a meta-analysis of the opponent's last 10 days (mix of operations, main thrust) and shifts reserves, fortification and priorities in response.

## Viewer
Drag = pan, wheel = zoom, click = inspect province/counter/legend entry, arrows/+/- keys, space = play/pause.
Map modes: political (hatched = occupied), terrain, supply, damage. Tabs: STATUS, LOG, COMMANDERS (their reasoning), UN / WORLD, INFO, LEGEND.

## Known limits
Fog of war covers ground units only (air, naval, stocks and national stats stay visible); no per-type aircraft/ship models; neutral countries are impassable; very large wars (USA v CHN) are stand-off unless you add coalition members; balance is a first pass, not a prediction. Use at your own judgement: this is a game.

## v4
Seeded weather, partisans in occupied provinces, real-world PMCs (who hires whom is a game assumption), strategic lift across the date line, and African wars (Sudan, Somalia, Libya, Eastern Congo, Horn of Africa, Great Lakes, Sahel, Maghreb). African figures are rough, unverified estimates.

## v5
Options: `--no-armistice`, `--nukes` (also lobby checkboxes). Rail network with troop trains. Gains now restore morale; a side holding a net territorial gain cannot collapse from exhaustion. Synth sound effects. OSTs: add files to `ost/` and map them in `data/music.json`. Custom scenarios save in the browser; export to back them up (add an `ost` field to give one its own track).

## v5 Pre-release
Lobby > SETTINGS edits AI providers and keys, tuning, nations, PMCs, factions, the music map and uploads tracks. Previous versions of edited data files are kept as `.bak`. Presets collapse.
