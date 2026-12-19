import os
import subprocess
import sys
from pathlib import Path

import pytest

_REPO_ROOT = Path(__file__).resolve().parents[1]

# POSIX TZ strings are parsed by the C library, so no timezone database is
# needed. "XXX5" is a fixed offset five hours behind UTC, i.e. west of UTC,
# which is where a naive ``datetime.max.timestamp()`` rolls over into year 10000.
_WEST_OF_UTC_TZ = "XXX5"

# arrow.constants computes MAX_TIMESTAMP at import time, so this has to run in a
# fresh interpreter where the local timezone is set before arrow is imported.
_MAX_TIMESTAMP_CHECK = """\
import time
from datetime import datetime, timezone

if time.timezone != 5 * 60 * 60:
    print("TZ_NOT_APPLIED")
    raise SystemExit(0)

from arrow import constants, util

expected = datetime.max.replace(tzinfo=timezone.utc).timestamp()
actual = constants.MAX_TIMESTAMP
assert abs(actual - expected) <= 1, (
    "MAX_TIMESTAMP was computed in the local timezone: got %r instead of %r"
    % (actual, expected)
)

# The symptom reported for this bug: a timestamp close to datetime.max was
# mistaken for a millisecond timestamp and normalized to a date in 1978.
near_max = datetime(9999, 1, 1, tzinfo=timezone.utc).timestamp()
normalized = util.normalize_timestamp(near_max)
assert datetime.fromtimestamp(normalized, timezone.utc) == datetime(
    9999, 1, 1, tzinfo=timezone.utc
), "normalize_timestamp(%r) was normalized to %r" % (near_max, normalized)
"""


@pytest.mark.skipif(
    sys.platform == "win32", reason="the TZ environment variable is ignored on Windows"
)
class TestConstants:
    def test_max_timestamp_uses_utc(self):
        # Regression test for issue #1095: the maximum timestamp must be the
        # UTC timestamp of datetime.max, whatever the local timezone is.
        env = os.environ.copy()
        env["TZ"] = _WEST_OF_UTC_TZ
        env["PYTHONPATH"] = os.pathsep.join(
            filter(None, [str(_REPO_ROOT), os.environ.get("PYTHONPATH")])
        )

        result = subprocess.run(
            [sys.executable, "-c", _MAX_TIMESTAMP_CHECK],
            cwd=str(_REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
        )

        if "TZ_NOT_APPLIED" in result.stdout:  # pragma: no cover
            pytest.skip("the local timezone could not be changed on this platform")

        assert result.returncode == 0, result.stderr
