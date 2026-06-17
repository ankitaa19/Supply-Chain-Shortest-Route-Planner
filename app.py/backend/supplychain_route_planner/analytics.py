"""Route cost and delivery-time calculations."""

from __future__ import annotations

from typing import Any

from .graph import WeightedGraph


def calculate_route_report(graph: WeightedGraph, route: list[str]) -> dict[str, Any]:
    """Return aggregated distance, time, and cost components for a route."""
    if len(route) < 2:
        return {
            "distance_km": 0.0,
            "delivery_time_hr": 0.0,
            "fuel_cost": 0.0,
            "toll_cost": 0.0,
            "transportation_cost": 0.0,
            "warehouse_cost": 0.0,
            "total_cost": 0.0,
            "route_risk": 0.0,
            "clearance_delay_hr": 0.0,
            "legs": [],
        }

    totals = {
        "distance_km": 0.0,
        "delivery_time_hr": 0.0,
        "fuel_cost": 0.0,
        "toll_cost": 0.0,
        "transportation_cost": 0.0,
        "warehouse_cost": 0.0,
        "total_cost": 0.0,
        "route_risk": 0.0,
        "clearance_delay_hr": 0.0,
    }
    legs: list[dict[str, Any]] = []
    leg_risks: list[float] = []

    for source, destination in zip(route, route[1:]):
        edge = graph.get_edge(source, destination)
        leg = {
            "from": source,
            "to": destination,
            "distance_km": edge.distance_km,
            "delivery_time_hr": edge.delivery_time_hr,
            "fuel_cost": edge.fuel_cost,
            "toll_cost": edge.toll_cost,
            "transportation_cost": edge.transportation_cost,
            "warehouse_cost": edge.warehouse_cost,
            "total_cost": edge.total_cost,
            "traffic": edge.traffic,
            "weather": edge.weather,
            "region": edge.region,
            "terrain": edge.terrain,
            "congestion_level": edge.congestion_level,
            "infrastructure_quality": edge.infrastructure_quality,
            "international": edge.international,
            "clearance_delay_hr": edge.total_clearance_delay_hr,
            "risk_probability": edge.delay_risk,
            "applied_season": edge.applied_season,
            "adjustment_notes": list(edge.adjustment_notes),
        }
        legs.append(leg)
        leg_risks.append(edge.delay_risk)
        totals["distance_km"] += edge.distance_km
        totals["delivery_time_hr"] += edge.delivery_time_hr
        totals["fuel_cost"] += edge.fuel_cost
        totals["toll_cost"] += edge.toll_cost
        totals["transportation_cost"] += edge.transportation_cost
        totals["warehouse_cost"] += edge.warehouse_cost
        totals["total_cost"] += edge.total_cost
        totals["clearance_delay_hr"] += edge.total_clearance_delay_hr

    totals["route_risk"] = sum(leg_risks) / len(leg_risks) if leg_risks else 0.0
    return {**totals, "legs": legs}


def format_route(route: list[str]) -> str:
    """Create a display-friendly route string."""
    return " -> ".join(route)


def format_currency(value: float) -> str:
    """Format an amount in Indian Rupees."""
    return f"Rs. {value:,.0f}"
