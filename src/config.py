from __future__ import annotations

import os
from typing import Literal, cast


DataMode = Literal["synthetic", "real"]
VALID_DATA_MODES = {"synthetic", "real"}
DEFAULT_H3_RESOLUTION = 8


def get_data_mode(value: str | None = None) -> DataMode:
    data_mode = (value or os.getenv("URBANFLOW_DATA_MODE", "synthetic")).strip().lower()
    if data_mode not in VALID_DATA_MODES:
        choices = ", ".join(sorted(VALID_DATA_MODES))
        raise ValueError(f"Invalid data_mode '{data_mode}'. Expected one of: {choices}.")
    return cast(DataMode, data_mode)


def get_h3_resolution(value: int | str | None = None) -> int:
    raw_value = value if value is not None else os.getenv("URBANFLOW_H3_RESOLUTION", DEFAULT_H3_RESOLUTION)
    try:
        resolution = int(raw_value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Invalid H3 resolution '{raw_value}'. Expected an integer from 0 to 15.") from exc
    if not 0 <= resolution <= 15:
        raise ValueError(f"Invalid H3 resolution '{resolution}'. Expected an integer from 0 to 15.")
    return resolution
