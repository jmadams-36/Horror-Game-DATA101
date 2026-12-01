# Facility horror game: design

Date: 2026-11-16
Status: awaiting David's approval
Builds on: `2026-11-16-ecs-restructure-design.md` (done)

## Intent

Turn the walkable facility into the game: a dark building, three colleagues you send out to
work, and something that sometimes comes back wearing one of them. You win by getting all
21 tasks done and leaving. You lose by letting the wrong one in and missing your shots, or
by being caught in the halls.

Lines marked **(David)** are your decisions. Lines marked **(my call)** are gaps I filled;
correct any of them.

## The loop

1. You start in your office with three NPCs. The facility is nearly black.
2. You talk to an NPC and send them on a job. They walk out of the office and vanish.
3. While they are gone you can go out with a flashlight to fix machines and tick the
   inventory box, or stay in the office.
4. After 45 seconds someone knocks. You talk through the closed door and decide: let in or
   send away.
5. Repeat until all 21 tasks are done. The exit door unlocks. Walk through it to win.

## Tasks

- **(David)** 21 tasks: 15 NPC tasks, 5 machines, 1 inventory check. All must be done.
- **(David)** NPC tasks take 45 seconds and cannot fail. Each NPC owns 5; one task per trip.
  All three NPCs may be away at once.
- **(David)** Machines: a timing check. A marker sweeps a bar; press E inside the zone 3
  times. A miss fails the attempt, makes a noise that draws the roaming monster to the
  machine, and you can retry.
- **(David)** Inventory: walk into the inventory room and interact with the checklist.
- **(my call)** The 15 NPC tasks get short names ("Reset breaker C", "Drain pump 2") so the
  "wrong task" tell has something to get wrong. A clipboard panel (hold Q) lists who is out
  on what and what is left.

## NPCs and the door

- **(David)** Interacting with an NPC opens a text box with an option to send them on a job.
- **(David)** They disappear after leaving the office and come back by knocking on the
  office door and asking to come in.
- **(David)** The entity always opens with a line like "Let me in, there's something out
  here." A real NPC opens with that same line 33% of the time; otherwise a normal greeting.
- **(David)** You can then talk through the door. Choices: let in, or send away.
  - Let in a real NPC: they come in and the task counts.
  - Let in the entity: it attacks (see The attack).
  - Send away the entity: it leaves to roam the halls.
  - Send away a real NPC who gave a normal greeting: the task does not count; they go back
    out for another 45 seconds (with another chance of being replaced).
  - Send away a real NPC who gave the frightened line: they die. Their remaining tasks are
    handed to another NPC.
- **(my call)** If the last living NPC dies while NPC tasks remain, the game is lost, since
  the exit could never open.
- **(my call)** Reallocated tasks go to the living NPC with the fewest remaining.
- **(my call)** Knocks only happen while you are inside the office with the door shut.
  NPCs who finish while you are out wait and knock once you are back.
- **(my call)** Through the door you can ask three things, in any order, as often as you
  like: "Who is it?", "What were you doing?", "Say that again." Time keeps running.

## Replacement

- **(David)** The chance rises over time and is the same for every task. Only one NPC is
  replaced at a time.
- **(David)** While the imposter is at the door, every other returning NPC is held back.
  Once you finish with the imposter, those waiting arrive at 10-second intervals.
- **(David)** NPCs are not lost to the monster. **(my call)** The replaced NPC finishes
  their task and returns for real after the imposter has been dealt with; the task counts
  when the real one is let in.
- **(my call)** Chance per return: 10%, plus 5% for each NPC task completed so far, capped
  at 50%. No replacement while the monster is already posing.

## Tells

- **(David)** The imposter looks exactly like the NPC. The creature hangs behind and above
  the body like an anglerfish lure or a marionette, and can only be seen in a flashlight
  beam.
- **(David)** Speech tells: repeated words, a slightly misspelt name, naming the wrong task.
  One or two per encounter, never all three.
- **(my call)** Each tell is tied to one question: the name tell shows on "Who is it?", the
  task tell on "What were you doing?", the repetition on any answer. So an imposter with one
  tell can be missed if you only ask one question.

## The attack

