"""The programs prose runs (pandoc, tectonic, mosaic…): found where its environment keeps them on
each system (conda's bin on macOS and Linux; Library/bin and Scripts on Windows), else on the PATH.
The code is the shared library's (_labapp/platform.py); the names stay here for prose's modules."""
from __future__ import annotations

from ._labapp.platform import EXE, HIDDEN, conda_roots, env_dirs, env_python, in_conda_envs, tool

__all__ = ["EXE", "HIDDEN", "conda_roots", "env_dirs", "env_python", "in_conda_envs", "tool"]
