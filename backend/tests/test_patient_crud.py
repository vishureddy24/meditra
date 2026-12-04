import asyncio
import pytest
from unittest.mock import AsyncMock, patch, MagicMock


def test_patient_crud_flow():
    async def _async_test():
        mock_user_doc = {
            "uid": "pt_test123",
            "email": "john.doe@example.com",
            "email_normalized": "john.doe@example.com",
            "display_name": "John Doe",
            "phone_number": "+1234567890",
            "role": "patient",
            "status": "active",
            "username": "john-doe-a1b2",
            "public_profile_id": "pt_987654321",
            "created_at": "2026-10-07T00:00:00Z",
            "last_login_at": "2026-10-07T00:00:00Z",
        }

        mock_profile_doc = {
            "uid": "pt_test123",
            "full_name": "John Doe",
            "age": 35,
            "gender": "male",
            "blood_group": "O+",
            "allergies": ["penicillin"],
            "chronic_conditions": ["hypertension"],
            "emergency_contact": "+1987654321",
            "created_at": "2026-10-07T00:00:00Z",
            "updated_at": "2026-10-07T00:00:00Z",
        }

        # Mock MongoDB calls across modules
        mock_users_coll = MagicMock()
        mock_users_coll.insert_one = AsyncMock(return_value=MagicMock())
        mock_users_coll.find_one = AsyncMock(return_value=mock_user_doc)
        mock_users_coll.count_documents = AsyncMock(return_value=1)
        mock_users_coll.delete_one = AsyncMock(return_value=MagicMock(deleted_count=1))
        mock_users_coll.find_one_and_update = AsyncMock(return_value=mock_user_doc)
        
        cursor_mock = MagicMock()
        cursor_mock.sort.return_value = cursor_mock
        cursor_mock.skip.return_value = cursor_mock
        cursor_mock.limit.return_value = cursor_mock
        cursor_mock.to_list = AsyncMock(return_value=[mock_user_doc])
        mock_users_coll.find.return_value = cursor_mock

        mock_profiles_coll = MagicMock()
        mock_profiles_coll.insert_one = AsyncMock(return_value=MagicMock())
        mock_profiles_coll.find_one = AsyncMock(return_value=mock_profile_doc)
        mock_profiles_coll.delete_one = AsyncMock(return_value=MagicMock(deleted_count=1))
        mock_profiles_coll.update_one = AsyncMock(return_value=MagicMock())

        mock_reports_coll = MagicMock()
        mock_reports_coll.count_documents = AsyncMock(return_value=3)
        mock_reports_coll.delete_many = AsyncMock(return_value=MagicMock(deleted_count=3))

        mock_entities_coll = MagicMock()
        mock_entities_coll.delete_many = AsyncMock(return_value=MagicMock(deleted_count=5))

        mock_std_entities_coll = MagicMock()
        mock_std_entities_coll.delete_many = AsyncMock(return_value=MagicMock(deleted_count=2))

        with patch("app.services.user_service.users_collection", return_value=mock_users_coll), \
             patch("app.services.user_service.patient_profiles_collection", return_value=mock_profiles_coll), \
             patch("app.database.users_collection", return_value=mock_users_coll), \
             patch("app.database.patient_profiles_collection", return_value=mock_profiles_coll), \
             patch("app.database.reports_collection", return_value=mock_reports_coll), \
             patch("app.database.medical_entities_collection", return_value=mock_entities_coll), \
             patch("app.database.collections.standardized_medical_entities_collection", return_value=mock_std_entities_coll), \
             patch("app.services.session_service.revoke_all_sessions", new_callable=AsyncMock) as mock_revoke, \
             patch("app.services.user_service.generate_unique_username", new_callable=AsyncMock, return_value="john-doe-a1b2"):

            # Import service functions
            from app.services.user_service import (
                create_patient_user_admin,
                get_patient_user_details,
                list_patient_users,
                update_patient_user_admin,
                delete_patient_user_admin,
                delete_patient_profile,
                suspend_patient_user_admin,
            )

            # 1. Create Patient
            created = await create_patient_user_admin({
                "email": "john.doe@example.com",
                "display_name": "John Doe",
                "phone_number": "+1234567890",
                "full_name": "John Doe",
                "age": 35,
                "gender": "male",
                "blood_group": "O+",
                "allergies": ["penicillin"],
                "chronic_conditions": ["hypertension"],
            })
            assert created["email"] == "john.doe@example.com"
            assert created["role"] == "patient"
            assert created["report_count"] == 3

            # 2. Get Patient Details
            details = await get_patient_user_details("pt_test123")
            assert details is not None
            assert details["uid"] == "pt_test123"

            # 3. List Patients
            listed = await list_patient_users(search="John", skip=0, limit=10)
            assert listed["total"] == 1
            assert len(listed["patients"]) == 1

            # 4. Update Patient
            updated = await update_patient_user_admin("pt_test123", {"age": 36})
            assert updated is not None

            # 5. Suspend Patient
            suspended = await suspend_patient_user_admin("pt_test123", suspend=True)
            assert suspended is not None
            mock_revoke.assert_called_with("pt_test123")

            # 6. Delete Patient Profile
            profile_deleted = await delete_patient_profile("pt_test123")
            assert profile_deleted is True

            # 7. Delete Patient User & Data
            user_deleted = await delete_patient_user_admin("pt_test123")
            assert user_deleted is True

    asyncio.run(_async_test())
