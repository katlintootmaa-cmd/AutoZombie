# AutoZombie as a single Windows EXE

I wrote `Build-AutoZombie.ps1` to package Python, Tkinter, image processing libraries, templates and defaults into `dist/AutoZombie.exe`. Double-clicking opens the workbench. The same command-line flags are available from PowerShell.

PyInstaller extracts application files to a temporary folder at launch. I use `%LOCALAPPDATA%\AutoZombie` for persistent data. The app copies bundled templates and settings there on the first launch. User settings persist, and new screenshots, models and logs go into the same user directory. Earlier data from the source version is in the project directory. [PyInstaller runtime information](https://www.pyinstaller.org/en/stable/runtime-information.html)

The EXE uses the same ADB discovery as the source version. It locates `HD-Adb.exe` in common BlueStacks installations and lets the user choose a device in the workbench.

In the first build environment, Tcl could not find a usable `init.tcl` and PyInstaller left out Tkinter. I added a Tcl startup probe to stop an affected build before packaging. In the regular Windows user environment, PyInstaller found and bundled the Tcl/Tk libraries.

I copied the EXE to another directory for a test. It opened the workbench and simulation, recognized the target in a saved screenshot and wrote the observation to the user directory. It kept the settings changed during the test on the next launch. In the ADB test the EXE located the BlueStacks tool and correctly reported the selected test device ID as disconnected.
