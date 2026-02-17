"""
Step8up Recording Processor - Desktop Application

Double-click this file to launch the GUI.
No console window will appear (.pyw extension).
"""
import sys
from pathlib import Path

# Ensure project root is on sys.path
project_root = Path(__file__).resolve().parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from gui.app import Step8upApp


def main():
    app = Step8upApp()
    app.run()


if __name__ == "__main__":
    main()
