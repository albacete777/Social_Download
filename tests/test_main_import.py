import sys
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT))
import main


def test_main_entrypoint_imports_without_starting_service():
    assert callable(main.main)
