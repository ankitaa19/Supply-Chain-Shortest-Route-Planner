"""Weighted graph model for supply chain routes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


BlockedRoutes = set[tuple[str, str]]


@dataclass(frozen=True)
class RouteEdge:
    """A transportation route with all weights needed by the planner."""

    destination: str
    distance_km: float
    fuel_cost: float
    toll_cost: float
    transportation_cost: float
    warehouse_cost: float
    delivery_time_hr: float
    traffic: str = "Medium"
    weather: str = "Clear"

    @property
    def total_cost(self) -> float:
        return (
            self.fuel_cost
            + self.toll_cost
            + self.transportation_cost
            + self.warehouse_cost
        )

    def weight_for(self, metric: str) -> float:
        if metric == "cost":
            return self.total_cost
        if metric == "distance":
            return self.distance_km
        if metric == "time":
            return self.delivery_time_hr
        raise ValueError(f"Unsupported metric: {metric}")


class WeightedGraph:
    """Adjacency-list graph where every edge has distance, cost, and time."""

    def __init__(self) -> None:
        self._adjacency: dict[str, dict[str, RouteEdge]] = {}

    @property
    def nodes(self) -> list[str]:
        return sorted(self._adjacency)

    def add_node(self, node: str) -> None:
        self._adjacency.setdefault(node, {})

    def add_route(
        self,
        source: str,
        destination: str,
        *,
        distance_km: float,
        fuel_cost: float,
        toll_cost: float,
        transportation_cost: float,
        warehouse_cost: float,
        delivery_time_hr: float,
        traffic: str = "Medium",
        weather: str = "Clear",
        bidirectional: bool = True,
    ) -> None:
        self.add_node(source)
        self.add_node(destination)
        self._adjacency[source][destination] = RouteEdge(
            destination=destination,
            distance_km=distance_km,
            fuel_cost=fuel_cost,
            toll_cost=toll_cost,
            transportation_cost=transportation_cost,
            warehouse_cost=warehouse_cost,
            delivery_time_hr=delivery_time_hr,
            traffic=traffic,
            weather=weather,
        )
        if bidirectional:
            self._adjacency[destination][source] = RouteEdge(
                destination=source,
                distance_km=distance_km,
                fuel_cost=fuel_cost,
                toll_cost=toll_cost,
                transportation_cost=transportation_cost,
                warehouse_cost=warehouse_cost,
                delivery_time_hr=delivery_time_hr,
                traffic=traffic,
                weather=weather,
            )

    def neighbors(self, node: str) -> dict[str, RouteEdge]:
        self.validate_node(node)
        return self._adjacency[node]

    def get_edge(self, source: str, destination: str) -> RouteEdge:
        self.validate_node(source)
        try:
            return self._adjacency[source][destination]
        except KeyError as exc:
            raise ValueError(f"No route exists from {source} to {destination}.") from exc

    def iter_routes(self) -> Iterable[tuple[str, str, RouteEdge]]:
        yielded: set[tuple[str, str]] = set()
        for source, neighbors in self._adjacency.items():
            for destination, edge in neighbors.items():
                key = normalize_route_key(source, destination)
                if key in yielded:
                    continue
                yielded.add(key)
                yield source, destination, edge

    def validate_node(self, node: str) -> None:
        if node not in self._adjacency:
            raise ValueError(f"Unknown warehouse: {node}")


def normalize_route_key(source: str, destination: str) -> tuple[str, str]:
    """Normalize an undirected route so blocked-route matching is stable."""
    return tuple(sorted((source, destination)))
