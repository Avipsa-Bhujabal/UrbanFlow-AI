from __future__ import annotations

import argparse

from src.config import DataMode, get_data_mode, get_h3_resolution
from src.features.build_features import build_gold
from src.ingestion.ingest import ingest_all
from src.models.train import train_model
from src.transformation.clean import build_silver


def run_pipeline(
    train: bool = True,
    data_mode: str | DataMode | None = None,
    h3_resolution: int | str | None = None,
) -> None:
    mode = get_data_mode(data_mode)
    resolution = get_h3_resolution(h3_resolution)
    print(f"Ingesting {mode} files into bronze...")
    ingest_all(data_mode=mode)
    print("Cleaning bronze into silver...")
    build_silver()
    print("Building gold marts and Power BI CSV exports...")
    build_gold(h3_resolution=resolution)
    if train:
        print("Training demand model...")
        metrics = train_model()
        print(f"Model metrics: {metrics}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the UrbanFlow AI data pipeline.")
    parser.add_argument(
        "--data-mode",
        choices=["synthetic", "real"],
        default=None,
        help="Use synthetic data or real files from data/raw subdirectories.",
    )
    parser.add_argument("--no-train", action="store_true", help="Build data layers without training the model.")
    parser.add_argument(
        "--h3-resolution",
        type=int,
        default=None,
        help="H3 resolution from 0 to 15 (default: 8 or URBANFLOW_H3_RESOLUTION).",
    )
    args = parser.parse_args()
    run_pipeline(
        train=not args.no_train,
        data_mode=args.data_mode,
        h3_resolution=args.h3_resolution,
    )
