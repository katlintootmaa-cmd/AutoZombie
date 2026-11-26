# AutoZombie development plan

## Architecture and release plan

- **Python and Tkinter** provide the desktop app, command line and workflows.
- **BlueStacks and Android Debug Bridge (ADB)** find the emulator, capture frames and send background input.
- **OpenCV, Pillow and NumPy** support template matching, image display and local screen classification.
- **JSON and JSONL** store session settings and event logs.
- **PowerShell and `unittest`** handle setup and automated tests.

Image analysis, decision logic and emulator input are separate. A recorded sequence can be used to test detection and decisions without an emulator.

### Milestones

1. Fix the supported game view and collect samples of the world map, target details, squad selection, march queue and rallies. Include lookalikes such as gold mines and occupied targets.
2. Calibrate templates and evaluate screen, target and march clock detection on images from separate playthroughs.
3. Replay hunting and rally workflows on recorded frames. Test unexpected screens, stale frames, duplicate commands, pop-ups and interrupted ADB connections.
4. Test hunt and rally modes separately in a supported BlueStacks setup. Compare dispatched commands with visible outcomes and test interruption.
5. Repeat reliability checks in a longer session. Document supported settings, startup and known limitations.

### Release criteria

- Follow the guide on a fresh Windows setup and capture a 720 × 1280 PNG from the user's selected BlueStacks device.
- Correctly classify at least 95% of supported screens in an independent evaluation set. The evaluation set's ordinary zombies, gold mines and occupied targets must yield zero attack proposals.
- Replay recorded screenshots and display each proposed step and reason while sending zero input to the emulator.
- In a supervised device trial, each confirmed attack corresponds to a new outgoing march by the same squad. A pending or unconfirmed March command is never repeated. Rally joins require an open slot and a squad within the configured march limit.
- After a connection interruption or ambiguous screen, suspend actions until a fresh, suitable frame is available. User interruption ends the session and the log gives the reason.
- Automated tests pass. Device trial results and known limitations are documented.

## 1. Objective and scope

Drafted November 13, 2026.

The user chose a Windows Android emulator. The first workflow finds and attacks Golden Zombies on the map.

The first version supports one emulator, one account and one selected squad at a fixed zoom level, resolution and game language. Training expanded to include Golden Zombie and Zombie Boss rally joins. The user added Zombie Boss on November 13, 2026.

Map hunting and joining rallies are separate workflows. Attacking other players is outside the initial scope. Replenishing stamina is the sole exception for purchases or automated item use.

The user allows 10- and 50-stamina items down to a reserve of zero. A diamond purchase may cost exactly 300 or 500. Use items first, in amounts needed for the next action. Any other price or an unreadable price blocks the purchase. After each refill, verify the result and reread the item inventory, price and stamina. Wait for a pending transaction to resolve before taking another action. The rules are in `configs/stamina.json` and `autozombie/stamina.py`. Integration with screen recognition and live actions was planned at this stage.

The first rally training implementation collects manually labeled screenshots and trains a local screen-stage classifier. Training and evaluation use separate sessions and unique images. The model is saved with an evaluation report. This stage sends zero rally join commands.

The planned rally workflow is list → verify target → check availability → select squad → dispatch → verify the join. Before adding commands, confirm the Golden Zombie type, allowed level, open slot and remaining time, squad availability and stamina spent on actual screenshots. Skip rally types other than Golden Zombie and Zombie Boss, full or expired rallies and unknown screens.

Confirm the technical connection and exact game flow in the emulator. At this stage the Golden Zombie search controls, attack cost and squad availability display still needed verification.

## 3. Architecture decision

Combine image recognition, text reading and a state machine. The first prototype runs without an LLM. A vision-capable model could be added if a later need is established.

    Emulator → screenshot → detection → structured observation
        → state machine → action rule check → action
        → fresh screenshot → outcome verification → log

| Component | Responsibility |
| --- | --- |
| Device adapter | ADB connection to a specific device ID, screenshots, taps and drags |
| Detection | Screen state, buttons, target type and level, stamina and squad status |
| Decision logic | Choose the next permitted step from the observation |
| Action checks | Check limits, fresh frame, correct device and authorized screen and action |
| Runner | Issue one action at a time and verify its outcome before issuing another |
| Logging | Record observation, reason, action, outcome and a screenshot on error |

OpenCV template matching is a starting point for stable buttons and icons. Assess zombie detection on real images, since animations, scenery and scale changes may call for a different approach. Use OCR on the necessary numeric fields. Add an object detection model if simpler methods fail to meet the measured quality target.

