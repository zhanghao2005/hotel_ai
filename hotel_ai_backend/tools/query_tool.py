import logging

from tools.base import ToolResult

logger = logging.getLogger(__name__)


class QueryTool:
    """查询工具 — 调用 RAG 知识库检索。"""

    def execute(self, question: str) -> ToolResult:
        from agents.rag import rag_query  # 延迟导入避免循环依赖
        try:
            answer = rag_query(question)
            return ToolResult.ok(message=answer)
        except Exception as e:
            logger.exception("QueryTool 执行异常")
            return ToolResult.fail(error=type(e).__name__, message=str(e))
