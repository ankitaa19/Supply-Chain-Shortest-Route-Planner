"""Heap-based Dijkstra and alternative route search."""

from __future__ import annotations

from dataclasses import dataclass
import heapq
from typing import Iterable

from .analytics import calculate_route_report
from .graph import BlockedRoutes, WeightedGraph, normalize_route_key


SUPPORTED_METRICS = {
    "cost": "total_cost",
    "distance": "distance_km",
    "time": "delivery_time_hr",
}


@dataclass(frozen=True)
class PathResult:
    """Computed route and its aggregated metrics."""

    route: list[str]
    optimized_metric: str
    optimized_value: float
    report: dict


def dijkstra(
    graph: WeightedGraph,
    source: str,
    destination: str,
    metric: str = "cost",
    blocked_routes: Iterable[tuple[str, str]] | None = None,
) -> PathResult:
    """Compute the shortest path by cost, distance, or delivery time.

    A min heap selects the next node with the smallest known score, giving
    O((V + E) log V) complexity for non-negative edge weights.
    """
    metric = _validate_metric(metric)
    graph.validate_node(source)
    graph.validate_node(destination)

    blocked = _blocked_set(blocked_routes)
    distances = {node: float("inf") for node in graph.nodes}
    previous: dict[str, str | None] = {node: None for node in graph.nodes}
    distances[source] = 0.0

    heap: list[tuple[float, str]] = [(0.0, source)]

    while heap:
        current_score, node = heapq.heappop(heap)
        if current_score > distances[node]:
            continue
        if node == destination:
            break

        for neighbor, edge in graph.neighbors(node).items():
            if normalize_route_key(node, neighbor) in blocked:
                continue

            new_score = current_score + edge.weight_for(metric)
            if new_score < distances[neighbor]:
                distances[neighbor] = new_score
                previous[neighbor] = node
                heapq.heappush(heap, (new_score, neighbor))

    if distances[destination] == float("inf"):
        raise ValueError(
            f"No available route from {source} to {destination}"
            + (" after applying blocked routes." if blocked else ".")
        )

    route = _reconstruct_path(previous, source, destination)
    report = calculate_route_report(graph, route)
    return PathResult(
        route=route,
        optimized_metric=metric,
        optimized_value=report[SUPPORTED_METRICS[metric]],
        report=report,
    )


def top_k_routes(
    graph: WeightedGraph,
    source: str,
    destination: str,
    metric: str = "cost",
    k: int = 3,
    blocked_routes: Iterable[tuple[str, str]] | None = None,
    max_hops: int | None = None,
) -> list[PathResult]:
    """Return up to k simple route alternatives ordered by the selected metric.

    This uses a priority queue over partial paths. It is intentionally small and
    readable for project demonstration, while still relying on heap ordering.
    """
    metric = _validate_metric(metric)
    graph.validate_node(source)
    graph.validate_node(destination)

    blocked = _blocked_set(blocked_routes)
    max_hops = max_hops or max(2, len(graph.nodes) - 1)
    heap: list[tuple[float, list[str]]] = [(0.0, [source])]
    results: list[PathResult] = []
    seen_routes: set[tuple[str, ...]] = set()

    while heap and len(results) < k:
        score, path = heapq.heappop(heap)
        node = path[-1]

        if node == destination:
            route_key = tuple(path)
            if route_key not in seen_routes:
                report = calculate_route_report(graph, path)
                results.append(
                    PathResult(
                        route=path,
                        optimized_metric=metric,
                        optimized_value=report[SUPPORTED_METRICS[metric]],
                        report=report,
                    )
                )
                seen_routes.add(route_key)
            continue

        if len(path) - 1 >= max_hops:
            continue

        for neighbor, edge in graph.neighbors(node).items():
            if neighbor in path:
                continue
            if normalize_route_key(node, neighbor) in blocked:
                continue
            heapq.heappush(heap, (score + edge.weight_for(metric), path + [neighbor]))

    return results


def _validate_metric(metric: str) -> str:
    normalized = metric.lower().strip()
    if normalized not in SUPPORTED_METRICS:
        valid = ", ".join(sorted(SUPPORTED_METRICS))
        raise ValueError(f"Unsupported metric '{metric}'. Choose one of: {valid}.")
    return normalized


def _blocked_set(routes: Iterable[tuple[str, str]] | None) -> BlockedRoutes:
    return {normalize_route_key(source, destination) for source, destination in routes or []}


def _reconstruct_path(
    previous: dict[str, str | None],
    source: str,
    destination: str,
) -> list[str]:
    route = [destination]
    node = destination
    while node != source:
        node = previous[node]
        if node is None:
            raise ValueError(f"No available route from {source} to {destination}.")
        route.append(node)
    route.reverse()
    return route
