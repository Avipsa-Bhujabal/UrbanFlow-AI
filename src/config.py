from __future__ import annotations

import os
from typing import Literal, cast


DataMode = Literal["synthetic", "real"]
VALID_DATA_MODES = {"synthetic", "real"}


def get_data_mode(value: str | None = None) -> DataMode:
    data_mode = (value or os.getenv("URBANFLOW_DATA_MODE", "synthetic")).strip().lower()
    if data_mode not in VALID_DATA_MODES:
        choices = ", ".join(sorted(VALID_DATA_MODES))
        raise ValueError(f"Invalid data_mode '{data_mode}'. Expected one of: {choices}.")
    return cast(DataMode, data_mode)
