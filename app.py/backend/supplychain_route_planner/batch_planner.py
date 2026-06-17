"""Batch route planning for multiple shipments."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .dijkstra import dijkstra, PathResult
from .graph import WeightedGraph
from .history import RouteCache


@dataclass(frozen=True)
class ShipmentRequest:
    """Single shipment optimization request."""

    shipment_id: str
    source: str
    destination: str
    metric: str = "cost"
    budget: float | None = None
    blocked_routes: Iterable[tuple[str, str]] | None = None
    season: str = "Summer"
    apply_clearance_delays: bool = False
    apply_region_delays: bool = False


@dataclass(frozen=True)
class ShipmentResult:
    """Optimized route for a shipment."""

    shipment_id: str
    source: str
    destination: str
    route: list[str]
    optimized_metric: str
    optimized_value: float
    total_cost: float
    total_time: float
    total_distance: float
    status: str  # "success", "no_route_found", "budget_exceeded"
    message: str


def batch_plan_routes(
    graph: WeightedGraph,
    shipments: list[ShipmentRequest],
    route_cache: RouteCache | None = None,
) -> list[ShipmentResult]:
    """Optimize routes for multiple shipments simultaneously.

    Processes each shipment independently and returns results.
    """
    results: list[ShipmentResult] = []

    for shipment in shipments:
        try:
            shipment_graph = graph.with_route_conditions(
                season=shipment.season,
                apply_clearance_delays=shipment.apply_clearance_delays,
                apply_region_delays=shipment.apply_region_delays,
            )

            # Check if budget constraint is provided
            if shipment.budget is not None:
                # Try to find a route within budget
                path_result = _optimize_shipment(
                    shipment_graph,
                    shipment,
                    route_cache,
                )

                if path_result.report["total_cost"] > shipment.budget:
                    result = ShipmentResult(
                        shipment_id=shipment.shipment_id,
                        source=shipment.source,
                        destination=shipment.destination,
                        route=[],
                        optimized_metric=shipment.metric,
                        optimized_value=0.0,
                        total_cost=path_result.report["total_cost"],
                        total_time=path_result.report["delivery_time_hr"],
                        total_distance=path_result.report["distance_km"],
                        status="budget_exceeded",
                        message=f"Best route costs ₹{path_result.report['total_cost']:.0f}, exceeds budget of ₹{shipment.budget:.0f}",
                    )
                else:
                    result = ShipmentResult(
                        shipment_id=shipment.shipment_id,
                        source=shipment.source,
                        destination=shipment.destination,
                        route=path_result.route,
                        optimized_metric=shipment.metric,
                        optimized_value=path_result.optimized_value,
                        total_cost=path_result.report["total_cost"],
                        total_time=path_result.report["delivery_time_hr"],
                        total_distance=path_result.report["distance_km"],
                        status="success",
                        message="Route optimized successfully",
                    )
            else:
                # No budget constraint, just optimize
                path_result = _optimize_shipment(
                    shipment_graph,
                    shipment,
                    route_cache,
                )

                result = ShipmentResult(
                    shipment_id=shipment.shipment_id,
                    source=shipment.source,
                    destination=shipment.destination,
                    route=path_result.route,
                    optimized_metric=shipment.metric,
                    optimized_value=path_result.optimized_value,
                    total_cost=path_result.report["total_cost"],
                    total_time=path_result.report["delivery_time_hr"],
                    total_distance=path_result.report["distance_km"],
                    status="success",
                    message="Route optimized successfully",
                )

        except ValueError as e:
            result = ShipmentResult(
                shipment_id=shipment.shipment_id,
                source=shipment.source,
                destination=shipment.destination,
                route=[],
                optimized_metric=shipment.metric,
                optimized_value=0.0,
                total_cost=0.0,
                total_time=0.0,
                total_distance=0.0,
                status="no_route_found",
                message=str(e),
            )

        results.append(result)

    return results


def _optimize_shipment(
    graph: WeightedGraph,
    shipment: ShipmentRequest,
    route_cache: RouteCache | None,
) -> PathResult:
    if route_cache is None:
        return dijkstra(
            graph,
            shipment.source,
            shipment.destination,
            metric=shipment.metric,
            blocked_routes=shipment.blocked_routes,
        )

    return route_cache.get_or_compute(
        graph,
        shipment.source,
        shipment.destination,
        shipment.metric,
        shipment.blocked_routes,
        lambda: dijkstra(
            graph,
            shipment.source,
            shipment.destination,
            metric=shipment.metric,
            blocked_routes=shipment.blocked_routes,
        ),
        constraints={
            "budget": shipment.budget,
            "season": shipment.season,
            "apply_clearance_delays": shipment.apply_clearance_delays,
            "apply_region_delays": shipment.apply_region_delays,
        },
    )
