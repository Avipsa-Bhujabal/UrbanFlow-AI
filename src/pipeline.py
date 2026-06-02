from __future__ import annotations

from src.features.build_features import build_gold
from src.ingestion.ingest import ingest_all
from src.models.train import train_model
from src.transformation.clean import build_silver


def run_pipeline(train: bool = True) -> None:
    print("Ingesting raw files into bronze...")
    ingest_all()
    print("Cleaning bronze into silver...")
    build_silver()
    print("Building gold marts and Power BI CSV exports...")
    build_gold()
    if train:
        print("Training demand model...")
        metrics = train_model()
        print(f"Model metrics: {metrics}")


if __name__ == "__main__":
    run_pipeline()
