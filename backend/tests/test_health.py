import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException
from sqlalchemy.exc import OperationalError

import app.main as main_module


class HealthCheckTests(unittest.TestCase):
    def test_health_returns_healthy_after_database_probe(self):
        connection = Mock()
        connection_context = Mock()
        connection_context.__enter__ = Mock(return_value=connection)
        connection_context.__exit__ = Mock(return_value=False)

        with patch.object(main_module.engine, "connect", return_value=connection_context):
            result = main_module.health_check()

        self.assertEqual(result, {"status": "healthy"})
        connection.execute.assert_called_once()

    def test_health_returns_safe_unavailable_response_for_database_error(self):
        database_error = OperationalError("SELECT 1", {}, Exception("sensitive database detail"))
        with patch.object(main_module.engine, "connect", side_effect=database_error):
            with self.assertLogs("app.main", level="ERROR") as captured:
                with self.assertRaises(HTTPException) as raised:
                    main_module.health_check()

        self.assertEqual(raised.exception.status_code, 503)
        self.assertEqual(raised.exception.detail, "Service is temporarily unavailable.")
        self.assertNotIn("sensitive database detail", str(captured.output))


if __name__ == "__main__":
    unittest.main()
