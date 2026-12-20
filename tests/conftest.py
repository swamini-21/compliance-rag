import os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
os.chdir(ROOT)
os.environ.setdefault("ANTHROPIC_API_KEY", "test-key-not-used")  # lets answer.py import; no calls are made