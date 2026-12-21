"""시연 전에 DB를 지우고 빈 스키마로 다시 만든다.

    python scripts/reset_db.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import get_settings  # noqa: E402
from app.db import init_db  # noqa: E402

db = get_settings().db_file
for suffix in ("", "-journal", "-wal", "-shm"):
    Path(f"{db}{suffix}").unlink(missing_ok=True)
init_db(db)
print(f"초기화 완료: {db}")
