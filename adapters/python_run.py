"""Source checkout compatibility adapter; prefer python -m ten_process_guard.python_adapter."""
import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from ten_process_guard.python_adapter import main
    main()
