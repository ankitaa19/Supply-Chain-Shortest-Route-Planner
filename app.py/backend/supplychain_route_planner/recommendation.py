"""Small ML recommendation layer for route delay risk."""

from __future__ import annotations

from dataclasses import dataclass

from .graph import RouteEdge, WeightedGraph

try:
    from sklearn.feature_extraction import DictVectorizer
    from sklearn.pipeline import Pipeline
    from sklearn.tree import DecisionTreeClassifier

    SKLEARN_AVAILABLE = True
except ModuleNotFoundError:  # pragma: no cover - exercised in environments without sklearn
    DictVectorizer = None
    DecisionTreeClassifier = None
    Pipeline = None
    SKLEARN_AVAILABLE = False


TRAINING_ROWS = [
    {"distance_km": 150, "delivery_time_hr": 3.0, "traffic": "High", "weather": "Clear", "delayed": "Yes"},
    {"distance_km": 170, "delivery_time_hr": 3.5, "traffic": "Medium", "weather": "Clear", "delayed": "No"},
    {"distance_km": 280, "delivery_time_hr": 5.0, "traffic": "High", "weather": "Rain", "delayed": "Yes"},
    {"distance_km": 410, "delivery_time_hr": 7.0, "traffic": "Low", "weather": "Clear", "delayed": "No"},
    {"distance_km": 470, "delivery_time_hr": 8.0, "traffic": "Medium", "weather": "Clear", "delayed": "No"},
    {"distance_km": 560, "delivery_time_hr": 9.0, "traffic": "Medium", "weather": "Rain", "delayed": "Yes"},
    {"distance_km": 600, "delivery_time_hr": 10.0, "traffic": "Medium", "weather": "Clear", "delayed": "No"},
    {"distance_km": 710, "delivery_time_hr": 11.0, "traffic": "High", "weather": "Clear", "delayed": "Yes"},
    {"distance_km": 810, "delivery_time_hr": 13.0, "traffic": "Medium", "weather": "Fog", "delayed": "Yes"},
    {"distance_km": 930, "delivery_time_hr": 14.0, "traffic": "Low", "weather": "Clear", "delayed": "No"},
    {"distance_km": 1050, "delivery_time_hr": 16.0, "traffic": "Medium", "weather": "Fog", "delayed": "Yes"},
    {"distance_km": 1120, "delivery_time_hr": 18.0, "traffic": "Medium", "weather": "Rain", "delayed": "Yes"},
    {"distance_km": 1500, "delivery_time_hr": 24.0, "traffic": "High", "weather": "Fog", "delayed": "Yes"},
]


@dataclass(frozen=True)
class RiskPrediction:
    label: str
    probability: float
    reason: str
    engine: str


@dataclass(frozen=True)
class RouteRecommendation:
    selected_route: list[str]
    recommended_route: list[str]
    selected_risk: float
    recommended_risk: float
    message: str
    engine: str


class DelayPredictor:
    """Decision Tree based delay predictor for the AI enhancement."""

    def __init__(self) -> None:
        self.model = self._train_model() if SKLEARN_AVAILABLE else None

    @property
    def engine(self) -> str:
        return "DecisionTreeClassifier" if self.model is not None else "Rule fallback"

    def predict_edge(self, edge: RouteEdge) -> RiskPrediction:
        features = {
            "distance_km": edge.distance_km,
            "delivery_time_hr": edge.delivery_time_hr,
            "traffic": edge.traffic,
            "weather": edge.weather,
        }

        if self.model is not None:
            probability = max(self._delay_probability(features), edge.delay_risk)
            reason = _reason_from_features(edge, probability)
            return RiskPrediction(
                label="High Delay" if probability >= 0.55 else "Low Delay",
                probability=probability,
                reason=reason,
                engine=self.engine,
            )

        probability = _fallback_probability(edge)
        return RiskPrediction(
            label="High Delay" if probability >= 0.55 else "Low Delay",
            probability=probability,
            reason=_reason_from_features(edge, probability),
            engine=self.engine,
        )

    def route_risk(self, graph: WeightedGraph, route: list[str]) -> float:
        if len(route) < 2:
            return 0.0
        risks = [
            self.predict_edge(graph.get_edge(source, destination)).probability
            for source, destination in zip(route, route[1:])
        ]
        return sum(risks) / len(risks)

    def recommend(
        self,
        graph: WeightedGraph,
        selected_route: list[str],
        alternatives: list[list[str]],
    ) -> RouteRecommendation:
        candidate_routes = [selected_route] + [
            route for route in alternatives if route != selected_route
        ]
        scored = [(self.route_risk(graph, route), route) for route in candidate_routes]
        scored.sort(key=lambda item: (item[0], len(item[1])))

        selected_risk = self.route_risk(graph, selected_route)
        best_risk, best_route = scored[0]
        if best_route != selected_route and selected_risk - best_risk >= 0.12:
            message = "Avoid the selected route due to predicted congestion or weather delay."
        else:
            best_route = selected_route
            best_risk = selected_risk
            message = "Selected route is acceptable based on historical delay patterns."

        return RouteRecommendation(
            selected_route=selected_route,
            recommended_route=best_route,
            selected_risk=selected_risk,
            recommended_risk=best_risk,
            message=message,
            engine=self.engine,
        )

    def _train_model(self):
        feature_columns = ["distance_km", "delivery_time_hr", "traffic", "weather"]
        features = [{column: row[column] for column in feature_columns} for row in TRAINING_ROWS]
        labels = [row["delayed"] for row in TRAINING_ROWS]

        model = Pipeline(
            steps=[
                ("vectorizer", DictVectorizer(sparse=False)),
                ("classifier", DecisionTreeClassifier(max_depth=4, random_state=42)),
            ]
        )
        model.fit(features, labels)
        return model

    def _delay_probability(self, features: dict) -> float:
        probabilities = self.model.predict_proba([features])[0]
        class_labels = list(self.model.named_steps["classifier"].classes_)
        yes_index = class_labels.index("Yes")
        return float(probabilities[yes_index])


def _fallback_probability(edge: RouteEdge) -> float:
    score = 0.15
    if edge.traffic == "High":
        score += 0.35
    elif edge.traffic == "Medium":
        score += 0.18
    if edge.weather in {"Rain", "Fog"}:
        score += 0.25
    if edge.distance_km >= 800:
        score += 0.12
    if edge.delivery_time_hr >= 12:
        score += 0.1
    if edge.international or edge.total_clearance_delay_hr:
        score += 0.12
    return min(max(score, edge.delay_risk), 0.95)


def _reason_from_features(edge: RouteEdge, probability: float) -> str:
    reasons = []
    if edge.traffic == "High":
        reasons.append("high traffic")
    if edge.weather in {"Rain", "Fog"}:
        reasons.append(edge.weather.lower())
    if edge.distance_km >= 800:
        reasons.append("long-distance leg")
    if edge.total_clearance_delay_hr:
        reasons.append("customs or clearance delay")
    if edge.terrain != "Plain":
        reasons.append(f"{edge.terrain.lower()} terrain")
    if edge.congestion_level in {"High", "Severe"}:
        reasons.append(f"{edge.congestion_level.lower()} congestion")
    if edge.infrastructure_quality != "Good":
        reasons.append(f"{edge.infrastructure_quality.lower()} infrastructure")

    if not reasons:
        reasons.append("stable traffic and weather")

    risk = "high" if probability >= 0.55 else "low"
    return f"{risk.capitalize()} risk because of {', '.join(reasons)}."
