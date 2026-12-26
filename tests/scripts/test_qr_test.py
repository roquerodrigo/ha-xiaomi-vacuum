import importlib.util
import logging
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlencode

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


async def test_its_log_has_no_secret(script, cloud, capsys):
    """The HTTP library logs the signed address of each request at the debug level."""
    root = logging.getLogger()
    integration = logging.getLogger("custom_components.xiaomi_vacuum")
    http_log = logging.getLogger("urllib3.connectionpool")
    levels = root.level, integration.level
    answer = cloud.answer

    def answer_and_log(url, **kwargs):
        fields = kwargs.get("params") or {}
        http_log.debug('"POST %s?%s"', url, urlencode(fields, safe="="))
        return answer(url, **kwargs)

    cloud.answer = answer_and_log
    # As in a new process, which has no handler.
    with patch.object(root, "handlers", []):
        script.configure_log()
        http_log.info("shown")
        try:
            assert integration.isEnabledFor(logging.DEBUG)
            assert await script.sign_in("de") == 0
        finally:
            root.setLevel(levels[0])
            integration.setLevel(levels[1])
    captured = capsys.readouterr()
    assert "shown" in captured.err
    for secret in (cloud.ssecurity, cloud.service_token, cloud.pass_token, "0" * 32):
        assert secret not in captured.out + captured.err


async def test_a_code_nobody_scans_is_a_failure(script, cloud, capsys):
    cloud.failures["scan"] = TimeoutError()
    assert await script.sign_in("de") == 1
    assert "[FAIL]" in capsys.readouterr().out


def test_it_imports_the_integration_by_itself():
    """Without an argument it would sign in, so only its import is run."""
    command = f"import runpy; runpy.run_path({str(_SCRIPT)!r}, run_name='imported')"
    subprocess.run([sys.executable, "-c", command], check=True, timeout=60)  # noqa: S603
