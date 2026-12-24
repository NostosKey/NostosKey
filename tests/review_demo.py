"""Run a reviewed revision through the complete isolated developer lab."""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLI = ROOT / "nostoskey"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--staging-web", action="store_true")
    web = parser.parse_args().staging_web
    env = "staging" if web else "dev"
    with tempfile.TemporaryDirectory(dir="/dev/shm") as work:
        folder = Path(work)
        db = folder / "review.db"

        def team(*args):
            subprocess.run([CLI, "team", db, *args], check=True)

        ids = folder / "identities"
        team(
            "init",
            "--directory",
            ids,
            "--environment",
            env,
            "--spec",
            ROOT / "examples/project.json",
        )
        for actor, field in (("alice", "LABEL"), ("bob", "SUFFIX")):
            path = folder / (actor + ".json")
            team(
                "checkout",
                "--credential",
                ids / (actor + ".nk-id"),
                "--revision",
                "1",
                "--out",
                path,
            )
            spec = json.loads(path.read_text())
            spec["environments"][env]["preview"][field] = actor
            path.write_text(json.dumps(spec))
            team(
                "edit",
                "--revision",
                "1",
                "--credential",
                ids / (actor + ".nk-id"),
                "--spec",
                path,
            )
        team("submit", "--revision", "3", "--credential", ids / "bob.nk-id")
        review = folder / "review.json"
        team(
            "review",
            "--revision",
            "3",
            "--credential",
            ids / "casey.nk-id",
            "--out",
            review,
        )
        expected = json.loads((ROOT / "examples/project.json").read_text())[
            "environments"
        ][env]["preview"]
        if json.loads(review.read_text())["environments"][env]["preview"] != {
            **expected,
            "LABEL": "alice",
            "SUFFIX": "bob",
        }:
            raise RuntimeError("merged revision mismatch")
        demo = [
            CLI,
            "demo",
            "--environment",
            env,
            "--credential",
            ids / "runner.nk-id",
            "--approved",
            db,
            "--revision",
            "3",
        ]
        if web:
            demo.append("--web")
        refused = subprocess.run(demo, capture_output=True, check=False)
        if refused.returncode != 2 or b"approval required" not in refused.stderr:
            raise RuntimeError("unapproved revision accepted")
        team("approve", "--revision", "3", "--credential", ids / "casey.nk-id")
        if web:
            partial = subprocess.run(demo, capture_output=True, check=False)
            if partial.returncode != 2 or b"approval required" not in partial.stderr:
                raise RuntimeError("single staging vote accepted")
            second = folder / "second.json"
            team(
                "review",
                "--revision",
                "3",
                "--credential",
                ids / "drew.nk-id",
                "--out",
                second,
            )
            if second.read_bytes() != review.read_bytes():
                raise RuntimeError("review copies differ")
            team("approve", "--revision", "3", "--credential", ids / "drew.nk-id")
        subprocess.run(demo, check=True)
        team("revoke", "--credential", ids / "admin.nk-id", "--member", "casey")
        denied = subprocess.run(demo, capture_output=True, check=False)
        if denied.returncode != 2 or b"approval required" not in denied.stderr:
            raise RuntimeError("revoked approval accepted")
        trail = json.loads(
            subprocess.check_output(
                [CLI, "team", db, "audit", "--credential", ids / "audit.nk-id"]
            )
        )
        if [row["result"] for row in trail if row["action"] == "admit"] != [
            "denied"
        ] * (2 if web else 1) + [
            "allowed",
            "denied",
        ]:
            raise RuntimeError("missing admission decisions")
        print(
            "PASS  revoked vote blocks repeat admission and all decisions are audited"
        )


if __name__ == "__main__":
    main()