An LLM could later describe unknown screens and diagnose failures. Its output must match the schema and pass the same action rules. In the first version an unknown screen pauses the workflow. Treat on-screen text as data. An LLM cannot change the action restrictions or run arbitrary shell commands. Crop irrelevant chat and account details from any screenshots sent to a cloud service.

## 4. First-version game flow

1. Check the device ID, resolution and recognized map view.
2. Find a target. Use the game's Golden Zombie search if available. Otherwise, check a limited map area systematically.
3. Open the target details and verify the target type and allowed level.
4. Check the selected squad's readiness and read stamina from a fresh frame.
5. Confirm that stamina after the known attack cost will stay above the reserve.
6. Dispatch once and check the next screen for evidence of a march.
7. Wait for the squad to become available. A tap alone does not establish a successful attack.
8. Record success only with visible confirmation. Otherwise, record the result as unknown.
9. Repeat up to the time, attack or stamina limit.

States are MAP → TARGET_DETAILS → PRECHECK → DISPATCH → VERIFY → WAIT → MAP. Each state has a timeout and an expected next screen. An unknown state leads to PAUSED and a failed connection leads to STOPPED. After a timeout, check for an outgoing march before taking another action. Track visited map areas and limit search time and distance.

## 5. Technologies

- Python for the prototype, image processing and state machine.
- Android SDK Platform-Tools / ADB for emulator screenshots and input.
- OpenCV for screen regions, template matching and visualizing detections.
- An OCR library selected after testing the game's font and number fields.
- Pydantic for validating observations, settings and permitted actions.
- pytest for detection and state machine tests on saved images.
- JSONL for the first-version event log. A database can wait.

Pin dependencies after checking the environment. Consider a web UI, custom model training and a multi-agent system later if needed.

## 6. Development phases and acceptance criteria

### A. Environment and manual workflow

Identify the emulator, ADB availability, game language and resolution. Describe one successful and one unsuccessful manual attack and collect screenshots. Start with roughly 30–50 labeled images, including ordinary zombies, player bases, levels above the limit, busy squads, insufficient stamina, pop-ups and a disconnected device.

Completion requires documented inputs, screen states and visible success indicators.

### B. Detection on recorded images

Build an analysis command that marks detected objects and emits an observation. Use separate development and evaluation sets. Keep adjacent frames from one recording together. Include different backgrounds and animation phases.

Completion requires zero incorrect attack proposals and at least 95% correct classification of known supported screens on the separate set. Unknown or ambiguous images pause the workflow. A small dataset establishes initial prototype suitability. Broader reliability needs more evaluation data.

### C. State machine and simulation

Build replay from recorded frame sequences and a dry run that logs actions without touching the device. Cover stamina limits, missing OCR results, stale frames, duplicate commands, pop-ups and lost connections.

Completion requires known failure cases to stop the workflow, with every decision reason recorded.

### D. Supervised device trial

Once account testing conditions are resolved, take one step at a time, followed by a supervised run of up to ten attacks. Measure detection errors, confirmed attacks, decision latency and stamina used.

Completion requires visible confirmation for each attack, zero disallowed purchases or actions, and interruption that stops further actions. Stamina purchases are limited to the exception above. Test higher prices, unknown prices and duplicate transactions separately. Ten attempts are an initial check. Unsupervised operation needs further validation.

### E. Targeted improvements

Use failure logs to decide whether better OCR, object detection or an LLM is needed. Compare accuracy, latency and cost on the same separate evaluation set. Repeat relevant checks after game version or layout changes.

## 7. Reliability and data rules

- Default to a dry run. Use one runner per device.
- Require an explicit device ID.
- A stop button, stop key or manual intervention blocks further actions.
- Check a fresh frame and expected screen before each action.
- Pause if geometry or zoom changes unexpectedly.
- Configure permitted zombie levels, squad, stamina reserve, session duration and attack cap before startup. Missing required settings stop startup.
- Read or verify the stamina cost before attacking. An unknown price or failed OCR blocks the attack.
- Limit premium currency to the stamina exception at exactly 300 or 500 diamonds. Use only 10- and 50-stamina items with no reserve. The desktop prototype at this stage sends no purchase or item commands.
- Limit network and timeout retries.
- Choose similarity thresholds from labeled images. Interpret scores as similarity, with no probability calibration.
- The bot needs no passwords. Keep keys in environment variables and out of logs.
- Keep raw screenshots and logs local with storage and retention limits.
- Record session settings and detection version to support reproducing errors.

