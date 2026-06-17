"""Weighted graph model for supply chain routes."""

from __future__ import annotations

from dataclasses import dataclass, field, replace
import hashlib
import json
from typing import Iterable


BlockedRoutes = set[tuple[str, str]]

SUPPORTED_SEASONS = ("Summer", "Monsoon", "Winter", "Festival Season")

SEASON_RULES = {
    "Summer": {"time": 1.0, "cost": 1.0, "risk": 1.0},
    "Monsoon": {"time": 1.14, "cost": 1.06, "risk": 1.18},
    "Winter": {"time": 1.08, "cost": 1.03, "risk": 1.12},
    "Festival Season": {"time": 1.18, "cost": 1.08, "risk": 1.2},
}

TERRAIN_RULES = {
    "Plain": {"time": 1.0, "cost": 1.0, "risk": 0.0},
    "Coastal": {"time": 1.08, "cost": 1.04, "risk": 0.08},
    "Mountain": {"time": 1.18, "cost": 1.07, "risk": 0.14},
    "Urban": {"time": 1.12, "cost": 1.06, "risk": 0.1},
    "Industrial": {"time": 1.07, "cost": 1.05, "risk": 0.06},
    "Border": {"time": 1.1, "cost": 1.05, "risk": 0.12},
}

CONGESTION_RULES = {
    "Low": {"time": 0.98, "cost": 1.0, "risk": -0.02},
    "Medium": {"time": 1.0, "cost": 1.0, "risk": 0.0},
    "High": {"time": 1.12, "cost": 1.05, "risk": 0.12},
    "Severe": {"time": 1.22, "cost": 1.1, "risk": 0.2},
}

INFRASTRUCTURE_RULES = {
    "Good": {"time": 1.0, "cost": 1.0, "risk": 0.0},
    "Average": {"time": 1.06, "cost": 1.03, "risk": 0.06},
    "Poor": {"time": 1.16, "cost": 1.08, "risk": 0.14},
}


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
    region: str = "General"
    terrain: str = "Plain"
    congestion_level: str = "Medium"
    infrastructure_quality: str = "Good"
    international: bool = False
    clearance_delay_hr: float = 0.0
    inspection_delay_hr: float = 0.0
    port_delay_hr: float = 0.0
    risk_probability: float | None = None
    applied_season: str = "Base"
    adjustment_notes: tuple[str, ...] = field(default_factory=tuple)

    @property
    def total_cost(self) -> float:
        return (
            self.fuel_cost
            + self.toll_cost
            + self.transportation_cost
            + self.warehouse_cost
        )

    @property
    def total_clearance_delay_hr(self) -> float:
        return self.clearance_delay_hr + self.inspection_delay_hr + self.port_delay_hr

    @property
    def delay_risk(self) -> float:
        if self.risk_probability is not None:
            return _clamp_risk(self.risk_probability)

        score = 0.12
        if self.traffic == "High":
            score += 0.22
        elif self.traffic == "Medium":
            score += 0.1
        if self.weather in {"Rain", "Fog"}:
            score += 0.2
        if self.distance_km >= 800:
            score += 0.08
        if self.total_clearance_delay_hr:
            score += min(0.18, self.total_clearance_delay_hr * 0.02)
        if self.international:
            score += 0.08
        return _clamp_risk(score)

    def weight_for(self, metric: str) -> float:
        if metric == "cost":
            return self.total_cost
        if metric == "distance":
            return self.distance_km
        if metric == "time":
            return self.delivery_time_hr
        raise ValueError(f"Unsupported metric: {metric}")

    def adjusted_for_conditions(
        self,
        *,
        season: str = "Summer",
        apply_clearance_delays: bool = False,
        apply_region_delays: bool = False,
    ) -> RouteEdge:
        """Return this route with business-condition modifiers applied."""
        season = _validate_season(season)
        time_multiplier, cost_multiplier, risk_multiplier, notes = _season_impact(
            self,
            season,
        )

        risk = self.delay_risk * risk_multiplier

        if apply_region_delays:
            region_time, region_cost, region_risk, region_notes = _regional_impact(self)
            time_multiplier *= region_time
            cost_multiplier *= region_cost
            risk += region_risk
            notes.extend(region_notes)

        clearance_delay = 0.0
        if apply_clearance_delays and (self.international or self.total_clearance_delay_hr):
            clearance_delay = self.total_clearance_delay_hr
            if clearance_delay:
                risk += min(0.2, 0.08 + clearance_delay * 0.015)
                notes.append(f"clearance delay +{clearance_delay:.1f} hr")

        adjusted_fuel_cost = self.fuel_cost * cost_multiplier
        adjusted_transportation_cost = (
            self.transportation_cost * cost_multiplier + clearance_delay * 125
        )

        return replace(
            self,
            fuel_cost=adjusted_fuel_cost,
            toll_cost=self.toll_cost * cost_multiplier,
            transportation_cost=adjusted_transportation_cost,
            warehouse_cost=self.warehouse_cost * cost_multiplier,
            delivery_time_hr=(self.delivery_time_hr * time_multiplier) + clearance_delay,
            risk_probability=_clamp_risk(risk),
            applied_season=season,
            adjustment_notes=tuple(notes),
        )

    def cache_signature(self) -> dict:
        return {
            "destination": self.destination,
            "distance_km": round(self.distance_km, 4),
            "fuel_cost": round(self.fuel_cost, 4),
            "toll_cost": round(self.toll_cost, 4),
            "transportation_cost": round(self.transportation_cost, 4),
            "warehouse_cost": round(self.warehouse_cost, 4),
            "delivery_time_hr": round(self.delivery_time_hr, 4),
            "traffic": self.traffic,
            "weather": self.weather,
            "region": self.region,
            "terrain": self.terrain,
            "congestion_level": self.congestion_level,
            "infrastructure_quality": self.infrastructure_quality,
            "international": self.international,
            "clearance_delay_hr": round(self.clearance_delay_hr, 4),
            "inspection_delay_hr": round(self.inspection_delay_hr, 4),
            "port_delay_hr": round(self.port_delay_hr, 4),
            "risk_probability": (
                None
                if self.risk_probability is None
                else round(self.risk_probability, 4)
            ),
            "applied_season": self.applied_season,
        }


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
        region: str = "General",
        terrain: str = "Plain",
        congestion_level: str = "Medium",
        infrastructure_quality: str = "Good",
        international: bool = False,
        clearance_delay_hr: float = 0.0,
        inspection_delay_hr: float = 0.0,
        port_delay_hr: float = 0.0,
        risk_probability: float | None = None,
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
            region=region,
            terrain=terrain,
            congestion_level=congestion_level,
            infrastructure_quality=infrastructure_quality,
            international=international,
            clearance_delay_hr=clearance_delay_hr,
            inspection_delay_hr=inspection_delay_hr,
            port_delay_hr=port_delay_hr,
            risk_probability=risk_probability,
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
                region=region,
                terrain=terrain,
                congestion_level=congestion_level,
                infrastructure_quality=infrastructure_quality,
                international=international,
                clearance_delay_hr=clearance_delay_hr,
                inspection_delay_hr=inspection_delay_hr,
                port_delay_hr=port_delay_hr,
                risk_probability=risk_probability,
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

    def with_route_conditions(
        self,
        *,
        season: str = "Summer",
        apply_clearance_delays: bool = False,
        apply_region_delays: bool = False,
    ) -> WeightedGraph:
        """Build a graph whose edge weights reflect seasonal and route rules."""
        adjusted = WeightedGraph()
        for node in self._adjacency:
            adjusted.add_node(node)

        for source, neighbors in self._adjacency.items():
            for destination, edge in neighbors.items():
                adjusted._adjacency[source][destination] = edge.adjusted_for_conditions(
                    season=season,
                    apply_clearance_delays=apply_clearance_delays,
                    apply_region_delays=apply_region_delays,
                )
        return adjusted

    def fingerprint(self) -> str:
        """Stable graph signature used to invalidate cached route results."""
        payload = []
        for source in sorted(self._adjacency):
            for destination in sorted(self._adjacency[source]):
                payload.append(
                    {
                        "source": source,
                        **self._adjacency[source][destination].cache_signature(),
                    }
                )
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(encoded.encode("utf-8")).hexdigest()

    def validate_node(self, node: str) -> None:
        if node not in self._adjacency:
            raise ValueError(f"Unknown warehouse: {node}")


