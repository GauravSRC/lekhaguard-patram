"""Prediction identity, measured in the installed interpreter before opening a run."""

import os
import sys
import subprocess
from importlib.metadata import version, PackageNotFoundError

PACKAGES = (
    "torch",
    "torchvision",
    "torchaudio",
    "transformers",
    "tokenizers",
    "accelerate",
    "bitsandbytes",
    "triton",
    "huggingface-hub",
    "einops",
    "lm-format-enforcer",
    "pillow",
    "numpy",
    "pyarrow",
    "matplotlib",
    "pydantic",
    "pypdfium2",
    "safetensors",
)


def signature():
    packages = {}
    for name in PACKAGES:
        try:
            packages[name] = version(name)
        except PackageNotFoundError:
            packages[name] = None
    try:
        devices = (
            subprocess.check_output(
                [
                    "nvidia-smi",
                    "--query-gpu=name,memory.total,driver_version",
                    "--format=csv,noheader",
                ],
                timeout=15,
                text=True,
                stderr=subprocess.DEVNULL,
            )
            .strip()
            .splitlines()
        )
    except (OSError, subprocess.SubprocessError):
        devices = []
    return dict(
        python=sys.version.split()[0],
        packages=packages,
        devices=devices,
        cuda_visible=os.environ.get("CUDA_VISIBLE_DEVICES", "default"),
    )
