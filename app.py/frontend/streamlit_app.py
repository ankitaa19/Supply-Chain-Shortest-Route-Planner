from __future__ import annotations

from pathlib import Path
import sys

import streamlit as st

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from supplychain_route_planner.analytics import format_currency, format_route
from supplychain_route_planner.dijkstra import dijkstra, top_k_routes
from supplychain_route_planner.graph import SUPPORTED_SEASONS
from supplychain_route_planner.history import RouteCache
from supplychain_route_planner.recommendation import DelayPredictor
from supplychain_route_planner.sample_data import load_sample_graph
from supplychain_route_planner.visualization import build_network_figure


METRIC_OPTIONS = {
    "Minimum Cost": "cost",
    "Minimum Distance": "distance",
    "Fastest Delivery": "time",
}


@st.cache_resource
def get_graph():
    return load_sample_graph()


@st.cache_resource
def get_predictor():
    return DelayPredictor()


@st.cache_resource
def get_route_cache():
    return RouteCache()


def main() -> None:
    st.set_page_config(
        page_title="Supply Chain Route Planner",
        page_icon="SC",
        layout="wide",
    )
    _inject_styles()

    graph = get_graph()
    predictor = get_predictor()
    route_cache = get_route_cache()
    route_label_map = _route_label_map(graph)

    st.title("AI-Enhanced Supply Chain Route Planner")

    with st.sidebar:
        st.header("Route Inputs")
        nodes = graph.nodes
        source = st.selectbox("Source Warehouse", nodes, index=nodes.index("Mumbai"))
        destination = st.selectbox("Destination Warehouse", nodes, index=nodes.index("Delhi"))
        metric_label = st.radio("Optimize By", list(METRIC_OPTIONS), horizontal=False)
        alternative_count = st.slider("Alternative Routes", 1, 5, 3)
        blocked_labels = st.multiselect(
            "Blocked Routes",
            options=list(route_label_map),
            placeholder="Select unavailable roads",
        )
        season = st.selectbox(
            "Season",
            list(SUPPORTED_SEASONS),
            index=list(SUPPORTED_SEASONS).index("Summer"),
        )
        apply_clearance_delays = st.checkbox("Apply Customs / Port Delays", value=False)
        apply_region_delays = st.checkbox("Apply Region Delay Rules", value=False)

    blocked_routes = [route_label_map[label] for label in blocked_labels]
    metric = METRIC_OPTIONS[metric_label]
    route_context = {
        "season": season,
        "apply_clearance_delays": apply_clearance_delays,
        "apply_region_delays": apply_region_delays,
    }
    conditioned_graph = graph.with_route_conditions(**route_context)

    if source == destination:
        st.error("Source and destination must be different warehouses.")
        return

    try:
        best_route = route_cache.get_or_compute(
            conditioned_graph,
            source,
            destination,
            metric,
            blocked_routes,
            lambda: dijkstra(
                conditioned_graph,
                source,
                destination,
                metric=metric,
                blocked_routes=blocked_routes,
            ),
            constraints=route_context,
        )
        alternatives = top_k_routes(
            conditioned_graph,
            source,
            destination,
            metric=metric,
            k=alternative_count,
            blocked_routes=blocked_routes,
        )
    except ValueError as exc:
        st.error(str(exc))
        return

    _render_summary(best_route)

    planner_tab, alternatives_tab, cost_tab, ai_tab = st.tabs(
        ["Route", "Alternatives", "Cost Report", "AI Suggestion"]
    )

    with planner_tab:
        left, right = st.columns([1.15, 0.85], gap="large")
        with left:
            st.subheader("Warehouse Network")
            figure = build_network_figure(
                conditioned_graph,
                selected_route=best_route.route,
                blocked_routes=blocked_routes,
            )
            if figure is None:
                st.info("Install networkx and matplotlib to render the route graph.")
            else:
                st.pyplot(figure, clear_figure=True)
        with right:
            st.subheader("Selected Route")
            st.markdown(f"<div class='route-path'>{format_route(best_route.route)}</div>", unsafe_allow_html=True)
            _render_leg_table(best_route.report["legs"])
            if blocked_labels:
                st.warning("Dynamic recalculation applied after route blockage.")

    with alternatives_tab:
        st.subheader("Top Route Comparison")
        st.dataframe(
            _alternative_rows(alternatives),
            width="stretch",
            hide_index=True,
        )

    with cost_tab:
        st.subheader("Cost Analysis")
        _render_cost_breakdown(best_route.report)
        st.subheader("Delivery Time")
        _render_delivery_breakdown(best_route.report["legs"])

    with ai_tab:
        st.subheader("Smart Recommendation")
        recommendation = predictor.recommend(
            conditioned_graph,
            selected_route=best_route.route,
            alternatives=[route.route for route in alternatives],
        )
        _render_recommendation(recommendation)
        st.caption(f"ML engine: {recommendation.engine}")
        st.dataframe(
            _risk_rows(conditioned_graph, best_route.route, predictor),
            width="stretch",
            hide_index=True,
        )


