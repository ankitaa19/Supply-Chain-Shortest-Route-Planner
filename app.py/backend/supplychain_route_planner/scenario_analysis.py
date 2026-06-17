"""What-if scenario analysis for supply chain routes."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .dijkstra import dijkstra
from .graph import WeightedGraph


@dataclass(frozen=True)
class ScenarioResult:
    """Before/after comparison of route changes."""

    original_route: list[str]
    original_cost: float
    original_time: float
    alternative_route: list[str]
    alternative_cost: float
    alternative_time: float
    cost_difference: float
    time_difference: float
    is_viable: bool
    message: str


def analyze_what_if_blockage(
    graph: WeightedGraph,
    source: str,
    destination: str,
    blocked_routes: Iterable[tuple[str, str]],
    metric: str = "cost",
    season: str = "Summer",
    apply_clearance_delays: bool = False,
    apply_region_delays: bool = False,
) -> ScenarioResult:
    """Analyze impact of blocking specific routes.

    Shows before/after comparison when edges are blocked.
    """
    graph = graph.with_route_conditions(
        season=season,
        apply_clearance_delays=apply_clearance_delays,
        apply_region_delays=apply_region_delays,
    )

    # Get original best route
    original = dijkstra(
        graph,
        source,
        destination,
        metric=metric,
        blocked_routes=None,
    )

    # Convert to set for blocking
    blocked_set = set(blocked_routes)

    # Get alternative route with blockages
    try:
        alternative = dijkstra(
            graph,
            source,
            destination,
            metric=metric,
            blocked_routes=list(blocked_set),
        )
    except ValueError as exc:
        return ScenarioResult(
            original_route=original.route,
            original_cost=original.report["total_cost"],
            original_time=original.report["delivery_time_hr"],
            alternative_route=[],
            alternative_cost=0.0,
            alternative_time=0.0,
            cost_difference=0.0,
            time_difference=0.0,
            is_viable=False,
            message=str(exc),
        )

    # Calculate differences
    cost_diff = alternative.report["total_cost"] - original.report["total_cost"]
    time_diff = alternative.report["delivery_time_hr"] - original.report["delivery_time_hr"]

    # Check if routes are the same
    same_route = original.route == alternative.route

    if same_route:
        message = "Blocked routes do not affect the optimal path."
        is_viable = True
    elif cost_diff > 0:
        message = f"Route cost increases by ₹{cost_diff:.0f} due to blockage."
        is_viable = True
    else:
        message = "Alternative route is cheaper due to blockage."
        is_viable = True

    return ScenarioResult(
        original_route=original.route,
        original_cost=original.report["total_cost"],
        original_time=original.report["delivery_time_hr"],
        alternative_route=alternative.route,
        alternative_cost=alternative.report["total_cost"],
        alternative_time=alternative.report["delivery_time_hr"],
        cost_difference=cost_diff,
        time_difference=time_diff,
        is_viable=is_viable,
        message=message,
    )


def simulate_budget_constraint(
    graph: WeightedGraph,
    source: str,
    destination: str,
    budget: float,
    metric: str = "cost",
    season: str = "Summer",
    apply_clearance_delays: bool = False,
    apply_region_delays: bool = False,
) -> dict:
    """Simulate routing with budget constraint.

    Returns whether a route exists within budget.
    """
    graph = graph.with_route_conditions(
        season=season,
        apply_clearance_delays=apply_clearance_delays,
        apply_region_delays=apply_region_delays,
    )

    try:
        result = dijkstra(graph, source, destination, metric=metric)

        if result.report["total_cost"] <= budget:
            return {
                "feasible": True,
                "route": result.route,
                "cost": result.report["total_cost"],
                "budget": budget,
                "remaining": budget - result.report["total_cost"],
                "message": f"Route found within budget. Remaining: ₹{budget - result.report['total_cost']:.0f}",
            }
        else:
            return {
                "feasible": False,
                "route": result.route,
                "cost": result.report["total_cost"],
                "budget": budget,
                "excess": result.report["total_cost"] - budget,
                "message": f"Cheapest route costs ₹{result.report['total_cost']:.0f}, exceeds budget by ₹{result.report['total_cost'] - budget:.0f}",
            }
    except ValueError as e:
        return {
            "feasible": False,
            "route": [],
            "cost": 0.0,
            "budget": budget,
            "message": str(e),
        }


def compare_scenarios(
    graph: WeightedGraph,
    source: str,
    destination: str,
    scenarios: list[dict],
    metric: str = "cost",
    season: str = "Summer",
    apply_clearance_delays: bool = False,
    apply_region_delays: bool = False,
) -> list[dict]:
    """Compare multiple what-if scenarios.

    Each scenario is {name: str, blocked_routes: list[tuple]}
    """
    graph = graph.with_route_conditions(
        season=season,
        apply_clearance_delays=apply_clearance_delays,
        apply_region_delays=apply_region_delays,
    )
    results = []

    for scenario in scenarios:
        original = dijkstra(graph, source, destination, metric=metric)

        if scenario.get("blocked_routes"):
            result = analyze_what_if_blockage(
                graph,
                source,
                destination,
                scenario["blocked_routes"],
                metric=metric,
            )
        else:
            result = ScenarioResult(
                original_route=original.route,
                original_cost=original.report["total_cost"],
                original_time=original.report["delivery_time_hr"],
                alternative_route=original.route,
                alternative_cost=original.report["total_cost"],
                alternative_time=original.report["delivery_time_hr"],
                cost_difference=0,
                time_difference=0,
                is_viable=True,
                message="No blockages in this scenario",
            )

        results.append(
            {
                "scenario_name": scenario.get("name", "Scenario"),
                "original_route": result.original_route,
                "alternative_route": result.alternative_route,
                "original_cost": result.original_cost,
                "alternative_cost": result.alternative_cost,
                "cost_difference": result.cost_difference,
                "time_difference": result.time_difference,
                "is_viable": result.is_viable,
                "message": result.message,
            }
        )

    return results
