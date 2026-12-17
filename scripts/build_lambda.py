"""Build the folder that Terraform zips and uploads to AWS Lambda.

Lambda runs Linux, so this installs Linux wheels even when you run it on Windows.
Run from the project root:  python scripts/build_lambda.py
"""

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "lambda_package"


def main() -> None:
    shutil.rmtree(OUT, ignore_errors=True)
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "-r",
            str(ROOT / "requirements-lambda.txt"),
            "--target",
            str(OUT),
            "--platform",
            "manylinux2014_x86_64",
            "--implementation",
            "cp",
            "--python-version",
            "3.12",
            "--only-binary=:all:",
            "--upgrade",
            "--quiet",
        ],
        check=True,
    )
    shutil.copytree(ROOT / "app", OUT / "app", ignore=shutil.ignore_patterns("__pycache__"))
    size_mb = sum(f.stat().st_size for f in OUT.rglob("*") if f.is_file()) / 1_000_000
    print(f"Built {OUT} ({size_mb:.1f} MB unzipped)")


if __name__ == "__main__":
    main()
