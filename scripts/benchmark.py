"""
改善前( /slow/... )と改善後( /fast/... )のエンドポイントに、それぞれ同時に
複数リクエストを送って所要時間を比較するベンチマークスクリプト。

事前に別ターミナルでサーバーを起動しておくこと:
    uv run uvicorn app.main:app

実行方法:
    uv run python scripts/benchmark.py
"""

import asyncio
import time

import httpx

BASE_URL = "http://127.0.0.1:8000"
CONCURRENT_REQUESTS = 10

SCENARIOS = [
    ("ブロッキングI/O", "/slow/blocking", "/fast/blocking"),
    ("直列 -> 並列呼び出し", "/slow/sequential", "/fast/concurrent"),
    ("N+1 -> バッチ取得", "/slow/n-plus-one", "/fast/batched"),
]


async def _hit(client: httpx.AsyncClient, path: str) -> None:
    response = await client.get(f"{BASE_URL}{path}")
    response.raise_for_status()


async def measure(client: httpx.AsyncClient, path: str, n: int) -> float:
    """path に n件、同時にリクエストを送り、全部完了するまでの秒数を返す。"""
    start = time.perf_counter()
    await asyncio.gather(*[_hit(client, path) for _ in range(n)])
    return time.perf_counter() - start


async def main() -> None:
    async with httpx.AsyncClient(timeout=30) as client:
        try:
            await client.get(BASE_URL)
        except httpx.ConnectError:
            print(f"サーバーに接続できません({BASE_URL})。")
            print("別のターミナルで `uv run uvicorn app.main:app` を起動してから実行してください。")
            return

        print(f"同時リクエスト数: {CONCURRENT_REQUESTS}\n")
        header = f"{'シナリオ':<22}{'Before(s)':>12}{'After(s)':>12}{'改善率':>10}"
        print(header)
        print("-" * len(header))

        for name, slow_path, fast_path in SCENARIOS:
            before = await measure(client, slow_path, CONCURRENT_REQUESTS)
            after = await measure(client, fast_path, CONCURRENT_REQUESTS)
            improvement = (1 - after / before) * 100
            print(f"{name:<22}{before:>12.3f}{after:>12.3f}{improvement:>9.1f}%")


if __name__ == "__main__":
    asyncio.run(main())
