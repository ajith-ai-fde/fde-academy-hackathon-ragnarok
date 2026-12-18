import os
import tempfile

import pytest

# Tests never touch the real follow-up store.
os.environ["STATE_DB_PATH"] = os.path.join(tempfile.mkdtemp(prefix="lanesure-test-"), "desk.sqlite3")


def pytest_addoption(parser):
    parser.addoption("--base-url", action="store", default=os.environ.get("BASE_URL", ""),
                     help="Deployed service URL for tests/test_deployed.py")


@pytest.fixture
def base_url(request):
    url = request.config.getoption("--base-url").rstrip("/")
    if not url:
        pytest.skip("no --base-url given")
    return url
