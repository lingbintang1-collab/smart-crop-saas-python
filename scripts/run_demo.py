from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.smart_crop_service import demo


if __name__ == "__main__":
    demo()
