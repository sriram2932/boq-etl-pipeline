"""End to end test: the demo script runs and prints the pinned numbers."""

import subprocess
import sys


def test_demo_end_to_end():
    result = subprocess.run(
        [sys.executable, "examples/demo.py"],
        cwd=".", capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr
    assert "Rows read:      114" in result.stdout
    assert "Rows loaded:    105" in result.stdout
    assert "Rows rejected:  6" in result.stdout
    assert "Rows duplicate: 3" in result.stdout
    assert "Total value:    SGD 4,076,513.38" in result.stdout
    assert "Clean export:" in result.stdout
