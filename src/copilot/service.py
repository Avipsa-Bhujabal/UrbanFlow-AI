from __future__ import annotations

import json
import logging
import os
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from src.utils.paths import POWERBI_DIR


LOGGER = logging.getLogger("urbanflow.copilot")


@dataclass
class LocalAnalysis:
    answer: str
    sources: list[str]


@dataclass
class CopilotResponse:
    question: str
    answer: str
    provider: str
    sources: list[str]
    generated_at: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


class GoldRepository:
    def __init__(self, powerbi_dir: Path = POWERBI_DIR) -> None:
        self.powerbi_dir = Path(powerbi_dir)

    def read(self, table_name: str) -> pd.DataFrame:
        path = self.powerbi_dir / f"{table_name}.csv"
        if not path.exists():
            raise FileNotFoundError(
                f"Gold export '{path}' is missing. Run python -m src.pipeline before using Copilot."
            )
        return pd.read_csv(path)


class CopilotService:
    def __init__(
        self,
        powerbi_dir: Path = POWERBI_DIR,
        provider: str | None = None,
        timeout_seconds: float | None = None,
    ) -> None:
        self.repository = GoldRepository(powerbi_dir)
        self.provider = (provider or os.getenv("URBANFLOW_COPILOT_PROVIDER", "auto")).strip().lower()
        self.timeout_seconds = float(timeout_seconds or os.getenv("COPILOT_TIMEOUT_SECONDS", "30"))

    def ask(self, question: str, max_results: int = 5) -> CopilotResponse:
        clean_question = " ".join(question.strip().split())
        if not clean_question:
            raise ValueError("Copilot question cannot be empty")
        max_results = max(1, min(int(max_results), 10))
        local = self._local_analysis(clean_question, max_results)

        provider = self._selected_provider()
        answer = local.answer
        used_provider = "local_rules"
        if provider != "local":
            try:
                if provider == "openai":
                    answer = self._ask_openai(clean_question, local)
                    used_provider = "openai"
                elif provider == "gemini":
                    answer = self._ask_gemini(clean_question, local)
                    used_provider = "gemini"
            except (OSError, TimeoutError, ValueError, KeyError, urllib.error.URLError) as exc:
                LOGGER.warning("Copilot provider %s failed; using local rules: %s", provider, exc)

        return CopilotResponse(
            question=clean_question,
            answer=answer,
            provider=used_provider,
            sources=local.sources,
            generated_at=datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        )

    def _selected_provider(self) -> str:
        if self.provider == "local":
            return "local"
        if self.provider == "openai":
            return "openai" if os.getenv("OPENAI_API_KEY") else "local"
        if self.provider == "gemini":
            return "gemini" if os.getenv("GEMINI_API_KEY") else "local"
        if self.provider != "auto":
            LOGGER.warning("Unknown Copilot provider '%s'; using automatic selection", self.provider)
        if os.getenv("OPENAI_API_KEY"):
            return "openai"
        if os.getenv("GEMINI_API_KEY"):
            return "gemini"
        return "local"

    def _local_analysis(self, question: str, max_results: int) -> LocalAnalysis:
        normalized = question.lower()
        if "weather" in normalized and any(term in normalized for term in ["duration", "trip time", "longest"]):
            return self._weather_duration_analysis(max_results)
        if "hotspot" in normalized or (
            "congestion" in normalized and any(term in normalized for term in ["top", "highest", "worst"])
        ):
            return self._hotspot_analysis(max_results)
        if "congestion" in normalized and any(
            term in normalized for term in ["increase", "increasing", "why", "trend", "change"]
        ):
            return self._congestion_trend_analysis(max_results)
        if "demand" in normalized and any(
            term in normalized for term in ["zone", "highest", "top", "most", "where"]
        ):
            return self._demand_analysis(max_results)
        if "congestion" in normalized:
            return self._hotspot_analysis(max_results)
        return self._capabilities_answer()

    def _demand_analysis(self, max_results: int) -> LocalAnalysis:
        demand = self.repository.read("demand_by_zone").sort_values("demand_by_zone", ascending=False)
        top = demand.head(max_results)
        total = float(demand["demand_by_zone"].sum())
        parts = []
        for rank, row in enumerate(top.itertuples(index=False), start=1):
            share = 100 * float(row.demand_by_zone) / total if total else 0
            parts.append(f"{rank}. {row.pickup_zone}: {int(row.demand_by_zone):,} trips ({share:.1f}%)")
        answer = "Highest-demand pickup zones are " + "; ".join(parts) + "."
        return LocalAnalysis(answer=answer, sources=["demand_by_zone.csv"])

    @staticmethod
    def _weighted_average(frame: pd.DataFrame, value: str, weight: str = "demand") -> float:
        weights = pd.to_numeric(frame[weight], errors="coerce").fillna(0)
        values = pd.to_numeric(frame[value], errors="coerce")
        if weights.sum() <= 0:
            return float(values.mean())
        return float(np.average(values.fillna(values.mean()), weights=weights))

    def _congestion_trend_analysis(self, max_results: int) -> LocalAnalysis:
        hourly = self.repository.read("demand_hourly")
        hourly["pickup_hour_ts"] = pd.to_datetime(hourly["pickup_hour_ts"], errors="coerce")
        hourly = hourly.dropna(subset=["pickup_hour_ts"]).sort_values("pickup_hour_ts")
        timestamps = hourly["pickup_hour_ts"].drop_duplicates().sort_values().tolist()
        if len(timestamps) < 2:
            return LocalAnalysis(
                answer="There is not enough hourly history to compare congestion periods.",
                sources=["demand_hourly.csv"],
            )

        period_size = min(24, max(1, len(timestamps) // 2))
        current_times = set(timestamps[-period_size:])
        previous_times = set(timestamps[-2 * period_size : -period_size])
        current = hourly[hourly["pickup_hour_ts"].isin(current_times)]
        previous = hourly[hourly["pickup_hour_ts"].isin(previous_times)]

        current_score = self._weighted_average(current, "congestion_score")
        previous_score = self._weighted_average(previous, "congestion_score")
        score_change = current_score - previous_score
        current_demand = float(current["demand"].sum())
        previous_demand = float(previous["demand"].sum())
        demand_change = 100 * (current_demand - previous_demand) / previous_demand if previous_demand else 0
        current_rush = 100 * float(current.loc[current["rush_hour_flag"] == 1, "demand"].sum()) / max(current_demand, 1)
        previous_rush = 100 * float(previous.loc[previous["rush_hour_flag"] == 1, "demand"].sum()) / max(previous_demand, 1)

        current_zone = current.groupby("pickup_zone").apply(
            lambda frame: self._weighted_average(frame, "congestion_score"), include_groups=False
        )
        previous_zone = previous.groupby("pickup_zone").apply(
            lambda frame: self._weighted_average(frame, "congestion_score"), include_groups=False
        )
        deltas = (current_zone - previous_zone).dropna().sort_values(ascending=False).head(max_results)
        zone_text = ", ".join(f"{zone} ({delta:+.2f})" for zone, delta in deltas.items()) or "no comparable zones"
        direction = "increased" if score_change > 0 else "decreased" if score_change < 0 else "was unchanged"
        answer = (
            f"Weighted congestion {direction} by {abs(score_change):.2f} points, from {previous_score:.2f} "
            f"to {current_score:.2f}, comparing the latest {period_size} hours with the prior {period_size}. "
            f"Demand changed {demand_change:+.1f}%, while rush-hour demand share moved from "
            f"{previous_rush:.1f}% to {current_rush:.1f}%. Largest zone changes: {zone_text}. "
            "These are associations in the observed data, not proof of causation."
        )
        return LocalAnalysis(answer=answer, sources=["demand_hourly.csv"])

    def _weather_duration_analysis(self, max_results: int) -> LocalAnalysis:
        trips = self.repository.read("feature_table")
        summary = (
            trips.groupby("weather_condition", as_index=False)
            .agg(avg_trip_duration=("trip_duration_min", "mean"), trips=("trip_id", "count"))
            .sort_values("avg_trip_duration", ascending=False)
        )
        top = summary.head(max_results)
        overall = float(trips["trip_duration_min"].mean())
        parts = [
            f"{row.weather_condition}: {row.avg_trip_duration:.1f} minutes across {int(row.trips):,} trips"
            for row in top.itertuples(index=False)
        ]
        leading = top.iloc[0]
        answer = (
            f"{leading['weather_condition']} has the longest observed average trip duration at "
            f"{leading['avg_trip_duration']:.1f} minutes ({leading['avg_trip_duration'] - overall:+.1f} versus overall). "
            "Ranked conditions: " + "; ".join(parts) + ". This is descriptive, not a causal estimate."
        )
        return LocalAnalysis(answer=answer, sources=["feature_table.csv"])

    def _hotspot_analysis(self, max_results: int) -> LocalAnalysis:
        hotspots = self.repository.read("gold_congestion_hotspots").sort_values(
            ["congestion_score", "demand"], ascending=False
        )
        top = hotspots.head(max_results)
        parts = [
            f"{row.h3_cell}: score {row.congestion_score:.2f}, demand {int(row.demand):,} "
            f"at ({row.latitude:.4f}, {row.longitude:.4f})"
            for row in top.itertuples(index=False)
        ]
        return LocalAnalysis(
            answer="Top congestion hotspots are " + "; ".join(parts) + ".",
            sources=["gold_congestion_hotspots.csv"],
        )

    @staticmethod
    def _capabilities_answer() -> LocalAnalysis:
        return LocalAnalysis(
            answer=(
                "I can answer grounded questions about highest-demand zones, congestion changes, weather and trip "
                "duration, and top H3 congestion hotspots. Rephrase the question around one of those analyses."
            ),
            sources=[],
        )

    @staticmethod
    def _provider_prompt(question: str, local: LocalAnalysis) -> str:
        return (
            "Answer the user's UrbanFlow mobility analytics question using only the grounded local analysis below. "
            "Do not invent values, external facts, or causal claims. Keep the answer concise and decision-oriented.\n\n"
            f"Question: {question}\n"
            f"Grounded local analysis: {local.answer}\n"
            f"Source tables: {', '.join(local.sources) or 'none'}"
        )

    def _post_json(self, request: urllib.request.Request) -> dict:
        with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
            return json.loads(response.read().decode("utf-8"))

    def _ask_openai(self, question: str, local: LocalAnalysis) -> str:
        api_key = os.environ["OPENAI_API_KEY"]
        model = os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
        payload = {
            "model": model,
            "instructions": "You are UrbanFlow Copilot, a grounded city-mobility analytics assistant.",
            "input": self._provider_prompt(question, local),
            "max_output_tokens": 500,
        }
        request = urllib.request.Request(
            "https://api.openai.com/v1/responses",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            method="POST",
        )
        data = self._post_json(request)
        if data.get("output_text"):
            return str(data["output_text"]).strip()
        texts = []
        for output in data.get("output", []):
            for content in output.get("content", []):
                if content.get("type") == "output_text" and content.get("text"):
                    texts.append(str(content["text"]))
        if not texts:
            raise ValueError("OpenAI response did not contain output text")
        return "\n".join(texts).strip()

    def _ask_gemini(self, question: str, local: LocalAnalysis) -> str:
        api_key = os.environ["GEMINI_API_KEY"]
        model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
        payload = {
            "systemInstruction": {
                "parts": [{"text": "You are UrbanFlow Copilot, a grounded city-mobility analytics assistant."}]
            },
            "contents": [{"role": "user", "parts": [{"text": self._provider_prompt(question, local)}]}],
            "generationConfig": {"maxOutputTokens": 500, "temperature": 0.2},
        }
        request = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            data=json.dumps(payload).encode("utf-8"),
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            method="POST",
        )
        data = self._post_json(request)
        parts = data["candidates"][0]["content"]["parts"]
        text = "\n".join(str(part["text"]) for part in parts if part.get("text"))
        if not text:
            raise ValueError("Gemini response did not contain output text")
        return text.strip()
