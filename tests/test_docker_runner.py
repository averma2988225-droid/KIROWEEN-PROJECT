import subprocess
import pytest

from lazarus import docker_runner


def test_docker_command_has_isolation_controls(monkeypatch, tmp_path):
    calls = []
    monkeypatch.setattr(docker_runner, "_docker", lambda: "docker")

    def fake_run(args, **kwargs):
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, "@@LAZARUS@@{}\n", "")

    monkeypatch.setattr(docker_runner.subprocess, "run", fake_run)
    environment = docker_runner.DockerEnvironment("lz-test", "3.12", None, (), None)
    driver = tmp_path / "driver.py"
    driver.write_text("pass")
    docker_runner.run_container(environment, tmp_path, ["python", "/opt/lazarus/driver.py"], driver=driver)
    command = calls[0]
    assert "--network" in command and command[command.index("--network") + 1] == "none"
    assert "--read-only" in command
    assert "--cap-drop" in command and command[command.index("--cap-drop") + 1] == "ALL"
    assert "--pids-limit" in command
    assert "--memory" in command
    assert "--cpus" in command
    assert "--security-opt" in command
    assert calls[-1][0:4] == ["docker", "rm", "--force", calls[0][calls[0].index("--name") + 1]]


def test_docker_build_failure_is_explicit(monkeypatch):
    monkeypatch.setattr(docker_runner, "_docker", lambda: "docker")

    def fake_run(args, **kwargs):
        return subprocess.CompletedProcess(args, 1, "", "build failed")

    monkeypatch.setattr(docker_runner.subprocess, "run", fake_run)
    try:
        docker_runner.build_environment("3.12")
    except docker_runner.DockerError as error:
        assert "build failed" in str(error)
    else:
        raise AssertionError("Docker build failure was not surfaced")


def test_docker_build_timeout_is_explicit(monkeypatch):
    monkeypatch.setattr(docker_runner, "_docker", lambda: "docker")

    def fake_run(args, **kwargs):
        if args[1] == "build":
            raise subprocess.TimeoutExpired(args, 1800)
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(docker_runner.subprocess, "run", fake_run)
    with pytest.raises(docker_runner.DockerError, match="timed out"):
        docker_runner.build_environment("3.12")
