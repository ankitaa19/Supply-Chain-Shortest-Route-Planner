from __future__ import annotations

from pathlib import Path
import sys
import tempfile
import unittest

BACKEND_DIR = Path(__file__).resolve().parents[1] / "app.py" / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from supplychain_route_planner.dijkstra import dijkstra, top_k_routes
from supplychain_route_planner.export import export_batch_to_csv
from supplychain_route_planner.graph import WeightedGraph
from supplychain_route_planner.recommendation import DelayPredictor
from supplychain_route_planner.scenario_analysis import analyze_what_if_blockage


class RoutePlannerTests(unittest.TestCase):
    def setUp(self) -> None:
        self.graph = WeightedGraph()
        self.graph.add_route(
            "A",
            "B",
            distance_km=5,
            fuel_cost=50,
            toll_cost=10,
            transportation_cost=40,
            warehouse_cost=0,
            delivery_time_hr=1,
            traffic="Low",
            weather="Clear",
        )
        self.graph.add_route(
            "B",
            "D",
            distance_km=5,
            fuel_cost=50,
            toll_cost=10,
            transportation_cost=40,
            warehouse_cost=0,
            delivery_time_hr=1,
            traffic="Low",
            weather="Clear",
        )
        self.graph.add_route(
            "A",
            "C",
            distance_km=3,
            fuel_cost=80,
            toll_cost=20,
            transportation_cost=60,
            warehouse_cost=0,
            delivery_time_hr=2,
            traffic="High",
            weather="Rain",
        )
        self.graph.add_route(
            "C",
            "D",
            distance_km=3,
            fuel_cost=80,
            toll_cost=20,
            transportation_cost=60,
            warehouse_cost=0,
            delivery_time_hr=2,
            traffic="High",
            weather="Rain",
        )
        self.graph.add_route(
            "B",
            "C",
            distance_km=1,
            fuel_cost=5,
            toll_cost=0,
            transportation_cost=5,
            warehouse_cost=0,
            delivery_time_hr=0.25,
            traffic="Low",
            weather="Clear",
        )

    def test_dijkstra_optimizes_by_cost(self) -> None:
        result = dijkstra(self.graph, "A", "D", metric="cost")

        self.assertEqual(result.route, ["A", "B", "D"])
        self.assertEqual(result.optimized_value, 200)
        self.assertEqual(result.report["delivery_time_hr"], 2)

    def test_dijkstra_optimizes_by_distance(self) -> None:
        result = dijkstra(self.graph, "A", "D", metric="distance")

        self.assertEqual(result.route, ["A", "C", "D"])
        self.assertEqual(result.optimized_value, 6)

    def test_blocked_route_recalculates_path(self) -> None:
        result = dijkstra(
            self.graph,
            "A",
            "D",
            metric="cost",
            blocked_routes=[("A", "B")],
        )

        self.assertEqual(result.route, ["A", "C", "B", "D"])
        self.assertEqual(result.report["total_cost"], 270)

    def test_top_k_routes_are_sorted_by_metric(self) -> None:
        routes = top_k_routes(self.graph, "A", "D", metric="cost", k=3)

        self.assertEqual(len(routes), 3)
        self.assertEqual(routes[0].route, ["A", "B", "D"])
        self.assertLessEqual(routes[0].optimized_value, routes[1].optimized_value)
        self.assertLessEqual(routes[1].optimized_value, routes[2].optimized_value)

    def test_delay_predictor_scores_high_risk_edge(self) -> None:
        predictor = DelayPredictor()
        edge = self.graph.get_edge("A", "C")

        prediction = predictor.predict_edge(edge)

        self.assertIn(prediction.label, {"High Delay", "Low Delay"})
        self.assertGreaterEqual(prediction.probability, 0)
        self.assertLessEqual(prediction.probability, 1)

    def test_what_if_returns_non_viable_when_blockages_disconnect_route(self) -> None:
        result = analyze_what_if_blockage(
            self.graph,
            "A",
            "D",
            blocked_routes=[("A", "B"), ("A", "C")],
            metric="cost",
        )

        self.assertFalse(result.is_viable)
        self.assertEqual(result.alternative_route, [])
        self.assertIn("No available route", result.message)

    def test_batch_export_accepts_backend_result_shape(self) -> None:
        rows = [
            {
                "shipment_id": "S1",
                "source": "A",
                "destination": "D",
                "route": ["A", "B", "D"],
                "total_cost": 200.0,
                "total_time": 2.0,
                "status": "success",
            }
        ]

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = Path(tmpdir) / "batch.csv"
            exported = export_batch_to_csv(str(output_path), rows)

            self.assertEqual(exported, str(output_path))
            contents = output_path.read_text()
            self.assertIn("S1", contents)
            self.assertIn("success", contents)


if __name__ == "__main__":
    unittest.main()
