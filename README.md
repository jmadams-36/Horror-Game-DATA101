# Facility Raycaster 2.5D

A first-person horror game in a dark facility, drawn by a DDA column raycaster in pure
pygame. You send three colleagues out to work. Sometimes what knocks on the office door
afterwards is not the colleague you sent.

`raycaster_game_facility.py` is the original single-file walkabout, kept untouched as the
drawing reference: `levels/facility` still renders the same frames as it does.

## Run

    pip install pygame-ce        (or pygame; Python 3.10 or newer)
    python main.py

| Key | Does |
|---|---|
| W/S or arrows, A/D | move, strafe |
| mouse or Left/Right | turn |
| Shift | sprint |
| E | interact: talk, doors, machines, the checklist, answer a knock |
| F | flashlight on/off |
| Q (hold) | clipboard: who is out on what, and what is left |
| 1-5 or mouse click | pick an option in a text box |
| left click | fire (only during an attack in the office) |
| R | restart after winning or losing |
| Esc | quit |

## The rules

1. 21 tasks: 15 for the NPCs (5 each), 5 machines and 1 inventory check for you. When all
   are done the exit at the east end unlocks; walk through it to win.
2. Talk to an NPC to send them on their next job. They are gone for 45 seconds, then knock.
   Knocks only come while you are in the office with the door shut; otherwise they wait.
3. Press E on the office door to answer. Ask who it is, what they were doing, or to repeat
   it, then let them in or send them away.
4. The thing that imitates them always opens with "Let me in, there's something out here."
   A real colleague says that a third of the time. It gives itself away with one or two of:
   a slightly misspelt name, the wrong task, a repeated word. Each shows on one question.
5. Let a real one in: the task counts. Send away a real one who greeted you normally: they
   go back out for another 45 seconds. Send away a real one who was frightened: they die and
   their tasks pass to the others. If the last one dies with NPC tasks left, you lose.
6. Send the imposter away and it returns to the halls. Let it in and it attacks: hit its
   three lights with the handgun in 5 seconds (one second less each time, never under 2,
   6 rounds). Succeed and it flees; fail and you lose.
7. The chance of an imposter is 10% plus 5% per NPC task done, up to 50%. While it is at
   the door everyone else is held back, then arrives 10 seconds apart.
8. Machines: a marker sweeps a bar; press E inside the green zone three times. A miss makes
   a noise that draws the monster, and you can try again.
9. The halls are black. Without the flashlight you see about 2 tiles; with it, a cone out
   to about 10. The monster in the halls comes for your light if it can see it within 10
   tiles; in the dark it walks its rounds. If it reaches you outside the office, you lose.
10. There is no sound yet: knocks and noises appear as text in the top-left corner.

Every number above is a field of `GameplayConfig` in `facility/config.py`.

## Test

    pip install pytest
    python -m pytest tests                       # everything (about 90 seconds)
    python -m pytest tests --deselect tests/test_golden.py     # skip the frame comparison
    python tests/golden/bench.py                 # frame time, original vs this version

`tests/test_golden.py` replays scripted input through the original file and through this
package and requires every frame to be identical. Run it after touching the renderer.

## Layout

    main.py                 launcher
    facility/
      config.py             settings (frozen dataclasses)
      game.py               window, renderers, frame loop
      simulation.py         the world without drawing: entities, systems, update order
      events.py             event bus and event types
      input.py              keys and mouse -> InputState
      audio.py              AudioService interface, silent by default
      gameplay.py           wires the game rules into the simulation (levels with `entities`)
      ecs/                  registry, spatial grid, components
      world/                tiles, chunked level, loader, active window, queries,
                            placements (the `entities` list), pathfinding
      systems/              player control, movement, streaming, doors, interaction, pickups,
                            spawning, and one file per game rule (below)
      render/               lighting, textures, backdrop, raycaster, sprites, actors (code-drawn art)
      ui/                   HUD, minimap, text box, clipboard, machine bar
    levels/station/         the game: level.json + chunks/ + grid.txt
    levels/facility/        the original walkabout level (frame-comparison tests)
    tools/level_tool.py     edit a level as one text grid
    tests/

## Where each rule lives

