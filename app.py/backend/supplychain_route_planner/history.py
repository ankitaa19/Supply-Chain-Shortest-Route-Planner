"""Route history tracking and retrieval."""

from __future__ import annotations

import json
from copy import deepcopy
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Iterable

from .graph import WeightedGraph, normalize_route_key


@dataclass
class RouteHistory:
    """Single route search history entry."""

    timestamp: str
    source: str
    destination: str
    route: list[str]
    metric: str
    total_cost: float
    delivery_time_hr: float
    distance_km: float
    budget_used: float | None = None
    status: str = "success"
    note: str = ""


class RouteHistoryStore:
    """Persistent storage for route searches."""

    def __init__(self, history_file: str = ".history/routes.json"):
        self.history_file = Path(history_file)
        self.history_file.parent.mkdir(parents=True, exist_ok=True)
        self._history: list[RouteHistory] = self._load_history()

    def _load_history(self) -> list[RouteHistory]:
        """Load history from file."""
        if self.history_file.exists():
            with open(self.history_file, "r") as f:
                data = json.load(f)
                return [RouteHistory(**item) for item in data]
        return []

    def _save_history(self) -> None:
        """Save history to file."""
        with open(self.history_file, "w") as f:
            json.dump([asdict(h) for h in self._history], f, indent=2)

    def add_entry(
        self,
        source: str,
        destination: str,
        route: list[str],
        metric: str,
        total_cost: float,
        delivery_time_hr: float,
        distance_km: float,
        budget_used: float | None = None,
        status: str = "success",
        note: str = "",
    ) -> None:
        """Add a new route search to history."""
        entry = RouteHistory(
            timestamp=datetime.now().isoformat(),
            source=source,
            destination=destination,
            route=route,
            metric=metric,
            total_cost=total_cost,
            delivery_time_hr=delivery_time_hr,
            distance_km=distance_km,
            budget_used=budget_used,
            status=status,
            note=note,
        )
        self._history.append(entry)
        self._save_history()

    def get_all(self) -> list[RouteHistory]:
        """Get all history entries."""
        return self._history

    def get_recent(self, limit: int = 10) -> list[RouteHistory]:
        """Get recent history entries."""
        return self._history[-limit:]

    def get_by_source_destination(self, source: str, destination: str) -> list[RouteHistory]:
        """Get history for specific route pair."""
        return [h for h in self._history if h.source == source and h.destination == destination]

    def get_by_date_range(self, start: str, end: str) -> list[RouteHistory]:
        """Get history within date range (ISO format)."""
        return [h for h in self._history if start <= h.timestamp <= end]

    def clear_history(self) -> None:
        """Clear all history."""
        self._history = []
        self._save_history()

    def get_statistics(self) -> dict[str, Any]:
        """Get statistics from history."""
        if not self._history:
            return {"total_searches": 0}

        return {
            "total_searches": len(self._history),
            "avg_cost": sum(h.total_cost for h in self._history) / len(self._history),
            "avg_time": sum(h.delivery_time_hr for h in self._history) / len(self._history),
            "most_common_source": max(
                set(h.source for h in self._history),
                key=lambda x: sum(1 for h in self._history if h.source == x),
                default=None,
            ),
            "total_searches_by_metric": {
                metric: sum(1 for h in self._history if h.metric == metric)
                for metric in set(h.metric for h in self._history)
            },
        }


class RouteCache:
    """In-memory route cache keyed by graph state and route constraints."""

    def __init__(self) -> None:
        self._cache: dict[str, dict[str, Any]] = {}
        self.hits = 0
        self.misses = 0

    def get_or_compute(
        self,
        graph: WeightedGraph,
        source: str,
        destination: str,
        metric: str,
        blocked_routes: Iterable[tuple[str, str]] | None,
        producer: Callable[[], Any],
        *,
        constraints: dict[str, Any] | None = None,
    ):
        """Return a cached PathResult or compute and store a new one."""
        key = self.make_key(
            graph,
            source,
            destination,
            metric,
            blocked_routes,
            constraints=constraints,
        )

        if key in self._cache:
            self.hits += 1
            return self._deserialize_result(self._cache[key])

        self.misses += 1
        result = producer()
        self._cache[key] = self._serialize_result(result)
        return result

    def make_key(
        self,
        graph: WeightedGraph,
        source: str,
        destination: str,
        metric: str,
        blocked_routes: Iterable[tuple[str, str]] | None,
        *,
        constraints: dict[str, Any] | None = None,
    ) -> str:
        normalized_blocked = sorted(
            normalize_route_key(route_source, route_destination)
            for route_source, route_destination in blocked_routes or []
        )
        payload = {
            "graph": graph.fingerprint(),
            "source": source,
            "destination": destination,
            "metric": metric,
            "blocked_routes": normalized_blocked,
            "constraints": constraints or {},
        }
        return json.dumps(payload, sort_keys=True, separators=(",", ":"))

    def clear(self) -> None:
        self._cache.clear()
        self.hits = 0
        self.misses = 0

    @property
    def size(self) -> int:
        return len(self._cache)

    def stats(self) -> dict[str, int]:
        return {"size": self.size, "hits": self.hits, "misses": self.misses}

    def _serialize_result(self, result) -> dict[str, Any]:
        return {
            "route": list(result.route),
            "optimized_metric": result.optimized_metric,
            "optimized_value": result.optimized_value,
            "report": deepcopy(result.report),
        }

    def _deserialize_result(self, payload: dict[str, Any]):
        from .dijkstra import PathResult

        return PathResult(
            route=list(payload["route"]),
            optimized_metric=payload["optimized_metric"],
            optimized_value=payload["optimized_value"],
            report=deepcopy(payload["report"]),
        )