## 8. Proposed file structure

    src/autozombie/
        device.py        # ADB adapter
        perception.py    # Image analysis and OCR
        state_machine.py # Permitted transitions
        policy.py        # Action constraints
        runner.py        # Startup, interruption and verification
        models.py        # Data schemas
    configs/             # Example settings
    assets/templates/    # Reviewed image templates
    tests/fixtures/      # Anonymized evaluation data
    data/                # Local images outside version control
    runs/                # Local logs outside version control

The first prototype included `device.py`, `perception.py`, `rally.py`, `rally_ui.py`, `stamina.py`, `workflow.py`, `workflow_ui.py` and the `app.py` Tkinter workbench. `workflow.py` recognized screens and tracked dry-run transitions. `assets/workflow/manifest.json` described derived crops. The tap runner and numeric recognition were still pending at that point.

Manual BlueStacks zoom was added in `zoom.py` and `zoom_ui.py`. The selected target was BlueStacks App Player 3. The controls send Ctrl + - or Ctrl + = only to a verified, focused HD-Player.exe window. Attack, purchase and item use stayed in simulation. Zoom clears the old screenshot and resets the simulation. Zombie templates still needed support for multiple scales.

The first read-only hunt workflow progressed from map to target details, proposed squad and stamina checks, then monitored a march or return. The simulator never approved dispatch. Squad state icons separated idle, attacking and returning in labeled examples. New images still needed independent evaluation.

In the first BlueStacks setup, ADB could capture screenshots but `shell input` returned “error: closed”. The game ignored clicks sent as Windows messages. Input used a real mouse click that briefly moved the cursor to the BlueStacks window.

### User rules recorded November 13, 2026

- A squad may join a rally if it is at base or its march takes at most 10 seconds (`configs/rally.json`). `autozombie/rally_join.py` reads the rally list (Zombie Boss, open slot and Refresh), selected squad, statuses and march digits. Unknown readings block joins. Templates then covered 0, 1, 2, 3, 6, 7 and 8. The threshold decision at ten seconds only required 0 and 1. There were no images for a Golden Zombie rally card template.
- The hunt goal was to use all four squads. Dispatch the squad that just finished or was closest to finishing. A returning squad goes directly to a new zombie.
- The user later asked for configurable pacing and breaks in `configs/pacing.json` and `autozombie/pacing.py`. This changed the earlier decision about randomized delays. Variable pacing alone provides no evidence of human play. At that stage defaults were a 0–3 second reaction delay, 0.12–0.32 second cycle delay, 0.06–0.12 second click hold and a 5–15 second break every 3,600–5,400 seconds. Typical sessions of two to three hours had one or two short breaks. The maximum was then 180 minutes. The default duration and action limits were retained. Long breaks occurred between cycles. Reaction delays came before a fresh frame. Time limits and held-input checks applied during pauses. Search start and turn directions were randomized, with a bounded spiral and no repeated grid cells in one search. The search toggles and 0–12 movement cap were in `configs/hunt.json`. Each direction plan was logged.

### First supervised trial on November 13, 2026

Three Golden Zombie attacks and one Zombie Boss rally join were confirmed on screen.

- Ctrl + mouse wheel zoomed the map. The wheel alone panned the map.
- The game had no Golden Zombie search. On the overview map, Golden Zombies appeared as orange-yellow spiked skulls. Shape and color checks found every golden skull in the verification image with zero false positives.
- The **March Queues** title caused the templates to detect a march even at 0/4.
- The rally list required Refresh when a new rally appeared.
- The screen model scored 48/50 on a new playthrough. The only errors were unknown menu screens.

In a five-minute recording on November 13, 2026 (`data/observe/20261113T173756/`), marches took 3–37 seconds. The user usually chose a returning squad and attacked near the defeated zombie on the zoomed-in map. Stamina came from a free Claim of 75 and twelve 10-stamina items. The user approved free and item refills for the agent and confirmed use of all four squads.

## 9. Next step in the initial plan

Identify the emulator and capture the screen sequence of a manual Golden Zombie attack. Build a prototype that analyzes a saved image, marks the target and explains whether the configured rules would allow an attack.

## Technical references

ADB documentation covers device communication and screenshot capture. [Android Debug Bridge](https://developer.android.com/tools/adb)

OpenCV documents the template matching technique. The architecture, milestones and acceptance criteria in this plan are project-specific. [OpenCV template matching](https://docs.opencv.org/4.x/d4/dc6/tutorial_py_template_matching.html)
