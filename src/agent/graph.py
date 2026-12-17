from langgraph.graph import END, START, StateGraph

from src.agent.nodes import (
    fetch_annual_report_node,
    fetch_market_node,
    fetch_news_and_products_node,
    fetch_shareholding_node,
    resolve_ticker_node,
    synthesize_report_node,
)
from src.agent.state import ResearchState


def _route_after_resolve(state: ResearchState) -> list[str] | str:
    if state.get("error") or not state.get("resolved"):
        return END
    return [
        "fetch_market",
        "fetch_news_and_products",
        "fetch_shareholding",
        "fetch_annual_report",
    ]


def build_research_graph():
    builder = StateGraph(ResearchState)

    builder.add_node("resolve_ticker", resolve_ticker_node)
    builder.add_node("fetch_market", fetch_market_node)
    builder.add_node("fetch_news_and_products", fetch_news_and_products_node)
    builder.add_node("fetch_shareholding", fetch_shareholding_node)
    builder.add_node("fetch_annual_report", fetch_annual_report_node)
    builder.add_node("synthesize_report", synthesize_report_node)

    builder.add_edge(START, "resolve_ticker")
    builder.add_conditional_edges("resolve_ticker", _route_after_resolve)

    # Fan-in: LangGraph waits for all four fetchers before running synthesis
    builder.add_edge("fetch_market", "synthesize_report")
    builder.add_edge("fetch_news_and_products", "synthesize_report")
    builder.add_edge("fetch_shareholding", "synthesize_report")
    builder.add_edge("fetch_annual_report", "synthesize_report")

    builder.add_edge("synthesize_report", END)
    return builder.compile()


research_graph = build_research_graph()


if __name__ == "__main__":
    result = research_graph.invoke({"user_query": "TCS"})
    if result.get("error"):
        print("Error:", result["error"])
    else:
        report = result["report"]
        print(f"=== REPORT READY: {report.resolved_ticker['company_name']} ===")
        print("\nExecutive Summary:\n", report.synthesis.executive_summary)
        print("\nAnnual Report Highlights:")
        for bullet in report.synthesis.annual_report_highlights:
            print(" -", bullet)
        print("\nShareholding Insight:\n", report.synthesis.shareholding_insight)
