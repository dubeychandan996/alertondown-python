import asyncio
import json
import unittest
from alertondown import AlertOnDown, AlertOnDownError, Heartbeat, heartbeat


class TestAlertOnDownPythonSDK(unittest.TestCase):
    def test_sync_heartbeat_decorator_success_and_failure(self):
        calls = []

        def mock_transport(url, method, headers, body, timeout):
            calls.append((url, method, json.loads(body.decode("utf-8")) if body else None))
            return 200, '{"ok": true}'

        @heartbeat("hb_airflow_etl", transport=mock_transport)
        def run_etl():
            return 42

        self.assertEqual(run_etl(), 42)
        self.assertEqual(calls[0][0], "https://alertondown.com/hb/hb_airflow_etl/start")
        self.assertEqual(calls[1][0], "https://alertondown.com/hb/hb_airflow_etl")
        self.assertEqual(calls[1][2]["status"], "ok")
        self.assertGreaterEqual(calls[1][2]["durationMs"], 1)

        calls.clear()

        @heartbeat("hb_airflow_etl", transport=mock_transport)
        def broken_etl():
            raise ValueError("warehouse timeout")

        with self.assertRaises(ValueError):
            broken_etl()

        self.assertEqual(calls[1][0], "https://alertondown.com/hb/hb_airflow_etl/fail")
        self.assertEqual(calls[1][2]["exitCode"], 1)
        self.assertIn("warehouse timeout", calls[1][2]["message"])

    def test_async_heartbeat_decorator(self):
        calls = []

        def mock_transport(url, method, headers, body, timeout):
            calls.append((url, json.loads(body.decode("utf-8"))))
            return 200, '{"ok": true}'

        @heartbeat("hb_async_job", transport=mock_transport)
        async def run_async():
            return "done"

        result = asyncio.run(run_async())
        self.assertEqual(result, "done")
        self.assertEqual(calls[0][0], "https://alertondown.com/hb/hb_async_job/start")
        self.assertEqual(calls[1][0], "https://alertondown.com/hb/hb_async_job")

    def test_client_auth_and_public_tools(self):
        calls = []

        def mock_transport(url, method, headers, body, timeout):
            calls.append((url, method, headers, json.loads(body.decode("utf-8")) if body else None))
            return 200, '{"ok": true, "monitors": []}'

        client = AlertOnDown(api_key="aod_mcp_test", transport=mock_transport)
        client.list_monitors()
        client.check_headers("https://alertondown.com")

        self.assertEqual(calls[0][2]["Authorization"], "Bearer aod_mcp_test")
        self.assertNotIn("Authorization", calls[1][2])
        self.assertEqual(calls[1][3], {"mode": "headers", "target": "https://alertondown.com"})

        no_key_client = AlertOnDown(api_key="", transport=mock_transport)
        with self.assertRaises(AlertOnDownError):
            no_key_client.list_monitors()


if __name__ == "__main__":
    unittest.main()
