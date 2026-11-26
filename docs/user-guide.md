# AutoZombie user guide

[Project overview and quick start](../README.md)

## Windows EXE

After building, double-click `dist\AutoZombie.exe` on 64-bit Windows. The EXE opens the start window without a console window. The EXE includes Python, image templates and default settings. AutoZombie looks for `HD-Adb.exe` in the standard BlueStacks installation directory. Enable ADB in the emulator.

On first launch, AutoZombie creates `%LOCALAPPDATA%\AutoZombie` for templates, settings, new screenshots, models and logs. Settings persist across launches. Files from the source version stay in the project directory.

Run the build from the project root.

```powershell
powershell -ExecutionPolicy Bypass -File .\Build-AutoZombie.ps1
```

## Start window

The start window runs the agent without a terminal.

1. Select the BlueStacks device. AutoZombie selects it automatically when there is exactly one. For background mode, you can also type an address such as `127.0.0.1:5556`.
2. Choose a mode: **Golden Zombies**, **Rallies** or **Both**.
3. Check the session length and limits. Type `unlimited` to remove a limit. Fields that do not apply to the chosen mode are disabled.
4. Click **Start**. Events from the agent appear in the log under the button. Click **Stop** to end the session after the current step.

AutoZombie remembers your choices in `data/launcher.json`. Session logs are in `runs/rally/<timestamp>/`. [Agent guide](agent.md)

Click **Developer tools…** to open the workbench described below.

## Connecting BlueStacks

1. Open BlueStacks and Last War.
2. Enable **Settings → Advanced → Android Debug Bridge** in BlueStacks.
3. Click **Find devices** in AutoZombie and select the correct device ID.
4. Click **Capture screenshot**. AutoZombie saves the image in `data/captures/`.

Use **Browse…** if AutoZombie cannot locate `HD-Adb.exe`. Select a device explicitly even if there is only one in the list. Screenshot capture requires a connected, online device. If the list is empty, check the ADB setting and restart BlueStacks.

