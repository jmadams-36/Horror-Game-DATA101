# Facility Raycaster: ECS restructure design

Date: 2026-11-16
Status: awaiting David's approval

## Intent

`raycaster_game_facility.py` is one 920-line file in which the map, textures, doors, player, orbs, renderer and main loop all read and write module-level arrays. It works, but every new feature has to touch those globals. The goal is a modular, SOLID code base that the horror game can grow on (NPCs, a shapeshifting monster, tasks, dialogue, a weapon) and that keeps its frame rate when the world and entity count get much larger.

## Goals

- The game plays and looks exactly as it does today after the restructure.
- Each module has one job and gets its collaborators passed in; no shared module-level game state.
- New tile types, textures, levels, entity kinds and behaviours are added by adding data or a new file, not by editing existing ones.
- Per-frame cost and memory stay roughly constant as the world and entity count grow.
- Extension points exist, tested, for the planned game.

## Non-goals

- No NPC, monster, task, dialogue or handgun gameplay in this step. Those come next, on top of this.
- No renderer rewrite and no new runtime dependencies (still only pygame).
- No visual changes.

## Anti-goals

- A frame-rate drop compared with today's file.
- Abstractions inside the ray loop that slow it down.
- Guessing the horror game's rules (what tasks are, what the tells look like) and baking them in.

## Decisions David made

| Decision | Choice |
|---|---|
| Structure | Entity-component system |
| Level data | JSON files with chunked maps |
| Performance | Keep the current ray loop; make everything around it scale |
| Chunks vs ray loop | Sliding active window |
| ECS engine | Small custom ECS, no library |
| Scope | Restructure plus ready extension slots; gameplay is a separate step |
| Planned game | 3 NPCs sent on tasks; a shapeshifter that can replace an NPC after a task, with tells in looks and speech; it asks to be alone with the player and attacks if accepted; a handgun scares it off; finished tasks unlock the exit |

## Approaches considered

1. **Layered package with plain classes.** Easiest to read, but each new kind of thing (NPC, monster, item) needs its own class and its own wiring into the loop.
2. **Entity-component system (chosen).** Everything in the world is an ID with data components; behaviour lives in systems. A shapeshifter replacing an NPC becomes "swap or add components on an entity", which fits the planned game closely. Costs more boilerplate up front.
3. **Light split into flat modules.** Fastest, but keeps the shared globals, so it does not meet the SOLID goal.

## Layout

```
Raycaster Facility/
  main.py                     launcher only
  raycaster_game_facility.py  original, left untouched as reference
  facility/
    config.py                 frozen settings dataclasses (display, movement, world)
    game.py                   builds everything, runs the loop
    events.py                 EventBus (publish / subscribe)
    input.py                  keys and mouse -> action state
    ecs/
      registry.py             entity ids, component stores, cached queries
      spatial.py              grid index: "entities near (x, y)"
      components.py           Position, Facing, Body, PlayerControl, Sprite, Hover,
                              Pickup, Door, Interactable
      slots.py                components for the planned game (see Extension slots)
      system.py               System protocol: update(dt)
    world/
      tiles.py                TileDef + TileRegistry built from the level legend
      level.py                Level: chunk store, metadata, spawn, zones
      loader.py               reads levels/<name>/ (JSON)
      window.py               ActiveWindow: flat arrays for the chunks near the player
      queries.py              walkability, floor height, reachability, line of sight
    systems/
      player_control.py       input actions -> move intent
      movement.py             collision and wall sliding, eye height
      doors.py                door animation, writes door state into the window
      interaction.py          E key -> nearest Interactable in front of the player
      pickups.py              orb collection
      spawning.py             orb placement from level zones
      streaming.py            recentres the window when the player crosses a chunk
    render/
      textures.py             TextureFactory registry + pre-shaded cache
      backdrop.py             sky, ground, floor and roof strips
      raycaster.py            the existing column loop, reading the ActiveWindow
      sprites.py              billboard pass with a scaled-sprite cache
      lighting.py             shade-level function (default: today's distance fog)
    ui/
      hud.py  minimap.py  prompts.py
    audio.py                  AudioService protocol + silent default
  levels/facility/
    level.json                legend, chunk size, spawn, orb zones
    chunks/0_0.json ...       tile rows per chunk
  tests/
  docs/superpowers/specs/     this file
```

