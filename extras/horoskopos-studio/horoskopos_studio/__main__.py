# SPDX-License-Identifier: PolyForm-Noncommercial-1.0.0
"""Module entry point for ``python -m horoskopos_studio``."""

from __future__ import annotations

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main())
