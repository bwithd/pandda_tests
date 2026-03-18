"""
Integration test for pandda.analyse

Downloads the BAZ2BA fragment screening dataset from Zenodo, runs
pandda.analyse and validates the output log:
  - checks pandda.log is produced
  - prints every entry in the "Reported warnings" section
  - asserts "Pandda finished normally!" is present
"""

import platform
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

ZENODO_DATA_URL = "https://zenodo.org/record/48768/files/data.zip"


# Log-parsing helpers
# 

def parse_pandda_log(log_path: Path) -> tuple[list[str], bool]:
    
    lines = [line.rstrip() for line in log_path.read_text().splitlines()]

    warnings: list[str] = []
    in_warnings_section = False

    for line in lines:
        stripped = line.strip()
        if "Reported warnings" in stripped:
            in_warnings_section = True
            continue

        if in_warnings_section:
            # The "###" marks the start of the finish block 
            if stripped.startswith("###"):
                break
            # Skip separator lines and blank lines
            if stripped.startswith("---") or not stripped:
                continue
            # Each warning (or "No warnings!") starts with ">"
            if stripped.startswith(">"):
                msg = stripped[1:].strip()
                if msg and msg != "No warnings!":
                    warnings.append(msg)

    finished_normally = any("Pandda finished normally!" in line for line in lines)
    return warnings, finished_normally



# download => prepare => run pandda.analyse 

@pytest.fixture(scope="session")
def pandda_run() -> Path:
    workdir: Path = Path(tempfile.mkdtemp(prefix="pandda_analyse_", dir="/tmp"))
    print(f"\nPanDDA workdir: {workdir}")
    zip_path = workdir / "data.zip"

    # -- Download dataset ----------------------------------------------------
    system = platform.system()
    machine = platform.machine()

    if system == "Linux":
        subprocess.run(
            ["wget", ZENODO_DATA_URL, "-O", str(zip_path)],
            check=True,
        )
    elif system == "Darwin" or machine == "arm64":
        subprocess.run(
            ["curl", ZENODO_DATA_URL, "-L", "-o", str(zip_path)],
            check=True,
        )
    else:
        pytest.skip(f"Unsupported platform: {system} / {machine}")

    # Unzip 
    subprocess.run(["unzip", str(zip_path)], check=True, cwd=str(workdir))

    # Remove some datasets (to speed things up)
    data_dir = workdir / "data"
    for pattern in ("BAZ2BA-x5*", "BAZ2BA-x6*"):
        for path in data_dir.glob(pattern):
            if path.is_dir():
                shutil.rmtree(path)
            else:
                path.unlink()

    # Run pandda.analyse 
    subprocess.run(
        [
            "pandda.analyse",
            "data_dirs=data/*",
            "pdb_style=*.dimple.pdb",
            "cpus=6",
            "high_res_upper_limit=1.8",
            "high_res_lower_limit=1.8",
        ],
        cwd=str(workdir),
        check=False, 
    )

    return workdir / "pandda" / "pandda.log"



# Tests

def test_pandda_log_exists(pandda_run: Path):
    assert pandda_run.exists(), (
        f"pandda.log was not generated: {pandda_run}"
    )


def test_pandda_reported_warnings(pandda_run: Path) -> None:
    """
    Run with ``pytest -s`` or ``--capture=no`` to see the output live.
    """
    if not pandda_run.exists():
        pytest.skip("pandda.log does not exist")

    warnings, _ = parse_pandda_log(pandda_run)

    print("\n=== Reported warnings ===")
    if warnings:
        for warning in warnings:
            print(f"  WARNING: {warning}")
    else:
        print("  No warnings!")
    print("=========================")


def test_pandda_finished_normally(pandda_run: Path) -> None:
    """pandda.log must contain the 'Pandda finished normally!' """
    if not pandda_run.exists():
        pytest.fail(f"pandda.log not found at: {pandda_run}")

    _, finished_normally = parse_pandda_log(pandda_run)

    if finished_normally:
        print("\nPandda finished normally!")
    else:
        print("\n[FAIL] Pandda did NOT finish normally!")

    assert finished_normally, (
        "Expected 'Pandda finished normally!' in pandda.log, but it was not found."
    )
