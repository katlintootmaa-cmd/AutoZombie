# MyStyle

## Hunt on the same map, with one attack per target

Run `Start-MyStyle.cmd` for a 120-minute session with unlimited attacks and stamina refills.

1. Open the normal world map at your chosen zoom level.
2. The agent checks the unoccupied Golden Zombies in the current map view. If a candidate is unsuitable, it takes a fresh screenshot and checks the next one before moving the map.
3. The first two distinct squads sent to attack in the session become the primary pair. These could be squads 3 and 4, for example. After dispatching the first squad, the agent keeps checking the same area for the second squad's target. Once both are out, it monitors the march queue.
4. When a squad's march row shows **Returning**, the agent clicks its portrait and looks nearby for the next unoccupied Golden Zombie. It checks the center view and up to eight overlapping views around it. The `hunt_local_view` event records each view's offset.
5. The other two squads become eligible after the return-route search for each squad in the primary pair. A spare squad can attack a zombie already visible while the primary pair is out.

Before clicking the map, the agent checks the level badge and the Golden Zombie's face and helmet. It skips gold mines.

The agent stays on the current world map zoom and skips occupied zombies when checking squad availability. An attack counts when the march queue confirms a new outgoing march for the same squad. The agent sends one Attack command and one March command per attempt. It remembers unconfirmed March commands to prevent duplicates and keeps the target marked when the squad begins returning.

The maximum march time in `configs/hunt.json` is 240 seconds (4 minutes). If the clock shows a longer march, the agent skips that zombie and checks other candidates in the same view. After checking the whole view, it turns clockwise if it is free to search while the primary squads are away. Before the first March command of a session, it can start a new direction from base. After that, it searches near the current area. It skips unknown targets, occupied zombies and squads that are still attacking.

The free Claim and 10- and 50-stamina items are allowed. The diamond rules allow prices of exactly 300 or 500 diamonds. The live agent currently handles free and item refills. Unlimited refills remove the count limit.

Holding a mouse button or key stops the agent. On the overview map, with the user's permission, it zooms in one step at a time until the normal world map appears. The agent stops after 12 steps if it still sees the overview map.

## Measuring the hunt

Use `--mode goldies` to measure Golden Zombie hunting on its own. The session directory, `runs/rally/<timestamp>/`, contains two sources.

- `hunt-diagnostics/events.jsonl` links each skip reason to a map crop. You can check whether a march line pointed to the detected zombie or whether a fresh screenshot failed to confirm the target. Crops for targets skipped because of march time also include the clock. The directory holds up to 120 crops per session.
- `log.jsonl` contains a `hunt_return_to_march` event for each measured interval between the first visible **Returning** status and the same squad's next confirmed Golden Zombie march. At the end of the session, `hunt_return_summary` reports measured intervals and waits still in progress.

## Comparing recorded squad selections

If the local directory `data/observe/20261113T173756/` contains the five-minute recording, run the comparison from the project root. Replay works without sending input to the game.

```powershell
.\.venv\Scripts\python.exe -m autozombie.style_replay data/observe/20261113T173756 --output runs/player-style/replay.json
```
