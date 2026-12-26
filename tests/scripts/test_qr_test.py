import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

from tests.vacuum_device import FakeVacuum
from tests.xiaomi_cloud import FakeXiaomiCloud, online

_SCRIPT = Path(__file__).parents[2] / "scripts" / "qr_test.py"


@pytest.fixture
def cloud():
    cloud = FakeXiaomiCloud(FakeVacuum("xiaomi.vacuum.d109gl"))
    with online(cloud):
        yield cloud


@pytest.fixture
def script(monkeypatch, tmp_path):
    spec = importlib.util.spec_from_file_location("qr_test", _SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    monkeypatch.setattr(module.tempfile, "gettempdir", lambda: str(tmp_path))
    return module


async def test_it_signs_in_and_lists_the_devices(script, cloud, capsys, tmp_path):
    assert await script.sign_in("de") == 0
    output = capsys.readouterr().out
    assert "model=xiaomi.vacuum.d109gl" in output
    assert (tmp_path / "xiaomi_qr.png").read_bytes() == b"PNG"
    for secret in (cloud.ssecurity, cloud.service_token, cloud.pass_token, "0" * 32):
        assert secret not in output


async def test_a_code_nobody_scans_is_a_failure(script, cloud, capsys):
    cloud.failures["scan"] = TimeoutError()
    assert await script.sign_in("de") == 1
    assert "[FAIL]" in capsys.readouterr().out


def test_it_imports_the_integration_by_itself():
    """Without an argument it would sign in, so only its import is run."""
    command = f"import runpy; runpy.run_path({str(_SCRIPT)!r}, run_name='imported')"
    subprocess.run([sys.executable, "-c", command], check=True, timeout=60)  # noqa: S603