def normalize_route_key(source: str, destination: str) -> tuple[str, str]:
    """Normalize an undirected route so blocked-route matching is stable."""
    return tuple(sorted((source, destination)))


def _validate_season(season: str) -> str:
    for supported in SUPPORTED_SEASONS:
        if season.lower().strip() == supported.lower():
            return supported
    valid = ", ".join(SUPPORTED_SEASONS)
    raise ValueError(f"Unsupported season '{season}'. Choose one of: {valid}.")


def _season_impact(edge: RouteEdge, season: str) -> tuple[float, float, float, list[str]]:
    rule = SEASON_RULES[season]
    time_multiplier = rule["time"]
    cost_multiplier = rule["cost"]
    risk_multiplier = rule["risk"]
    notes = [] if season == "Summer" else [f"{season.lower()} conditions"]

    if season == "Monsoon" and (edge.weather == "Rain" or edge.terrain == "Coastal"):
        time_multiplier *= 1.18
        cost_multiplier *= 1.06
        risk_multiplier *= 1.16
        notes.append("rain or flooding exposure")
    elif season == "Winter" and (edge.weather == "Fog" or edge.region == "North"):
        time_multiplier *= 1.14
        cost_multiplier *= 1.03
        risk_multiplier *= 1.15
        notes.append("fog visibility exposure")
    elif season == "Festival Season" and (
        edge.traffic == "High" or edge.congestion_level in {"High", "Severe"}
    ):
        time_multiplier *= 1.2
        cost_multiplier *= 1.08
        risk_multiplier *= 1.18
        notes.append("festival congestion exposure")

    return time_multiplier, cost_multiplier, risk_multiplier, notes


def _regional_impact(edge: RouteEdge) -> tuple[float, float, float, list[str]]:
    terrain = TERRAIN_RULES.get(edge.terrain, TERRAIN_RULES["Plain"])
    congestion = CONGESTION_RULES.get(edge.congestion_level, CONGESTION_RULES["Medium"])
    infrastructure = INFRASTRUCTURE_RULES.get(
        edge.infrastructure_quality,
        INFRASTRUCTURE_RULES["Good"],
    )

    time_multiplier = terrain["time"] * congestion["time"] * infrastructure["time"]
    cost_multiplier = terrain["cost"] * congestion["cost"] * infrastructure["cost"]
    risk_delta = terrain["risk"] + congestion["risk"] + infrastructure["risk"]
    notes = []

    if edge.terrain != "Plain":
        notes.append(f"{edge.terrain.lower()} terrain")
    if edge.congestion_level not in {"Low", "Medium"}:
        notes.append(f"{edge.congestion_level.lower()} congestion")
    if edge.infrastructure_quality != "Good":
        notes.append(f"{edge.infrastructure_quality.lower()} infrastructure")

    return time_multiplier, cost_multiplier, risk_delta, notes


def _clamp_risk(value: float) -> float:
    return min(max(value, 0.0), 0.95)
