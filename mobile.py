#!/usr/bin/env python3
"""Run the self-contained mobile-rea skill from a checkout."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "skills" / "mobile-rea" / "scripts"))
from audit import main

if __name__ == "__main__":
    main()
