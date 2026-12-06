"""
Blink Communication - integration smoke test.

Install:  pip install requests websockets
Run:      python smoke_test.py
Start the services first (backend 8000, AI 8001, frontend 5500).
"""
import asyncio
import json

import requests
import websockets

BACKEND = "http://127.0.0.1:8000"
AI = "http://127.0.0.1:8001"
FRONT = "http://127.0.0.1:5500"
ORIGIN = FRONT  # the browser origin used for CORS checks

results = []


def report(name, ok, detail=""):
    results.append(ok)
    print(f"[{'PASS' if ok else 'FAIL'}] {name}  {detail}")


def check_http(name, url, method="GET", **kw):
    try:
        r = requests.request(method, url, timeout=5, **kw)
        return r
    except Exception as e:
        report(name, False, f"-> {e}")
        return None


def check_cors(name, url, method="GET", **kw):
    r = check_http(name, url, method, headers={"Origin": ORIGIN}, **kw)
    if r is None:
        return
    allowed = r.headers.get("access-control-allow-origin")
    report(name, allowed in (ORIGIN, "*"), f"-> allow-origin={allowed}")


def test_services():
    r = check_http("Backend up (/docs)", f"{BACKEND}/docs")
    if r is not None:
        report("Backend up (/docs)", r.status_code == 200, f"-> {r.status_code}")

    r = check_http("AI service up (/docs)", f"{AI}/docs")
    if r is not None:
        report("AI service up (/docs)", r.status_code == 200, f"-> {r.status_code}")

    r = check_http("Frontend up", f"{FRONT}/pages/keyboard.html")
    if r is not None:
        report("Frontend up", r.status_code == 200, f"-> {r.status_code}")
        body = r.text
        for needle in ("keyboardSuggestions", "suggestions.css", "dictionary.js", "suggestions.js"):
            report(f"keyboard.html contains {needle}", needle in body)


def test_cors():
    check_cors("Backend CORS for :5500", f"{BACKEND}/docs")
    check_cors("AI service CORS for :5500", f"{AI}/docs")


def test_llm():
    # Adjust the payload keys if your schema differs (422 = endpoint exists, schema differs)
    payload = {"text": "مرح", "lang": "ar"}
    r = check_http("LLM suggest endpoint", f"{AI}/api/llm/suggest", "POST", json=payload,
                   headers={"Origin": ORIGIN})
    if r is None:
        return
    ok = r.status_code in (200, 422)
    report("LLM suggest endpoint", ok, f"-> {r.status_code} {r.text[:120]}")
    if r.status_code == 422:
        print("       (422: the route exists but the body fields differ - check the Pydantic model)")


async def test_ws():
    url = BACKEND.replace("http", "ws") + "/ws"
    msg = json.dumps({"type": "blink", "source": "smoke_test"})
    try:
        async with websockets.connect(url) as receiver, websockets.connect(url) as sender:
            await asyncio.sleep(0.3)
            await sender.send(msg)
            try:
                got = await asyncio.wait_for(receiver.recv(), timeout=3)
                report("WebSocket relay (/ws)", "smoke_test" in got, f"-> {got[:100]}")
            except asyncio.TimeoutError:
                report("WebSocket relay (/ws)", False, "-> no message relayed to the second client")
    except Exception as e:
        report("WebSocket relay (/ws)", False, f"-> {e}")


if __name__ == "__main__":
    test_services()
    test_cors()
    test_llm()
    asyncio.run(test_ws())
    print(f"\n{sum(results)}/{len(results)} checks passed")
