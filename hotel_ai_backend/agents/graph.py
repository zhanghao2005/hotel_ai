"""
LangGraph 前台工作台 Agent 流程

企业级工作流拓扑：

    START
      ↓
    classify_intent_node (识别意图: query/booking/checkin/checkout/cancel/room_status)
      ↓
    ┌─ QUERY ──→ execute_query_node → END
    │
    └─ ACTION ──→ extract_params_node → confirmation_node
                                          ↓
                                    confirmed?
                                    ├─ 否 → END (返回确认卡片，等待确认)
                                    └─ 是 → execute_action_node → audit_log_node → END
"""
import logging

from langgraph.graph import StateGraph, START, END

from agents.state import HotelAgentState

logger = logging.getLogger(__name__)


# ============================================================
# 条件路由函数
# ============================================================
def query_or_action_router(state: HotelAgentState) -> str:
    intent_type = state.get("intent_type", "QUERY")
    if intent_type == "ACTION":
        return "extract_params_node"
    return "execute_query_node"


def confirmation_result_router(state: HotelAgentState) -> str:
    if state.get("confirmed", False):
        return "execute_action_node"
    return "done"


# ============================================================
# 图构建
# ============================================================
def build_graph(
    intent_agent,
    query_agent,
    booking_agent,
    checkin_agent,
    checkout_agent,
    confirmation_agent,
    cancel_agent=None,
    room_status_agent=None,
):
    builder = StateGraph(HotelAgentState)

    # ---- 注册节点 ----
    builder.add_node("classify_intent_node", intent_agent.intent_node)
    builder.add_node("execute_query_node", query_agent.query_node)
    builder.add_node("extract_params_node", confirmation_agent.extract_params_node)
    builder.add_node("confirmation_node", confirmation_agent.confirmation_node)
    builder.add_node("execute_action_node", confirmation_agent.execute_action_node)
    builder.add_node("audit_log_node", confirmation_agent.audit_log_node)

    # ---- 边 ----
    builder.add_edge(START, "classify_intent_node")

    # 一级路由：QUERY → query_node, ACTION → extract_params_node
    builder.add_conditional_edges(
        "classify_intent_node",
        query_or_action_router,
        {
            "execute_query_node": "execute_query_node",
            "extract_params_node": "extract_params_node",
        },
    )

    # QUERY 路径：直接结束
    builder.add_edge("execute_query_node", END)

    # 参数提取后进入确认
    builder.add_edge("extract_params_node", "confirmation_node")

    # 确认路由：确认 → execute, 否则 → END
    builder.add_conditional_edges(
        "confirmation_node",
        confirmation_result_router,
        {
            "execute_action_node": "execute_action_node",
            "done": END,
        },
    )

    # 执行后 → 审计 → 结束
    builder.add_edge("execute_action_node", "audit_log_node")
    builder.add_edge("audit_log_node", END)

    logger.info("Graph 构建完成（前台工作台工作流）")
    return builder.compile()
