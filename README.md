# AutoZombie

AutoZombie is a Windows desktop app for *Last War: Survival*. It helps you find Golden Zombies on the BlueStacks world map, track squad marches and join Zombie Boss rallies. You can use saved game screenshots to test detection and decisions in a simulation.

## Quick start

You need Windows, the BlueStacks 5 emulator and a supported 720 × 1280 game view. To run from source, install Python 3.11 or later with Tkinter. Run these commands from the project folder.

```powershell
powershell -ExecutionPolicy Bypass -File .\Setup-AutoZombie.ps1
.\Start-AutoZombie.cmd
```

1. Open *Last War* in BlueStacks and enable **Settings → Advanced → Android Debug Bridge**.
2. AutoZombie opens a start window and finds the BlueStacks device. Click **Refresh** if the list is empty.
3. Choose **Golden Zombies**, **Rallies** or **Both**, check the session limits and click **Start**. Click **Stop** to end the session. **The agent sends input to the live game.**

The workbench for templates, attack simulation, rally training and map zoom is under **Developer tools…**. You can also open it with `python -m autozombie --workbench`.

See the [user guide](docs/user-guide.md#windows-exe) for Windows EXE build instructions.

## Guides

- The user guide covers connecting BlueStacks, creating image templates, running the simulation, rally training and zoom. [User guide](docs/user-guide.md)
- The agent guide covers hunt and rally modes, background operation and configuration. The agent sends input to the live game. [Agent guide](docs/agent.md)
- MyStyle describes the Golden Zombie hunt and how to measure its results. [MyStyle](MY_STYLE.md)

## Development

The development plan covers the architecture, milestones and release criteria. The development log records changes and test results, and the blog has longer write-ups. [Development plan](PLAN.md) · [Development log](development/log.md) · [Development blog](development/blog/README.md)

Run the automated tests from the project folder.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
