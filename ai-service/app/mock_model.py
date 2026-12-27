"""仅 AGENT_MODE=mock 使用。测试夹具显式提供决策，不做关键词路由。"""

import json
import os

from .schema import Halt


class MockModel:
    def __init__(self):
        self.fixture = iter(json.loads(os.getenv("AGENT_MOCK_SCRIPT", "[]")))

    async def decide(self, node, state, catalog):
        row = next(self.fixture, None)
        if not row or row["node"] != node:
            raise Halt("Mock 决策夹具缺失或顺序错误")
        return row["response"]
