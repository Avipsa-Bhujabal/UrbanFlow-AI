from __future__ import annotations

from pathlib import Path

import pandas as pd


def read_table(path: Path) -> pd.DataFrame:
    if path.is_dir():
        parquet_files = sorted(path.glob("*.parquet"))
        csv_files = sorted(path.glob("*.csv"))
        if parquet_files:
            return pd.concat([pd.read_parquet(file) for file in parquet_files], ignore_index=True)
        if csv_files:
            return pd.concat([pd.read_csv(file) for file in csv_files], ignore_index=True)
        raise FileNotFoundError(f"No CSV or parquet files found in {path}")

    suffix = path.suffix.lower()
    if suffix == ".parquet":
        return pd.read_parquet(path)
    if suffix == ".csv":
        return pd.read_csv(path)
    raise ValueError(f"Unsupported file type: {path}")


def write_delta_style(df: pd.DataFrame, table_dir: Path, file_name: str = "part-00000.parquet") -> Path:
    table_dir.mkdir(parents=True, exist_ok=True)
    target = table_dir / file_name
    df.to_parquet(target, index=False)
    return target


def export_csv(df: pd.DataFrame, target: Path) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(target, index=False)
    return target