def _render_summary(route_result) -> None:
    report = route_result.report
    cost, distance, time = st.columns(3)
    cost.metric("Total Cost", format_currency(report["total_cost"]))
    distance.metric("Distance", f"{report['distance_km']:.0f} km")
    time.metric("Delivery Time", f"{report['delivery_time_hr']:.1f} hr")


def _render_leg_table(legs: list[dict]) -> None:
    rows = [
        {
            "Leg": f"{leg['from']} -> {leg['to']}",
            "Cost": format_currency(leg["total_cost"]),
            "Time": f"{leg['delivery_time_hr']:.1f} hr",
            "Distance": f"{leg['distance_km']:.0f} km",
            "Traffic": leg["traffic"],
            "Weather": leg["weather"],
            "Risk": f"{leg['risk_probability'] * 100:.0f}%",
            "Adjustments": ", ".join(leg["adjustment_notes"]) or "None",
        }
        for leg in legs
    ]
    st.dataframe(rows, width="stretch", hide_index=True)


def _alternative_rows(routes) -> list[dict]:
    rows = []
    for index, route in enumerate(routes, start=1):
        rows.append(
            {
                "Rank": index,
                "Route": format_route(route.route),
                "Cost": format_currency(route.report["total_cost"]),
                "Time": f"{route.report['delivery_time_hr']:.1f} hr",
                "Distance": f"{route.report['distance_km']:.0f} km",
                "Optimized Value": _format_metric(
                    route.optimized_metric,
                    route.optimized_value,
                ),
            }
        )
    return rows


def _render_cost_breakdown(report: dict) -> None:
    fuel, toll, transport, warehouse = st.columns(4)
    fuel.metric("Fuel", format_currency(report["fuel_cost"]))
    toll.metric("Toll", format_currency(report["toll_cost"]))
    transport.metric("Transport", format_currency(report["transportation_cost"]))
    warehouse.metric("Warehouse", format_currency(report["warehouse_cost"]))
    st.metric("Total", format_currency(report["total_cost"]))


def _render_delivery_breakdown(legs: list[dict]) -> None:
    rows = [
            {
                "Leg": f"{leg['from']} -> {leg['to']}",
                "Time": f"{leg['delivery_time_hr']:.1f} hr",
                "Clearance Delay": f"{leg['clearance_delay_hr']:.1f} hr",
            }
        for leg in legs
    ]
    st.dataframe(rows, width="stretch", hide_index=True)


def _render_recommendation(recommendation) -> None:
    selected = format_route(recommendation.selected_route)
    recommended = format_route(recommendation.recommended_route)
    selected_risk = f"{recommendation.selected_risk * 100:.0f}%"
    recommended_risk = f"{recommendation.recommended_risk * 100:.0f}%"

    if recommendation.recommended_route != recommendation.selected_route:
        st.warning(recommendation.message)
    else:
        st.success(recommendation.message)

    left, right = st.columns(2)
    left.markdown(f"**Selected:** {selected}")
    left.metric("Selected Delay Risk", selected_risk)
    right.markdown(f"**Recommended:** {recommended}")
    right.metric("Recommended Delay Risk", recommended_risk)


def _risk_rows(graph, route: list[str], predictor: DelayPredictor) -> list[dict]:
    rows = []
    for source, destination in zip(route, route[1:]):
        edge = graph.get_edge(source, destination)
        prediction = predictor.predict_edge(edge)
        rows.append(
            {
                "Leg": f"{source} -> {destination}",
                "Traffic": edge.traffic,
                "Weather": edge.weather,
                "Risk": prediction.label,
                "Probability": f"{prediction.probability * 100:.0f}%",
                "Reason": prediction.reason,
            }
        )
    return rows


def _route_label_map(graph) -> dict[str, tuple[str, str]]:
    labels = {}
    for source, destination, _edge in sorted(graph.iter_routes()):
        labels[f"{source} -> {destination}"] = (source, destination)
    return labels


def _format_metric(metric: str, value: float) -> str:
    if metric == "cost":
        return format_currency(value)
    if metric == "distance":
        return f"{value:.0f} km"
    return f"{value:.1f} hr"


def _inject_styles() -> None:
    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 1.25rem;
            padding-bottom: 2rem;
        }
        .route-path {
            border-left: 4px solid #0f766e;
            background: #f8fafc;
            padding: 0.85rem 1rem;
            margin: 0.25rem 0 1rem 0;
            font-weight: 700;
            color: #0f172a;
            line-height: 1.6;
        }
        [data-testid="stMetric"] {
            background: #ffffff;
            border: 1px solid #e2e8f0;
            padding: 0.7rem 0.85rem;
            border-radius: 8px;
            box-shadow: 0 1px 2px rgba(15, 23, 42, 0.08);
        }
        [data-testid="stMetric"] * {
            color: #0f172a !important;
        }
        [data-testid="stMetricLabel"] {
            color: #475569 !important;
            font-weight: 700;
        }
        [data-testid="stMetricValue"] {
            color: #0f172a !important;
            font-weight: 800;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
