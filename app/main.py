"""
FastAPI パフォーマンス改善デモ
================================
FastAPIの実装でよくある3つのパフォーマンス問題と、その改善方法をまとめたデモです。
それぞれ「改善前( /slow/... )」「改善後( /fast/... )」のエンドポイントを用意しており、
scripts/benchmark.py で実際に速度差を計測できます。

起動方法:
    uv run uvicorn app.main:app --reload
"""

import asyncio
import time

from fastapi import FastAPI
from fastapi.responses import JSONResponse


class UTF8JSONResponse(JSONResponse):
    # ブラウザで直接開いたときに日本語が文字化けしないよう、
    # Content-Typeにcharset=utf-8を明示するレスポンスクラス。
    media_type = "application/json; charset=utf-8"


app = FastAPI(title="FastAPI パフォーマンス改善デモ", default_response_class=UTF8JSONResponse)


@app.get("/")
def root():
    return {
        "message": "FastAPIパフォーマンス改善デモです。scripts/benchmark.py で速度を比較できます。",
        "scenarios": [
            {"name": "ブロッキングI/O", "slow": "/slow/blocking", "fast": "/fast/blocking"},
            {"name": "直列 -> 並列呼び出し", "slow": "/slow/sequential", "fast": "/fast/concurrent"},
            {"name": "N+1 -> バッチ取得", "slow": "/slow/n-plus-one", "fast": "/fast/batched"},
        ],
    }


# --- シナリオ1: ブロッキングI/O ---------------------------------------------
# async def のハンドラの中で、同期関数(time.sleepなど。実務では画像処理ライブラリや
# 古いSDKのようなブロッキング処理が該当)をそのまま呼んでしまうと、
# その処理が終わるまでイベントループ全体が止まり、他のリクエストも一切さばけなくなる。
# (ちなみに sync def で書いたハンドラはFastAPIが自動でスレッドプール実行してくれるが、
#  async def の中で直接ブロッキング処理を呼ぶと、この恩恵を受けられずに詰まる)


@app.get("/slow/blocking")
async def slow_blocking():
    time.sleep(0.3)  # 同期関数を直接呼んでイベントループをブロックしてしまう
    return {"ok": True}


@app.get("/fast/blocking")
async def fast_blocking():
    await asyncio.to_thread(time.sleep, 0.3)  # スレッドプールに逃がしてイベントループを空ける
    return {"ok": True}


# --- シナリオ2: 直列 vs 並列呼び出し -----------------------------------------
# 複数の外部API呼び出し(決済・在庫・配送など、別サービスへのリクエストを想定)を
# 1つずつ await すると、待ち時間がそのまま合計されてしまう。
# 互いに依存関係のない呼び出しなら、asyncio.gather でまとめて並列実行できる。


async def call_external_service(service_id: int) -> dict:
    await asyncio.sleep(0.2)  # 外部サービスへのリクエストを模したダミー処理
    return {"service_id": service_id}


@app.get("/slow/sequential")
async def slow_sequential():
    results = []
    for service_id in range(3):
        results.append(await call_external_service(service_id))
    return {"results": results}


@app.get("/fast/concurrent")
async def fast_concurrent():
    results = await asyncio.gather(*[call_external_service(i) for i in range(3)])
    return {"results": list(results)}


# --- シナリオ3: N+1的な繰り返し呼び出し vs バッチ取得 --------------------------
# 一覧の各アイテムについて、都度1件ずつ問い合わせる(DBで言うN+1クエリに相当)と、
# アイテム数に比例して遅くなる。まとめて取得(バッチ化)することで解消できる。


async def fetch_item(item_id: int) -> dict:
    await asyncio.sleep(0.05)  # DB/外部ストアへの1件取得を模したダミー処理
    return {"id": item_id}


@app.get("/slow/n-plus-one")
async def slow_n_plus_one():
    item_ids = list(range(20))
    items = []
    for item_id in item_ids:
        items.append(await fetch_item(item_id))
    return {"items": items}


@app.get("/fast/batched")
async def fast_batched():
    item_ids = list(range(20))
    items = await asyncio.gather(*[fetch_item(i) for i in item_ids])
    return {"items": list(items)}
