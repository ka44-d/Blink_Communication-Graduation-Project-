"""
Run the Blink CV from inside the repo folder.

  python run_cv.py              -> normal mode (preview window + sends events to ws://127.0.0.1:8000/ws)
  python run_cv.py --diagnose   -> preview window only, nothing is sent (use it to test camera/calibration)
  python run_cv.py --no-preview -> sends events without the preview window

Why this file exists: the code is a package with relative imports named
"blink_communication_grad_project", but this folder name has dashes, so it
cannot be imported directly. This script loads the folder under the right name.
"""
import argparse
import importlib.util
import sys
from pathlib import Path

PACKAGE_NAME = "blink_communication_grad_project"
ROOT = Path(__file__).resolve().parent


def load_package():
    spec = importlib.util.spec_from_file_location(
        PACKAGE_NAME,
        ROOT / "__init__.py",
        submodule_search_locations=[str(ROOT)],
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[PACKAGE_NAME] = module
    spec.loader.exec_module(module)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--diagnose", action="store_true", help="preview only, do not send events")
    parser.add_argument("--no-preview", action="store_true", help="do not show the preview window")
    parser.add_argument("--camera", type=int, default=0, help="camera index (laptop camera is usually 0)")
    args = parser.parse_args()

    load_package()

    from blink_communication_grad_project.app import run, RunOptions
    from blink_communication_grad_project.config import CVConfig

    cfg = CVConfig()
    object.__setattr__(cfg.camera, "index", args.camera)

    preview = not args.no_preview
    send = not args.diagnose

    print(f"[run_cv] camera={args.camera} preview={preview} send={send}")
    run(cfg, RunOptions(preview=preview, send=send))


if __name__ == "__main__":
    main()