import argparse
from pathlib import Path

from autozombie.app import main
from autozombie.device import DeviceError
from autozombie.limits import parse_attack_limit, parse_join_limit, parse_refill_limit
from autozombie.paths import ROOT, prepare_runtime_files

parser = argparse.ArgumentParser(description="AutoZombie for BlueStacks. Without options, opens the start window.")
parser.add_argument("--workbench", action="store_true", help="Open the developer workbench (templates, simulation, training)")
parser.add_argument("--rally", action="store_true", help="Open the rally teaching window")
parser.add_argument("--workflow", action="store_true", help="Open the read-only attack workflow")
parser.add_argument("--zoom", action="store_true", help="Open manual BlueStacks map zoom controls")
parser.add_argument("--image", help="Open a saved screenshot on startup")
parser.add_argument("--train-screens", action="store_true", help="Train and evaluate reviewed local screen images without starting the UI")
parser.add_argument("--agent", action="store_true", help="Run the session agent (sends real clicks)")
parser.add_argument("--mode", choices=("goldies", "rallies", "both"), default="both", help="Agent mode")
parser.add_argument("--max-attacks", type=parse_attack_limit, default=None, help="Attack count 0–100 or unlimited (default: unlimited)")
parser.add_argument("--max-refills", type=parse_refill_limit, default=5, help="Stamina refill count or unlimited (free claim / 10 / 50 items)")
parser.add_argument("--serial", help="ADB device ID for --agent")
parser.add_argument("--background", action="store_true", help="Send game input over ADB without using the Windows mouse or keyboard")
parser.add_argument("--minutes", type=float, help="Session length: 120–360 for rally modes (default: 120); up to 360 for goldies (default: 30)")
parser.add_argument("--max-joins", type=parse_join_limit, help="Positive join count or unlimited (default: unlimited)")
parser.add_argument("--pacing-config", type=Path, help="Activity rhythm JSON file (default: configs/pacing.json)")
args = parser.parse_args()
if args.background and not args.agent:
    parser.error("--background requires --agent.")
if args.agent and not args.serial:
    parser.error("--agent requires an ADB device ID via --serial.")
prepare_runtime_files()
if args.agent:
    try:
        from autozombie.agent import Agent
        runner = Agent(args.serial, args.mode, args.minutes, args.max_joins, args.max_attacks,
                       max_refills=args.max_refills, pacing_config=args.pacing_config, background=args.background)
        runner.run()
    except DeviceError as exc:
        parser.exit(1, f"ADB error: {exc}\n")
    except KeyboardInterrupt:
        parser.exit(130, "Startup stopped with Ctrl+C.\n")
elif args.train_screens:
    from autozombie.screen_model import train_screen_model
    report = train_screen_model(ROOT)
    print(f"Training images: {report['training_count']}; evaluation: {report['correct']}/{report['evaluation_count']}; model: data/models/screens.npz")
elif args.workbench or args.rally or args.workflow or args.zoom or args.image:
    main(open_rally=args.rally, open_workflow=args.workflow, open_zoom=args.zoom, image_path=args.image)
else:
    from autozombie.launcher import main as launcher
    launcher()
