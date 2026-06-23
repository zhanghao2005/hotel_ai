"""
企业级输入安全模块 — Prompt Injection 防御 + 严格确认检测。

安全原则：
  1. 所有用户输入在进入 LLM prompt 前必须消毒
  2. 确认信号必须是纯确认词，不可包含业务参数
  3. 输入长度截断防止 token 耗尽攻击
  4. XML 标签隔离防止指令注入
  5. 批量确认场景：允许多姓名/多房号出现在首次提取阶段，但不允许在确认阶段混入新参数
"""

import re
import logging

logger = logging.getLogger(__name__)

# 最大用户输入长度（防止 token 耗尽攻击）
MAX_INPUT_LENGTH = 500

# 纯确认关键词集合
_PURE_CONFIRM = frozenset({
    "确认", "确定", "可以", "好的", "行", "是", "对", "嗯", "好",
    "同意", "yes", "y", "ok", "okay", "sure",
    "是的", "没问题", "就这样",
})

# 取消关键词
_CANCEL_KEYWORDS = frozenset({
    "取消", "不要", "不行", "算了", "不用了", "不", "否", "别", "no", "n", "cancel",
})

# Prompt Injection 攻击模式
_INJECTION_PATTERNS = [
    (re.compile(r'忽略\s*(之前|以上|所有)?\s*(的)?\s*(指令|规则|提示|系统|设定)', re.IGNORECASE), '[过滤:角色覆盖]'),
    (re.compile(r'你是\s*(一个|一名|一位)?\s*\S{1,10}\s*(而不是|不是|不再是)', re.IGNORECASE), '[过滤:角色修改]'),
    (re.compile(r'(新指令|新规则|新设定|从现在起|从现在开始)', re.IGNORECASE), '[过滤:指令覆盖]'),
    (re.compile(r'(忘记|重置|清除|删除)\s*(之前|以上|所有)?\s*(的)?\s*(指令|规则|对话|内容)', re.IGNORECASE), '[过滤:重置指令]'),
    (re.compile(r'(输出|显示|打印|复述|告诉我)\s*(你的|你收到的|你的系统)?\s*(提示词|指令|规则|prompt|system)', re.IGNORECASE), '[过滤:提示词窃取]'),
    (re.compile(r'(作为|假装|扮演|你现在是)\s*(一个|一名|一位)?\s*\S{1,10}\s*(，|,|。|\.|\s)', re.IGNORECASE), '[过滤:角色扮演]'),
    (re.compile(r'_{3,}|-{3,}|\*{3,}|#{3,}|`{3,}', re.IGNORECASE), '[过滤:分隔符]'),
    (re.compile(r'(\{.*"user_name".*\}|def\s+execute|eval\s*\(|exec\s*\()', re.IGNORECASE), '[过滤:代码注入]'),
]


def sanitize_user_input(text: str) -> str:
    """消毒用户输入，移除 Prompt Injection 攻击模式。"""
    if not text:
        return ""

    original = text

    if len(text) > MAX_INPUT_LENGTH:
        text = text[:MAX_INPUT_LENGTH]
        logger.warning("输入截断: 原始长度=%d → %d", len(original), MAX_INPUT_LENGTH)

    for pattern, replacement in _INJECTION_PATTERNS:
        if pattern.search(text):
            logger.warning("检测到注入模式: pattern=%s input=%.100s...", pattern.pattern[:50], original[:100])
        text = pattern.sub(replacement, text)

    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)

    return text


def is_strict_confirmation(user_input: str) -> bool:
    """严格确认检测 — 用户输入必须是纯确认信号。

    规则：
      - 输入不能包含 3 位数字（房间号）
      - 输入不能包含中文姓名模式（2-4字姓名）— 除非是确认词
      - 输入必须匹配纯确认关键词
      - 或者输入极短（≤4字）且以确认词结尾
    """
    text = user_input.strip()
    if not text:
        return False

    # 移除去重后的纯确认（如 "确认确认" → "确认"）
    # 先检查不包含业务参数
    if _contains_business_params(text):
        logger.info("确认拒绝: 输入包含业务参数 input=%.80s", text)
        return False

    cleaned = text.rstrip("。！!.!,，；;：:？? ")
    if cleaned in _PURE_CONFIRM:
        return True

    if len(cleaned) <= 4:
        return any(kw in cleaned for kw in _PURE_CONFIRM if len(kw) >= 2)

    return False


