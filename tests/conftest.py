"""Pipeline mode must not report success when a required test was skipped."""
import pytest


def pytest_addoption(parser):
    parser.addoption("--strict-infrastructure", action="store_true",
                     help="Fail the session on skipped tests or an empty collection")


@pytest.hookimpl(trylast=True)
def pytest_sessionfinish(session, exitstatus):
    if not session.config.getoption("--strict-infrastructure"):
        return
    reporter = session.config.pluginmanager.getplugin("terminalreporter")
    skipped = reporter.stats.get("skipped", []) if reporter else []
    if exitstatus == 0 and (skipped or session.testscollected == 0):
        session.exitstatus = pytest.ExitCode.TESTS_FAILED
        if reporter:
            reporter.write_sep("!", "STRICT: required tests skipped or no tests collected")
