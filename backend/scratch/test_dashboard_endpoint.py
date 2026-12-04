import asyncio
import sys
from pathlib import Path

backend_dir = Path(r"c:\Users\vishu\Downloads\mediTra\backend")
sys.path.insert(0, str(backend_dir))

from app.database import connect_db, users_collection, patient_profiles_collection
from app.services.dashboard_service import get_dashboard_data

async def test():
    await connect_db()
    # Find any user in database
    user = await users_collection().find_one()
    if not user:
        print("No user found in DB, test skipped")
        return
    
    uid = user["uid"]
    print(f"Testing dashboard data for uid: {uid}")
    res = await get_dashboard_data(uid)
    print("Dashboard response generated successfully!")
    print(f"User: {res.user.display_name}, Active: {res.user.is_active}")

if __name__ == "__main__":
    asyncio.run(test())
