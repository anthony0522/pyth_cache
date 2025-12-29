import httpx
import time
import uvicorn
import asyncio

from fastapi import FastAPI, APIRouter, HTTPException, Query
from datetime import datetime

BASE_URL = "https://benchmarks.pyth.network/v1/shims/tradingview/history"

IN_FLIGHT: dict[str, asyncio.Task] = {}
CACHE: dict[str, tuple[float, dict]] = {}
LOCK = asyncio.Lock()

def make_key(symbol: str, resolution: str, start_ts: int, end_ts: int) -> str:
    return f"{symbol}|{resolution}|{start_ts}|{end_ts}"

def get_from_cache(key: str) -> dict[str, any] | None:
    item = CACHE.get(key)
    if not item:
        return None

    _, value = item
    return value

def save_to_cache(key: str, value: dict[str, any]) -> None:
    CACHE[key] = (time.time(), value)

app = FastAPI()

@app.get("/history")
async def get_pyth_history(
    symbol: str = Query(..., example="Crypto.BTC/USD"),
    resolution: str = Query("1", example="1"),
    from_: int = Query(..., alias="from", description="unix timestamp (seconds)"),
    to: int = Query(..., description="unix timestamp (seconds)"),
):
    """
    Proxy API: call Pyth TradingView history API and return data
    """
    async def fetch_from_pyth(symbol, resolution, start_ts, end_ts):
        params = {
            "symbol": symbol,
            "resolution": resolution,
            "from": start_ts,
            "to": end_ts,
        }

        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get(BASE_URL, params=params)
            r.raise_for_status()
            return r.json()
    
    start_ts = int(from_)
    end_ts = int(to)
    key = make_key(symbol, resolution, start_ts, end_ts)
    locked = False

    cached = get_from_cache(key)
    if cached is not None:
        return {'result': cached, 'locked': locked}
    
    async with LOCK:
        # double-check cache（避免剛被別的 request 填好）
        cached = get_from_cache(key)
        if cached is not None:
            return {'result': cached, 'locked': locked}

        task = IN_FLIGHT.get(key)
        if task is None:
            locked = True
            task = asyncio.create_task(
                fetch_from_pyth(symbol, resolution, start_ts, end_ts)
            )
            IN_FLIGHT[key] = task

    try:
        result = await task
    except httpx.HTTPError as e:
        raise HTTPException(status_code=502, detail=str(e))
    finally:
        async with LOCK:
            if IN_FLIGHT.get(key) is task:
                IN_FLIGHT.pop(key, None)
    
    save_to_cache(key, result)
    return {'result':result, 'locked': locked}

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8881)