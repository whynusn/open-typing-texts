"""统一时间格式：本包生成的所有时间戳均为 UTC ISO-8601（秒精度，+00:00 后缀）。

历史教训：仓库曾混用 gmtime+8h 与 localtime + 字面量 "+08:00"，
在非 UTC+8 机器上会产出错误时间。新增时间戳一律走本模块，
禁止再手写时区字面量或对 gmtime 结果做小时偏移。
"""

from __future__ import annotations

import time


def utc_now_iso() -> str:
    """当前时刻的 UTC ISO-8601 字符串。"""
    return utc_iso_from_ts(time.time())


def utc_iso_from_ts(ts: float) -> str:
    """把 Unix 时间戳格式化为 UTC ISO-8601 字符串。"""
    return time.strftime("%Y-%m-%dT%H:%M:%S+00:00", time.gmtime(ts))