- **(David)** The handgun exists only in the office. Outside you have only the flashlight.
- **(David)** Real-time aiming. Hit three spots on the monster within 5 seconds, less
  1 second for each time it has been let in before. Success scares it off: it goes back to
  roaming and may pose as an NPC again. Failure is game over.
- **(my call)** Aiming is the normal mouse-look; left click fires at the crosshair. The three
  spots glow on the creature and are spread so you must move your aim.
- **(my call)** The time limit never drops below 2 seconds. 6 rounds per encounter.

## The roaming monster

- **(David)** When not posing, it walks the hallways. It is drawn to you only if your light
  is on. Being caught is game over.
- **(my call)** F toggles the flashlight. With it off you see about 2 tiles; with it on, a
  cone ahead out to about 10.
- **(my call)** It patrols between hallway waypoints at half your walking speed. If your
  light is on and it has a clear line to you within 10 tiles, it chases at a speed between
  your walk and your sprint. Light off: it goes to where it last saw you, then resumes.
- **(my call)** It never enters the office on its own. The office is lit and safe unless
  you let the imposter in.

## Winning, losing, text box

- **(David)** The exit is a door on the map that opens only when every task is done; going
  through it wins. Failing the shots, or being caught in a hallway, loses.
- **(David)** Text box: portrait and name, typewriter text, clickable options. The game does
  not pause.
- **(my call)** While a text box with options is open the mouse cursor is released for
  clicking, and number keys 1-4 also pick. Mouse-look returns when it closes.
- **(my call)** Win and lose screens offer R to restart.
- **(David)** Orbs are removed.

## The map

- **(David)** A new purpose-built level.
- **(my call)** About 64x48 tiles, all indoors: the office near the middle of the west side,
  a ring of hallways with two cross-corridors (so there is always a second way round the
  monster), five machine rooms at the far ends, the inventory room off the north hall, and
  the exit at the east end. It stays editable with `tools/level_tool.py`.
- **(my call)** Placed things (NPC start spots, machines, checklist, office area, exit,
  patrol waypoints) are listed in `level.json`, not in code.
- The old `levels/facility` stays for the frame-comparison tests only.

## Not in this step

- Sound. Knocks and noises are shown as on-screen text. The audio interface is there for later.
- Drawn art. NPCs, portraits and the creature are generated in code like the textures, and
  can be swapped for images later.
- Saving, difficulty settings, a menu.

## How it is built

New components and systems on the existing structure; no existing system is rewritten.

| Piece | Where |
|---|---|
| Darkness and flashlight | a second lighting model in `render/lighting.py`, plus lit/dark floor strips |
| Text box | `ui/textbox.py`, fed by a `DialogueSystem` |
| NPC send / away / return queue | `systems/npc_tasks.py` |
| Door conversation, imposter, tells | `systems/door_encounter.py`, `systems/imposter.py` |
| Machines and checklist | `systems/machines.py`, registered as interaction handlers |
| Roaming monster | `systems/monster.py` using `WorldQueries.line_of_sight` and tile pathfinding |
| Attack | `systems/attack.py` |
| Game state (playing, won, lost) | `systems/objectives.py` listening on the event bus |
| Level placements | `world/loader.py` reads an `entities` list |

All timings and chances above live in one `GameplayConfig`.

## Approaches considered

1. **Everything at once.** One large change; nothing playable until the end, and bugs in
   five systems arrive together.
2. **Playable milestones (chosen).** Five steps, each of which runs and is tested before the
   next starts:
   1. New map, darkness, flashlight, office, locked exit, orbs out.
   2. Text box, sending NPCs, returns at the door (no imposter yet), task counting, winning.
   3. Machines and the inventory check.
   4. Replacement, tells, send-away rules, the attack, losing.
   5. The roaming monster and its light rule.
3. **Script-driven.** Put the rules in data files. More flexible later, but far more
   machinery than one game with fixed rules needs.

## Testing

Every rule above gets a test that runs without a window: timers, the 33% line, the queue and
its 10-second spacing, reallocation on death, the one-or-two tells rule, the shrinking shot
timer, light attraction, win and lose. Random rolls use a seeded generator so tests are
exact.