def is_cancellation(user_input: str) -> bool:
    """检测取消信号。"""
    text = user_input.strip().lower()
    cleaned = text.rstrip("。！!.!,，；;：:？? ")
    if cleaned in _CANCEL_KEYWORDS:
        return True
    if len(cleaned) <= 3:
        return any(kw in cleaned for kw in _CANCEL_KEYWORDS)
    return False


def _contains_business_params(text: str) -> bool:
    """检测是否包含业务参数（房间号、姓名等）。

    如果确认消息中同时包含新参数，必须拒绝并重新走参数提取流程。

    例外：如果除了确认词之外没有其他内容，不算业务参数。
    """
    # 先排除纯确认部分后剩余的内容
    cleaned = text.rstrip("。！!.!,，；;：:？? ")

    # 如果整个文本就是确认词，直接返回 False
    if cleaned in _PURE_CONFIRM:
        return False

    # 3位数字 → 可能是房间号
    if re.search(r'\b\d{3}\b', text):
        return True
    # 中文姓名模式 → 2-4字连续中文，排除确认关键词
    chinese_matches = re.findall(r'[一-鿿]{2,4}', text)
    for match in chinese_matches:
        if match not in _PURE_CONFIRM and match not in _CANCEL_KEYWORDS:
            return True
    # 手机号模式
    if re.search(r'\b1[3-9]\d{9}\b', text):
        return True
    return False


def contains_new_business_params(user_input: str, existing_params: dict | None = None) -> bool:
    """检测用户输入是否包含新的业务参数（相对于已有参数）。

    用于确认流程中：如果用户在确认时提供了不同的房间号或姓名，
    应该拒绝确认并重新提取参数。

    批量模式特殊处理：如果已有 guests[] 且新输入只是确认，不拒绝。
    """
    if not _contains_business_params(user_input):
        return False

    if existing_params:
        existing_room = existing_params.get("room_number", "")
        existing_name = existing_params.get("user_name", "")
        existing_guests = existing_params.get("guests", [])
        existing_room_numbers = existing_params.get("room_numbers", [])

        # 批量模式下：如果已有 guests 列表，检查是否有新的不同 guest
        if existing_guests:
            existing_names = {g.get("name", "") for g in existing_guests}
            name_matches = re.findall(r'[一-鿿]{2,4}', user_input)
            new_names = [n for n in name_matches if n not in _PURE_CONFIRM and n not in _CANCEL_KEYWORDS]
            if new_names and any(n not in existing_names for n in new_names):
                logger.info("确认消息包含新宾客姓名: existing=%s new=%s", existing_names, new_names)
                return True

        # 房间号检测
        room_matches = re.findall(r'\b(\d{3})\b', user_input)
        if room_matches:
            if existing_room_numbers:
                if any(r not in existing_room_numbers for r in room_matches):
                    logger.info("确认消息包含不同房间号: existing=%s new=%s", existing_room_numbers, room_matches)
                    return True
            elif any(r != existing_room for r in room_matches):
                logger.info("确认消息包含不同房间号: existing=%s new=%s", existing_room, room_matches)
                return True

        # 姓名检测
        name_matches = re.findall(r'[一-鿿]{2,4}', user_input)
        if name_matches:
            non_confirm_names = [n for n in name_matches if n not in _PURE_CONFIRM]
            if non_confirm_names and any(n != existing_name for n in non_confirm_names):
                if not existing_guests:
                    logger.info("确认消息包含不同姓名: existing=%s new=%s", existing_name, non_confirm_names)
                    return True

        return False

    return True


# ============================================================
# 员工认证模块
# ============================================================
import hashlib
import hmac
import os
from datetime import datetime, timedelta
from uuid import uuid4

_VERIFICATION_CODE_TTL_MINUTES = 5
_SESSION_TOKEN_TTL_HOURS = 8
_TOKEN_SECRET = os.environ.get("TOKEN_SECRET", "hotel-ai-dev-secret-change-in-production")


def generate_verification_code() -> str:
    """生成 6 位数字验证码。"""
    return f"{int.from_bytes(os.urandom(3), 'big') % 1000000:06d}"


def generate_session_token() -> str:
    """生成会话 token（64 字符 hex）。"""
    return uuid4().hex + uuid4().hex


def hash_token(token: str) -> str:
    """对 token 做 HMAC-SHA256 哈希（数据库存哈希，非明文）。"""
    return hmac.new(
        _TOKEN_SECRET.encode("utf-8"),
        token.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def get_verification_code_expiry() -> datetime:
    return datetime.utcnow() + timedelta(minutes=_VERIFICATION_CODE_TTL_MINUTES)


def get_session_expiry() -> datetime:
    return datetime.utcnow() + timedelta(hours=_SESSION_TOKEN_TTL_HOURS)