[Official BlueStacks ADB guide](https://support.bluestacks.com/hc/en-us/articles/23925869130381-How-to-enable-Android-Debug-Bridge-on-BlueStacks-5)

## Trying template detection

1. Capture a screenshot or click **Open image…**.
2. Drag a rectangle around a distinctive icon or other element.
3. Check the template preview on the right. Click **Save selection as template…**, enter a name and confirm. AutoZombie writes a PNG and its JSON metadata file to `assets/templates/`. Confirm before overwriting an existing template.
4. Open another image at the same resolution and zoom and click **Analyze**.
5. Green rectangles mark visual matches. Compare positive and negative examples before changing the default threshold of 0.90.

Use **Open template…** to reopen a template. Keep its PNG next to the JSON file with the same name. AutoZombie stores screenshots locally and writes analysis summaries to `runs/analysis.jsonl`. Archive files manually once the app reaches its 100-screenshot or roughly 5 MB log limit.

The desktop template analyzer compares images at a fixed scale. The score measures visual similarity. Check the target type and attack eligibility separately. Reading numeric levels and stamina would require additional recognition in the analyzer. The attack simulation previews the next step without issuing input. [Attack simulation](#attack-simulation)

## Golden Zombie rally training

Open **Rally training…** in the main window. Use Golden Zombie rallies for positive examples and mark other rallies as examples to skip.

1. Select **Training** and click **Start new session**.
2. Choose the stage shown in the screenshot, such as the rally list, Golden Zombie details, another rally, squad selection, a confirmed or blocked join, or another screen.
3. Click **Capture and save from device**. Select the correct device ID in the main window first. To use a saved screenshot, open it in the main window and click **Save main window image**.
4. Perform the steps in the game manually and capture varied examples. Aim for 10–20 varied images per stage. Training requires at least two distinct images per stage for at least two stages.
5. Play through a separate rally manually. Select **Evaluation**, start a new session and label its images. Keep adjacent screenshots from the same playthrough in one dataset.
6. Click **Train and evaluate**. AutoZombie writes the model and JSON report to `data/models/`.
7. Put a new screenshot in the main window and click **Identify stage in main window**.

The local model uses terrain-normalized screenshots and march queue features, like the screen model. It fits multiclass ridge regression on the CPU and returns **Other screen / loading** for unfamiliar or ambiguous images. [Labeling and evaluation results from November 13, 2026](../development/log.md#2026-11-13)

The user approved both Golden Zombie and Zombie Boss rallies as eligible targets. The rule in `configs/rally.json` allows a squad at base or one with a march time of at most 10 seconds. `autozombie/rally_join.py` reads the selected squad, squad statuses (zzz / ↩ / ✕) and march clock. If the selected squad is ineligible, it proposes a squad at base. The anonymized test screenshots are in `tests/fixtures/rally/` and the templates are in `assets/rally/`. They came from the same images used in those tests, so verify on new images as well. In the recorded stamina window, buying 100 stamina raised the price from 500 to 1,000 diamonds. The rules exclude that price.

Rally training identifies the screen stage. Check the target level, open slots, stamina and squad eligibility separately. The training window sends no join commands. See the agent guide for live rally mode. [Agent guide](agent.md)

Examples are stored in `data/rally/`. The dataset split is fixed when a session starts. Duplicate images and copying training images to evaluation are disallowed. The limit is 500 images. Archive files manually when needed. The report lists the stages trained and the evaluation results. For broader reliability estimates, collect more examples and cover the missing stages.

## Attack simulation

Open **Attack simulation…**. The simulator loads its small templates from `assets/workflow/` automatically.

1. Open an image or select a connected BlueStacks device in the main window.
2. Select a squad from 1 to 4 in the simulation window.
3. Click **Analyze main window image** or **Capture from device and analyze**.
4. Review the detected screen, squad statuses, proposed step and remaining checks.
5. Perform the next step in the game yourself and analyze a fresh screenshot. Click **Start new simulation** when starting at a different point or when the screenshot sequence has gaps.

**Review saved screenshots** processes PNG files in `data/captures/` in filename order and writes `runs/workflow/replay.json`. The most recent individual observation is in `runs/workflow/last-observation.json`. The replay may skip steps between captures. Independent evaluation requires a separate dataset.

Supported screens include the world map, target details, squad selection, the stamina window, a march underway and a returning squad. Idle (zzz), swords and returning icons are detected independently of squad portraits. If the preferred squad is busy, the simulator proposes waiting.

Repeated images leave the simulation on the same step. An unexpected screen sequence pauses the session until a new simulation starts. Wait for an idle status to confirm availability and verify the battle result separately.

The simulation sends zero input to the game. It supports 720 × 1280 at the layout and zoom shown in the samples. Target type and level, stamina, price and the actual selected squad still need manual verification, including when the simulator finds **March**. Current zombie templates cover a subset of animations and backgrounds. On the overview map, shape and orange skull color distinguish candidates from red skulls. Read the level separately from the icon match.

### Trained screen model

The simulator can also use a locally trained model in `data/models/screens.npz`. Labeled images and the training/evaluation split are recorded in `data/screen-training/labels.json`. Each playthrough belongs to one split.

The model uses a downsampled screenshot with normalized terrain colors, the march queue status line (**Returning** or the player name) and the queue counter (0/4 or 1/4). The window shows whether the model agrees with the templates.

Retrain after labeling new images.

```powershell
.\.venv\Scripts\python.exe -m autozombie --train-screens
```

Feature version 3 scored 15/15 on separate evaluation playthroughs and 41/45 in playthrough-based cross-validation. Feature selection used the same small datasets, so these figures are optimistic. The `map`, `map_overview` and `unknown` classes lack separate evaluation images. Treat the model result as an advisory screen classification.

Open the simulation directly from the command line.

```powershell
.\.venv\Scripts\python.exe -m autozombie --workflow
```

## BlueStacks map zoom

Open **Map zoom + / −…**. The preferred window title is **BlueStacks App Player 3** in `configs/zoom.json`. Select a different window explicitly when needed.

1. Open the world map in BlueStacks.
2. Click **Find windows** in the zoom window and verify your selection.
3. Click **− Zoom out** or **+ Zoom in**.
4. Capture a new screenshot in the main window and start a new simulation if needed.

These buttons act on the live game. Each click sends one BlueStacks zoom shortcut. Use `Ctrl + -` to zoom out and `Ctrl + =` to zoom in. The emulator's game controls must support those shortcuts. AutoZombie verifies the window process and focus before sending input. Release Ctrl, Shift, Alt and the Windows key before using the buttons.

Changing the zoom clears the old screenshot and resets the simulation. The ADB device and zoom window are selected separately. Check that both refer to the same emulator. You may need new zombie templates at the new zoom level.

`runs/zoom/last-command.json` records when the shortcut was sent. Verify the zoom visually in the game. The first automated live-window attempt stopped when the window failed to get focus, before sending any keys. The zoom button still needed a manual trial at that stage. [BlueStacks zoom shortcuts](https://www.bluestacks.com/features/game-controls.html) · [Advanced BlueStacks key controls](https://support.bluestacks.com/hc/en-us/articles/360058638032-Advanced-settings-for-key-controls-in-BlueStacks-5)

Open the zoom window from the command line.

```powershell
.\.venv\Scripts\python.exe -m autozombie --zoom
```
