import json
import os
from pathlib import Path
import subprocess
import textwrap

import pytest


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
RECIPE_FILES = ("PKGBUILD", ".SRCINFO", "provenance/InRelease", "provenance/Packages.gz")


def command(*args, cwd, env=None, check=True):
    return subprocess.run(
        args, cwd=cwd, env=env, text=True, capture_output=True, check=check
    )


@pytest.fixture
def repository(tmp_path):
    remote = tmp_path / "origin.git"
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    command("git", "init", "--bare", str(remote), cwd=tmp_path)
    command("git", "init", "-b", "main", cwd=checkout)
    command("git", "config", "user.name", "Workflow test", cwd=checkout)
    command("git", "config", "user.email", "test@example.invalid", cwd=checkout)
    (checkout / "provenance").mkdir()

    proposal = tmp_path / "proposal"
    (proposal / "provenance").mkdir(parents=True)
    for file in RECIPE_FILES:
        original = "pkgver=3.33.23\npkgrel=1\n" if file == "PKGBUILD" else f"{file}\n"
        (checkout / file).write_text(original)
        (proposal / file).write_text(original.replace("3.33.23", "3.34.0"))
    command("git", "add", ".", cwd=checkout)
    command("git", "commit", "-m", "Initial recipe", cwd=checkout)
    command("git", "remote", "add", "origin", str(remote), cwd=checkout)
    command("git", "push", "origin", "HEAD:refs/heads/main", cwd=checkout)

    state_file = tmp_path / "state.json"
    state_file.write_text(json.dumps({"pulls": [], "runs": 0, "passed": 1, "release": False}))
    tools = tmp_path / "bin"
    tools.mkdir()
    gh = tools / "gh"
    gh.write_text(
        "#!/usr/bin/env python3\n"
        + textwrap.dedent(
            """
            import json
            import os
            from pathlib import Path
            import subprocess
            import sys

            args = sys.argv[1:]
            state_file = Path(os.environ["GH_STUB_STATE"])
            state = json.loads(state_file.read_text())
            if args[0] == "api":
                if "/git/ref/heads/main" in args[1]:
                    print(subprocess.check_output(
                        ["git", "ls-remote", "origin", "refs/heads/main"], text=True
                    ).split()[0])
                elif any(arg.endswith("/pulls") for arg in args):
                    print(json.dumps(state["pulls"]))
                elif any(arg.endswith("/runs") for arg in args):
                    print(state["passed"] if "status=success" in args else state["runs"])
                else:
                    sys.exit(f"Unhandled command: {args}")
            elif args[:2] == ["pr", "create"]:
                state["pulls"].append({"state": "open", "html_url": "https://example.invalid/pr/1"})
            elif args[:2] == ["workflow", "run"]:
                state["runs"] += 1
            elif args[:2] == ["release", "create"]:
                tag, target = args[2], args[args.index("--target") + 1]
                subprocess.run(["git", "push", "origin", f"{target}:refs/tags/{tag}"], check=True)
                state["release"] = True
            elif args[:2] == ["release", "view"]:
                if not state["release"]:
                    sys.exit(1)
                print("https://example.invalid/release")
            else:
                sys.exit(f"Unhandled command: {args}")
            state_file.write_text(json.dumps(state))
            """
        )
    )
    gh.chmod(0o755)
    env = {
        **os.environ,
        "PATH": f"{tools}:{os.environ['PATH']}",
        "GH_STUB_STATE": str(state_file),
        "GITHUB_REPOSITORY": "example/project",
        "GITHUB_REF": "refs/heads/main",
        "GITHUB_SHA": command("git", "rev-parse", "HEAD", cwd=checkout).stdout.strip(),
    }
    return checkout, proposal, state_file, env


def test_proposal_recovers_interrupted_push_and_deduplicates(repository):
    checkout, proposal, state_file, env = repository
    command("git", "checkout", "-b", "automation/grok-3.34.0", cwd=checkout)
    for file in RECIPE_FILES:
        (checkout / file).write_bytes((proposal / file).read_bytes())
    command("git", "add", ".", cwd=checkout)
    command("git", "commit", "-m", "Interrupted proposal", cwd=checkout)
    command("git", "push", "origin", "HEAD", cwd=checkout)
    command("git", "checkout", "main", cwd=checkout)
    (proposal / "provenance/InRelease").write_text("Later signed metadata refresh")
    (proposal / "provenance/Packages.gz").write_text("Later signed index refresh")

    for _ in range(2):
        command("bash", str(SCRIPTS / "propose-update.sh"), str(proposal), cwd=checkout, env=env)
    state = json.loads(state_file.read_text())
    assert len(state["pulls"]) == 1
    assert state["runs"] == 1

    state["pulls"][0]["state"] = "closed"
    state_file.write_text(json.dumps(state))
    result = command(
        "bash", str(SCRIPTS / "propose-update.sh"), str(proposal), cwd=checkout, env=env
    )
    assert "previous pull request" in result.stdout
    assert json.loads(state_file.read_text()) == state


def test_publish_requires_verified_revision_and_retries_safely(repository):
    checkout, _, state_file, env = repository
    args = ("bash", str(SCRIPTS / "publish-recipe.sh"))
    state = json.loads(state_file.read_text())
    state["passed"] = 0
    state_file.write_text(json.dumps(state))
    result = command(*args, cwd=checkout, env=env, check=False)
    assert result.returncode != 0
    assert not json.loads(state_file.read_text())["release"]

    state["passed"] = 1
    state_file.write_text(json.dumps(state))
    command(*args, cwd=checkout, env=env)
    result = command(*args, cwd=checkout, env=env)
    assert "https://example.invalid/release" in result.stdout

    command("git", "commit", "--allow-empty", "-m", "Different revision", cwd=checkout)
    command("git", "push", "origin", "HEAD:refs/heads/main", cwd=checkout)
    env["GITHUB_SHA"] = command("git", "rev-parse", "HEAD", cwd=checkout).stdout.strip()
    result = command(*args, cwd=checkout, env=env, check=False)
    assert result.returncode != 0
    assert "already points to a different revision" in result.stderr
