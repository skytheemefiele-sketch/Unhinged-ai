import unittest
from unittest.mock import patch, MagicMock

from training.reference.subnet_scanner import (
    check_host, parse_network, scan_subnet, validate_port,
)


class SubnetScannerTests(unittest.TestCase):
    def test_parse_ipv4_network(self):
        self.assertEqual(str(parse_network("192.168.4.9/24")), "192.168.4.0/24")

    def test_reject_invalid_network(self):
        with self.assertRaises(ValueError):
            parse_network("not-a-cidr")

    def test_reject_ipv6_network(self):
        with self.assertRaises(ValueError):
            parse_network("2001:db8::/64")

    def test_validate_port_boundaries(self):
        self.assertEqual(validate_port(1), 1)
        self.assertEqual(validate_port(65535), 65535)
        for value in (0, 65536, -1, True, "80"):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    validate_port(value)

    @patch("training.reference.subnet_scanner.socket.create_connection")
    def test_check_host_closes_successful_socket(self, create_connection):
        sock = MagicMock()
        create_connection.return_value.__enter__.return_value = sock
        self.assertEqual(check_host("192.0.2.1", 443), "192.0.2.1")
        create_connection.assert_called_once_with(("192.0.2.1", 443), timeout=2.0)
        create_connection.return_value.__exit__.assert_called_once()

    @patch("training.reference.subnet_scanner.socket.create_connection",
           side_effect=OSError("connection failed"))
    def test_check_host_handles_connection_failure(self, create_connection):
        self.assertIsNone(check_host("192.0.2.1", 443))

    @patch("training.reference.subnet_scanner.ThreadPoolExecutor")
    def test_scan_uses_20_workers_and_only_returns_successes(self, executor_cls):
        executor = executor_cls.return_value.__enter__.return_value
        executor.map.return_value = ["192.0.2.1", None, "192.0.2.3"]
        self.assertEqual(
            scan_subnet("192.0.2.0/30", 443),
            ["192.0.2.1", "192.0.2.3"],
        )
        executor_cls.assert_called_once_with(max_workers=20)
        self.assertEqual(len(list(executor.map.call_args.args[1])), 2)


if __name__ == "__main__":
    unittest.main()
