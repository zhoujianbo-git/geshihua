import httpx
import asyncio

async def test():
    url = "http://127.0.0.1:5678/healthz"
    print(f"Testing: {url}")
    
    # Test 1: sync client
    print("\n--- Sync Client ---")
    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.get(url)
            print(f"Status: {resp.status_code}, Body: {resp.text}")
    except Exception as e:
        print(f"Error: {type(e).__name__}: {e}")

    # Test 2: async client, trust_env=False
    print("\n--- Async Client (trust_env=False) ---")
    try:
        async with httpx.AsyncClient(timeout=5.0, trust_env=False) as client:
            resp = await client.get(url)
            print(f"Status: {resp.status_code}, Body: {resp.text}")
    except Exception as e:
        print(f"Error: {type(e).__name__}: {e}")

    # Test 3: async client default
    print("\n--- Async Client (default) ---")
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(url)
            print(f"Status: {resp.status_code}, Body: {resp.text}")
    except Exception as e:
        print(f"Error: {type(e).__name__}: {e}")

asyncio.run(test())