## How the SOLID principles map

- **Single responsibility:** one concern per module as listed above. `game.py` only wires and loops.
- **Open/closed:** tile types come from the level legend; textures register a factory under a name; systems are a list. Adding any of them edits no existing code.
- **Liskov:** every system satisfies the same `update(dt)` protocol; the silent audio service and a real one are interchangeable.
- **Interface segregation:** systems receive narrow views (`queries` for walkability, the registry for components), not the whole game object.
- **Dependency inversion:** systems and renderers get config, registry, window and event bus through their constructors. Nothing imports global state.

## Data and performance design

**Tile storage.** A level is a grid of chunks (default 32x32 tiles), each a JSON file of text rows using the same characters as today. `ActiveWindow` stitches the 3x3 chunks around the player into flat typed arrays (`array` module: kind, wall texture, floor id, floor height, roof flag, state id, door-open fraction). The ray loop runs on those arrays exactly as it does now, using window-local coordinates. The window is rebuilt only when the player crosses a chunk border. Missing chunks and the area outside the level are filled with solid tiles so rays always terminate.

**View distance.** With a 3x3 window of 32-tile chunks the player always has at least 32 tiles of world in every direction. Today's fog reaches its darkest shade at 16 tiles, so a ray ending at the window edge draws the darkest shade. The current 40x30 level fits inside one window, so nothing changes for it.

**Entities.** Doors, orbs and the player are entities. Door state lives in a `Door` component, so it survives its chunk leaving the window; the door system copies open fractions into the window array the ray loop reads. A spatial grid makes "doors in front of the player", "orbs within reach" and "sprites near the camera" lookups over a few cells rather than scans of every entity. Systems update only entities in active chunks unless an entity is flagged always-active (needed later for NPCs working off-screen).

**Rendering.** The texture cache stays pre-shaded as now. The sprite pass caches scaled sprites by (sprite, size bucket, fog level) instead of rescaling every frame. `lighting.py` owns the distance-to-shade mapping so a flashlight can replace it later without touching the ray loop; it is resolved once per frame, not per column.

## Extension slots for the planned game

Defined and unit-tested, with no gameplay behind them yet:

- Components: `Npc`, `TaskAssignment`, `Dialogue` (lines keyed by state), `Disguise` (who an entity appears to be, plus a list of tells), `Weapon`, `Health`, `AlwaysActive`.
- `Interactable` already drives doors, so talking to an NPC or picking up a key is another interactable, not new input code.
- `EventBus` topics already published by today's features: `door_toggled`, `pickup_collected`, `all_pickups_collected`, `chunk_changed`. Tasks, scares and sound hang off the same bus.
- `queries.line_of_sight` and `queries.reachable` for future AI.
- `AudioService` with a silent default.
- A written note listing the open design questions for the NPC and shapeshifter game, to settle before building it.

## Calls I made (correct any of these)

- The original file stays in the folder untouched, as the reference for comparison.
- Chunk size 32, window 3x3, tunable in `level.json`.
- Tests use pytest (a development-only dependency).
- Verification: I run the old and new game headless with the same scripted inputs and compare frames pixel for pixel, and compare frame time. Random seeding order is preserved to make that possible.
- The folder is not a git repository and I cannot run git on your computer from here, so nothing is committed; you can `git init` whenever you like.
- I build and test in my workspace, then copy the finished tree into your folder.

## Left to the builder

Exact component fields, query caching strategy, sprite cache bucket sizes, test file breakdown, and the order of migration steps (covered in the implementation plan).
