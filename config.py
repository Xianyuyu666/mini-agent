from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
TODO_FILE = BASE_DIR / "todo.json"
SKILL_DIR = BASE_DIR / "skills"

MODEL = "deepseek-flash"
MAX_STEPS = 8