| Rule | File |
|---|---|
| Task list, exit lock, win/lose state, notices | `systems/objectives.py` |
| Text box contents and choices | `systems/dialogue.py` (drawn by `ui/textbox.py`) |
| Sending NPCs, the 45-second trip | `systems/npc_tasks.py` |
| Knocks, the queue, let in / send away | `systems/door_encounter.py` |
| Replacement chance and the tells | `systems/imposter.py` |
| Machines and the checklist | `systems/machines.py` |
| The attack | `systems/attack.py` |
| The roaming monster | `systems/monster.py` |
| Flashlight and office light | `systems/light.py`, `render/lighting.py` |

They talk through the event bus (`TaskCompleted`, `NpcSent`, `NpcDied`, `NoiseMade`,
`ImposterArrived`, `ImposterDismissed`, `GameWon`, `GameLost`, `Notice`), and
`facility/gameplay.py` is the only place that knows all of them.

## Placing things

Gameplay objects are listed under `entities` in `levels/station/level.json`, not in code:

    {"type": "npc", "name": "Mara", "x": 3.0, "y": 21.5, "tasks": [five task names]}
    {"type": "machine", "id": "m1", "x": 3.5, "y": 8.5}
    {"type": "checklist", "x": 33.0, "y": 3.5}
    {"type": "office", "rect": [x0, y0, x1, y1], "door": [tx, ty]}
    {"type": "exit", "door": [tx, ty], "rect": [x0, y0, x1, y1]}
    {"type": "waypoint", "x": 9.0, "y": 9.0}          (the monster's patrol stops)

A level needs exactly 3 NPCs with 5 tasks each, 5 machines, 1 checklist, 1 office, 1 exit
and at least 2 waypoints; the game says what is wrong otherwise. `"lighting": "dark"` turns
on the flashlight lighting. Keep a game level within 64x64 tiles so the monster can see
and walk the whole map. To edit the map, change `levels/station/grid.txt` and run
`python tools/level_tool.py split levels/station/grid.txt levels/station`.

NPCs, portraits, the creature and the machines are drawn in code in
`facility/render/actors.py`; return a loaded image from `ActorArt` under the same key to
replace one.

## How it stays fast as it grows

- The ray loop reads flat typed arrays from the `ActiveWindow`: the 3x3 chunks around the
  player, rebuilt only when the player crosses a chunk border. Frame cost and memory do not
  depend on how large the level is.
- Chunks load from disk on demand and sit in a bounded cache.
- Entities are found through a spatial grid, so doors, pickups and sprites cost by how many
  are near the player, not how many exist.
- Doors cost nothing while they are not moving.
- Scaled, fog-tinted sprites are cached.

## Extending

**A new tile type.** Add an entry to `legend` in `levels/<name>/level.json`:

    "w": {"kind": "floor", "floor": "water", "roof": false}
    "7": {"kind": "wall", "texture": "rust"}

and name its material under `floors` (a colour, or `null` for bare ground) or `textures`.
Floor entries also take `height`, `spawnable` and `map_color`.

**A new wall texture.** Write a generator in `facility/render/textures.py` (or any module
you import) and refer to it from `textures` in `level.json`:

    @register("rust")
    def make_rust(size, rng): ...

**Editing the map.** Chunks are awkward to edit by hand, so:

    python tools/level_tool.py join  levels/facility grid.txt
    (edit grid.txt)
    python tools/level_tool.py split grid.txt levels/facility

The loader checks the map on start-up and says what is wrong (unknown character, ragged
row, open border, spawn inside a wall).

**A new level.** Copy `levels/station`, edit it, and pass its folder to `Game`.

**A new kind of thing in the world.** Create an entity with components
(`facility/ecs/components.py`, or new dataclasses of your own):

    registry.create(Position(x, y, floor), Sprite(surface), Interactable("talk"))

**A new rule.** Write a class with `update(dt)` and add it with `Simulation.add_system`.
React to other systems through the event bus instead of importing them.

**Something the player can use with E.** Give it an `Interactable("kind")` and register a
handler with `interaction.register("kind", handler)`; the handler supplies the on-screen
prompt and the effect. Doors work this way.

**Different lighting.** `facility/render/lighting.py` has `DistanceFog` (the original level)
and `Flashlight` (the game); a level picks one with its `lighting` key.

## Known behaviour carried over from the original

After dropping off a ledge (the deck edge, or sideways off the stairs) the original game
refuses every further move, so the player is stuck. This version behaves the same by
default so that it matches the original exactly. Setting `ledge_escape=True` in
`WorldConfig` (`facility/config.py`) fixes it.
