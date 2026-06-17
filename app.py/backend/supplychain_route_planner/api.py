"""FastAPI server for programmatic access to route optimization."""

from __future__ import annotations

from typing import Any

try:
    from fastapi import FastAPI, HTTPException
    from fastapi.middleware.cors import CORSMiddleware
    from pydantic import BaseModel

    FASTAPI_AVAILABLE = True
except ImportError:  # pragma: no cover
    FASTAPI_AVAILABLE = False
    BaseModel = None  # type: ignore


class RouteRequest(BaseModel):
    """Single route optimization request."""

    source: str
    destination: str
    metric: str = "cost"
    blocked_routes: list[tuple[str, str]] | None = None
    season: str = "Summer"
    apply_clearance_delays: bool = False
    apply_region_delays: bool = False


class BatchShipmentRequest(BaseModel):
    """Batch shipment planning request."""

    shipments: list[dict[str, Any]]


class RouteResponse(BaseModel):
    """Response with optimized route."""

    route: list[str]
    total_cost: float
    delivery_time_hr: float
    distance_km: float
    optimized_metric: str
    report: dict[str, Any]


class ErrorResponse(BaseModel):
    """Error response."""

    error: str
    message: str


def create_api_app(graph_loader):
    """Create FastAPI application for route optimization.

    Args:
        graph_loader: Callable that returns a WeightedGraph
    """
    if not FASTAPI_AVAILABLE:
        raise ImportError("FastAPI is required for API server. Install with: pip install fastapi uvicorn")

    app = FastAPI(
        title="Supply Chain Route Optimizer API",
        description="Optimize transportation routes using Dijkstra Algorithm",
        version="1.0.0",
    )

    # Add CORS middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Import here to avoid circular imports
    from .dijkstra import dijkstra, top_k_routes
    from .batch_planner import batch_plan_routes, ShipmentRequest
    from .scenario_analysis import analyze_what_if_blockage
    from .history import RouteCache, RouteHistoryStore

    graph = graph_loader()
    history_store = RouteHistoryStore()
    route_cache = RouteCache()

    @app.get("/")
    def read_root():
        """API root endpoint."""
        return {
            "name": "Supply Chain Route Optimizer API",
            "version": "1.0.0",
            "endpoints": [
                "/api/optimize-route",
                "/api/batch-plan",
                "/api/alternatives",
                "/api/what-if",
                "/api/history",
                "/api/statistics",
            ],
        }

    @app.post("/api/optimize-route", response_model=RouteResponse)
    def optimize_route(request: RouteRequest):
        """Optimize a single route.

        Returns the best route based on selected metric (cost, distance, time).
        """
        try:
            conditioned_graph = _conditioned_graph(graph, request)
            result = route_cache.get_or_compute(
                conditioned_graph,
                request.source,
                request.destination,
                request.metric,
                request.blocked_routes,
                lambda: dijkstra(
                    conditioned_graph,
                    request.source,
                    request.destination,
                    metric=request.metric,
                    blocked_routes=request.blocked_routes,
                ),
                constraints=_request_constraints(request),
            )

            # Store in history
            history_store.add_entry(
                source=request.source,
                destination=request.destination,
                route=result.route,
                metric=request.metric,
                total_cost=result.report["total_cost"],
                delivery_time_hr=result.report["delivery_time_hr"],
                distance_km=result.report["distance_km"],
            )

            return RouteResponse(
                route=result.route,
                total_cost=result.report["total_cost"],
                delivery_time_hr=result.report["delivery_time_hr"],
                distance_km=result.report["distance_km"],
                optimized_metric=request.metric,
                report=result.report,
            )
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

    @app.post("/api/batch-plan")
    def batch_plan(request: BatchShipmentRequest):
        """Plan routes for multiple shipments.

        Process multiple shipment requests and return optimized routes.
        """
        try:
            shipments = [
                ShipmentRequest(
                    shipment_id=str(i),
                    source=s["source"],
                    destination=s["destination"],
                    metric=s.get("metric", "cost"),
                    budget=s.get("budget"),
                    blocked_routes=s.get("blocked_routes"),
                    season=s.get("season", "Summer"),
                    apply_clearance_delays=s.get("apply_clearance_delays", False),
                    apply_region_delays=s.get("apply_region_delays", False),
                )
                for i, s in enumerate(request.shipments)
            ]

            results = batch_plan_routes(graph, shipments, route_cache=route_cache)

            return {
                "shipments": [
                    {
                        "shipment_id": r.shipment_id,
                        "source": r.source,
                        "destination": r.destination,
                        "route": r.route,
                        "total_cost": r.total_cost,
                        "delivery_time_hr": r.total_time,
                        "distance_km": r.total_distance,
                        "status": r.status,
                        "message": r.message,
                    }
                    for r in results
                ],
                "total_cost": sum(r.total_cost for r in results if r.status == "success"),
                "total_time": sum(r.total_time for r in results if r.status == "success"),
            }
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))

    @app.post("/api/alternatives")
    def get_alternatives(request: RouteRequest):
        """Get top alternative routes.

        Returns k best alternative routes.
        """
        try:
            conditioned_graph = _conditioned_graph(graph, request)
            alternatives = top_k_routes(
                conditioned_graph,
                request.source,
                request.destination,
                metric=request.metric,
                k=5,
                blocked_routes=request.blocked_routes,
            )

            return {
                "source": request.source,
                "destination": request.destination,
                "metric": request.metric,
                "alternatives": [
                    {
                        "route": alt.route,
                        "total_cost": alt.report["total_cost"],
                        "delivery_time_hr": alt.report["delivery_time_hr"],
                        "distance_km": alt.report["distance_km"],
                    }
                    for alt in alternatives
                ],
            }
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

    @app.post("/api/what-if")
    def what_if_scenario(request: RouteRequest):
        """Analyze what-if scenario with blocked routes.

        Shows impact of blocking specific routes.
        """
        try:
            if not request.blocked_routes:
                raise ValueError("blocked_routes must be provided for what-if analysis")

            result = analyze_what_if_blockage(
                graph,
                request.source,
                request.destination,
                request.blocked_routes,
                metric=request.metric,
                season=request.season,
                apply_clearance_delays=request.apply_clearance_delays,
                apply_region_delays=request.apply_region_delays,
            )

            return {
                "original_route": result.original_route,
                "original_cost": result.original_cost,
                "original_time": result.original_time,
                "alternative_route": result.alternative_route,
                "alternative_cost": result.alternative_cost,
                "alternative_time": result.alternative_time,
                "cost_difference": result.cost_difference,
                "time_difference": result.time_difference,
                "message": result.message,
            }
        except Exception as e:
            raise HTTPException(status_code=400, detail=str(e))

    @app.get("/api/history")
    def get_history(limit: int = 10):
        """Get recent route search history.

        Returns the most recent route searches.
        """
        recent = history_store.get_recent(limit)
        return {
            "history": [
                {
                    "timestamp": h.timestamp,
                    "source": h.source,
                    "destination": h.destination,
                    "route": h.route,
                    "metric": h.metric,
                    "total_cost": h.total_cost,
                    "delivery_time_hr": h.delivery_time_hr,
                    "status": h.status,
                }
                for h in recent
            ]
        }

    @app.get("/api/statistics")
    def get_statistics():
        """Get statistics from route history."""
        return {**history_store.get_statistics(), "route_cache": route_cache.stats()}

    @app.get("/api/nodes")
    def get_nodes():
        """Get list of all warehouse nodes."""
        return {"nodes": sorted(graph.nodes)}

    return app


def _conditioned_graph(graph, request: RouteRequest):
    return graph.with_route_conditions(
        season=request.season,
        apply_clearance_delays=request.apply_clearance_delays,
        apply_region_delays=request.apply_region_delays,
    )


def _request_constraints(request: RouteRequest) -> dict[str, Any]:
    return {
        "season": request.season,
        "apply_clearance_delays": request.apply_clearance_delays,
        "apply_region_delays": request.apply_region_delays,
    }


if __name__ == "__main__":
    # Example: Run API server
    from supplychain_route_planner.sample_data import load_sample_graph
    import uvicorn

    app = create_api_app(load_sample_graph)
    uvicorn.run(app, host="0.0.0.0", port=8000)
