import os
import tempfile

# Tests never touch the real follow-up store.
os.environ["STATE_DB_PATH"] = os.path.join(tempfile.mkdtemp(prefix="lanesure-test-"), "desk.sqlite3")
