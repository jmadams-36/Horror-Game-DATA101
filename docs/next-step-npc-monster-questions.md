# Next step: NPCs, tasks and the shapeshifter

What you described, for reference: three NPCs the player sends to do tasks in the facility.
A shapeshifter can take an NPC's place after they leave on a task. A replaced NPC shows
signs in their looks and speech when they return. The entity asks to be alone with the
player; if the player accepts, it attacks, and a handgun scares it off. Completing the tasks
lets the player leave the facility and finish the game. NPCs speak through a text box.

## What is already in place

| Need | Where |
|---|---|
| NPC, task, dialogue, disguise, weapon, health data | `facility/ecs/slots.py` |
| Talking to someone with E | `Interactable("talk")` + a handler registered on `InteractionSystem` |
| Reacting to events (task done, door opened) | `facility/events.py` |
| Can X see Y, can X walk to Y | `WorldQueries.line_of_sight`, `reachable_tiles` |
| NPCs drawn in the world | `Sprite` component, drawn by `SpriteRenderer` |
| Sound hooks | `facility/audio.py` |
| Flashlight or darker lighting | `facility/render/lighting.py` |

## Decisions to make before building

1. **Tasks.** What are the tasks (restore power, fetch a keycard, unlock a wing)? How many
   must be completed to open the exit, and can a task fail?
2. **Sending an NPC.** How does the player assign a task: a menu in the text box, or by
   pointing at a place? Can two NPCs be away at once?
3. **Off-screen time.** While an NPC is away, do they physically walk there (the player
   could follow and watch), or do they disappear and return after a timer? Physical movement
   needs pathfinding; note that collision data only exists near the player, so far-away NPCs
   are best advanced by a timer or along a precomputed path.
4. **When replacement happens.** A fixed chance per task, rising over time, or scripted for
   certain tasks? Can more than one NPC be replaced? What happened to the real one?
5. **The tells.** Which visual signs (palette shift, wrong eye colour, no hover bob, a
   flicker) and which speech signs (wrong name, repeated words, too formal)? Always present
   or only some of the time? This decides how hard the game is.
6. **"Can we be alone?"** When does the entity ask, and what does accepting mean in the
   world (it leads you to a room, the others leave)? What happens if the player refuses,
   and can the player accuse an NPC?
7. **The attack and the handgun.** Is it real-time aiming in first person or a timed prompt?
   How much ammunition? What does "scared off" mean: gone for good, back later in another
   shape, or is the replaced NPC lost?
8. **Losing and winning.** Does a successful attack end the game or cost health? Is the exit
   a door on the map, and what does the ending show?
9. **The text box.** Portrait and name, typewriter text, choices, and whether the game
   pauses while it is open.
10. **The orbs.** Keep them as collectibles, turn them into task items, or remove them?

## Suggested build order

1. Text box UI and a talk handler for one stationary NPC.
2. Task assignment and off-screen completion by timer; exit unlocks when tasks are done.
3. Replacement and tells.
4. The "alone" request, the attack and the handgun.
5. Sound and lighting passes.
