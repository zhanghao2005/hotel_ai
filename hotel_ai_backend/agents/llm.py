import logging

from openai import OpenAI

from core.config import get_settings

settings = get_settings()
logger = logging.getLogger(__name__)

client = OpenAI(
    api_key=settings.DASHSCOPE_API_KEY,
    base_url=settings.DASHSCOPE_BASE_URL,
)


def call_llm(prompt: str) -> str:
    logger.debug("LLM 请求 model=%s prompt=%.200s", settings.LLM_MODEL, prompt)
    try:
        response = client.chat.completions.create(
            model=settings.LLM_MODEL,
            messages=[
                {"role": "system", "content": "你是一名酒店前台AI助手，用简洁的中文回复。"},
                {"role": "user", "content": prompt},
            ],
            timeout=30.0,
        )
        content = response.choices[0].message.content
        logger.debug("LLM 响应: %.200s", content)
        return content
    except Exception:
        logger.exception("LLM 调用失败")
        raise
