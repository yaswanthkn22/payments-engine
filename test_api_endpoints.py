import asyncio
import os
import sys
import httpx

sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from app.main import app

async def test_api():
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        print("\n--- Testing API Endpoints via HTTP ---")

        # 1. Health check
        res = await client.get("/")
        print("GET / ->", res.status_code, res.json())
        assert res.status_code == 200

        # 2. List Apps
        res = await client.get("/api/v1/apps")
        print("GET /api/v1/apps ->", res.status_code, len(res.json()), "apps found")
        assert res.status_code == 200

        # 3. Dynamic Plan Catalog
        res = await client.get("/api/v1/plans?app_id=project_alpha")
        print("GET /api/v1/plans?app_id=project_alpha ->", res.status_code, res.json())
        assert res.status_code == 200

        # 4. Check Entitlement
        res = await client.get("/api/v1/entitlements/check?app_id=project_alpha&user_id=user_dev_42")
        print("GET /api/v1/entitlements/check ->", res.status_code, res.json())
        assert res.status_code == 200
        assert res.json()["has_active_access"] is True

        # 5. Non-existing user check
        res = await client.get("/api/v1/entitlements/check?app_id=project_alpha&user_id=random_nonexistent")
        print("GET /api/v1/entitlements/check (unknown user) ->", res.status_code, res.json())
        assert res.status_code == 200
        assert res.json()["has_active_access"] is False

    print("\nAll HTTP endpoint checks succeeded!")

if __name__ == "__main__":
    asyncio.run(test_api())
