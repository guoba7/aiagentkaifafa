"""第 3 轮防护原语自测：网络层（SSRF、DNS 固定、拦截代理）与数据层（机密识别、脱敏、口令哈希）。"""

from __future__ import annotations

import http.client
import threading
import unittest
from unittest import mock

from runtime.data import crypto_helper, masker, secret_guard
from runtime.network import dns_policy, proxy_guard, ssrf_guard


class SsrfGuardTests(unittest.TestCase):
    def test_safe_public_ip_classification(self):
        for address in (
            "8.8.8.8",
            "93.184.216.34",
            "1.1.1.1",
            "2606:4700:4700::1111",
        ):
            with self.subTest(address=address):
                self.assertTrue(ssrf_guard.is_safe_ip(address))

    def test_unsafe_ip_classification(self):
        for address in (
            "127.0.0.1",
            "127.255.255.254",
            "10.0.0.1",
            "172.16.0.1",
            "172.31.255.255",
            "192.168.0.1",
            "169.254.169.254",
            "169.254.0.1",
            "0.0.0.0",
            "::1",
            "::",
            "fc00::1",
            "fe80::1",
            "::ffff:127.0.0.1",
            "::ffff:169.254.169.254",
            "224.0.0.1",
            "255.255.255.255",
        ):
            with self.subTest(address=address):
                self.assertFalse(ssrf_guard.is_safe_ip(address))
        self.assertFalse(ssrf_guard.is_safe_ip("not-an-ip"))
        self.assertFalse(ssrf_guard.is_safe_ip(None))

    def test_blocked_hosts_without_dns(self):
        for host in (
            "127.0.0.1",
            "127.1.2.3",
            "10.1.2.3",
            "172.16.5.4",
            "192.168.10.20",
            "169.254.169.254",
            "localhost",
            "LOCALHOST.",
            "api.localhost",
            "[::1]",
            "::1",
            "::ffff:127.0.0.1",
            "",
            "bad host",
        ):
            with self.subTest(host=host):
                self.assertFalse(ssrf_guard.is_safe_host(host))

    def test_domain_resolution_requires_all_addresses_public(self):
        public_resolver = lambda host: ["93.184.216.34", "2606:4700:4700::1111"]
        self.assertTrue(
            ssrf_guard.is_safe_host("cdn.example.test", resolver=public_resolver)
        )

        for resolver in (
            lambda host: ["93.184.216.34", "10.0.0.1"],
            lambda host: ["127.0.0.1"],
            lambda host: [],
            lambda host: None,
            lambda host: 1 / 0,
            lambda host: ["not-an-ip"],
        ):
            with self.subTest(resolver=resolver):
                self.assertFalse(
                    ssrf_guard.is_safe_host("cdn.example.test", resolver=resolver)
                )

        # 解析器返回单个字符串时按单个地址处理。
        self.assertTrue(
            ssrf_guard.is_safe_host(
                "cdn.example.test", resolver=lambda host: "93.184.216.34"
            )
        )

    def test_safe_url_scheme_port_and_host(self):
        for url in (
            "http://93.184.216.34/",
            "https://93.184.216.34/",
            "http://93.184.216.34:80/path",
            "https://93.184.216.34:443/path",
            "http://93.184.216.34:8080/path",
            "https://93.184.216.34:8443/path",
            "http://93.184.216.34:8000/path",
            "https://[2606:4700:4700::1111]/",
        ):
            with self.subTest(url=url):
                self.assertTrue(ssrf_guard.is_safe_url(url))

        for url in (
            "",
            "ftp://93.184.216.34/file",
            "file:///etc/passwd",
            "javascript:alert(1)",
            "http:///etc/passwd",
            "http://93.184.216.34:22/",
            "http://93.184.216.34:6379/",
            "http://93.184.216.34:0/",
            "http://93.184.216.34:bad/",
            "http://user:pass@93.184.216.34/",
            "http://93.184.216.34@127.0.0.1/",
            "http://127.0.0.1/",
            "http://169.254.169.254/latest/meta-data/",
            "http://localhost/",
            "http://api.localhost/",
            "http://10.0.0.1/",
            "http://172.16.0.1/",
            "http://192.168.1.1/",
            "http://[::1]/",
            "http://[::ffff:127.0.0.1]/",
            "http://93.184.216.34\\@127.0.0.1/",
            "http://93.184.216.34/\n",
        ):
            with self.subTest(url=url):
                self.assertFalse(ssrf_guard.is_safe_url(url))

    def test_safe_url_uses_injected_local_resolver(self):
        self.assertTrue(
            ssrf_guard.is_safe_url(
                "https://cdn.example.test/data",
                resolver=lambda host: ["93.184.216.34"],
            )
        )
        self.assertFalse(
            ssrf_guard.is_safe_url(
                "https://cdn.example.test/data",
                resolver=lambda host: ["10.0.0.8"],
            )
        )


class DnsPolicyTests(unittest.TestCase):
    def test_resolve_pinned_ip_literals(self):
        target = dns_policy.resolve_pinned("8.8.8.8")
        self.assertIsNotNone(target)
        self.assertEqual(target.host, "8.8.8.8")
        self.assertEqual(target.ip, "8.8.8.8")
        self.assertEqual(target.addresses, ("8.8.8.8",))

        self.assertIsNone(dns_policy.resolve_pinned("127.0.0.1"))
        self.assertIsNone(dns_policy.resolve_pinned("169.254.169.254"))
        self.assertIsNone(dns_policy.resolve_pinned("localhost"))

    def test_resolve_pinned_never_queries_dns_without_resolver(self):
        self.assertIsNone(dns_policy.resolve_pinned("cdn.example.test"))

    def test_resolve_pinned_validates_and_pins(self):
        calls = []

        def resolver(host):
            calls.append(host)
            return ["93.184.216.34", "93.184.216.35", "93.184.216.34"]

        target = dns_policy.resolve_pinned("CDN.Example.Test.", resolver=resolver)
        self.assertIsNotNone(target)
        self.assertEqual(calls, ["cdn.example.test"])
        self.assertEqual(target.host, "cdn.example.test")
        self.assertEqual(target.ip, "93.184.216.34")
        self.assertEqual(target.addresses, ("93.184.216.34", "93.184.216.35"))

    def test_resolve_pinned_rejects_bad_resolutions(self):
        for resolver in (
            lambda host: [],
            lambda host: None,
            lambda host: "93.184.216.34",
            lambda host: ["93.184.216.34", "127.0.0.1"],
            lambda host: ["10.0.0.1"],
            lambda host: ["169.254.169.254"],
            lambda host: ["not-an-ip"],
            lambda host: 1 / 0,
        ):
            with self.subTest(resolver=resolver):
                self.assertIsNone(
                    dns_policy.resolve_pinned("cdn.example.test", resolver=resolver)
                )

    def test_verify_pinned_address_blocks_rebinding(self):
        target = dns_policy.resolve_pinned(
            "cdn.example.test", resolver=lambda host: ["93.184.216.34"]
        )
        self.assertIsNotNone(target)
        self.assertTrue(dns_policy.verify_pinned_address(target, "93.184.216.34"))
        self.assertFalse(dns_policy.verify_pinned_address(target, "127.0.0.1"))
        self.assertFalse(dns_policy.verify_pinned_address(target, "93.184.216.35"))
        self.assertFalse(dns_policy.verify_pinned_address(target, "bad"))

        unsafe_target = dns_policy.PinnedTarget(
            host="x", ip="127.0.0.1", addresses=("127.0.0.1",)
        )
        self.assertFalse(dns_policy.verify_pinned_address(unsafe_target, "127.0.0.1"))


class ProxyGuardTests(unittest.TestCase):
    def setUp(self):
        self.server = proxy_guard.create_proxy_server()
        self.host, self.port = self.server.server_address
        self.thread = threading.Thread(
            target=self.server.serve_forever, daemon=True
        )
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)

    def _request(self, method, target, headers=None):
        conn = http.client.HTTPConnection(self.host, self.port, timeout=3)
        try:
            conn.request(method, target, headers=headers or {})
            response = conn.getresponse()
            body = response.read()
            return response.status, dict(response.getheaders()), body
        finally:
            conn.close()

    def test_binds_loopback_random_port(self):
        self.assertEqual(self.host, "127.0.0.1")
        self.assertIsInstance(self.port, int)
        self.assertGreater(self.port, 0)
        self.assertFalse(proxy_guard.GuardHandler.forwarding_enabled)

    def test_rejects_non_loopback_bind(self):
        with self.assertRaises(ValueError):
            proxy_guard.create_proxy_server(host="0.0.0.0")
        with self.assertRaises(ValueError):
            proxy_guard.create_proxy_server(port=-1)

    def test_get_blocks_loopback_and_metadata(self):
        for target in (
            "http://127.0.0.1/",
            "http://169.254.169.254/latest/meta-data/",
            "http://localhost/",
            "http://93.184.216.34:22/",
        ):
            with self.subTest(target=target):
                status, headers, _ = self._request("GET", target)
                self.assertEqual(status, 403)
                self.assertEqual(headers.get("X-Proxy-Guard"), "deny")

    def test_connect_blocks_loopback_and_metadata(self):
        for target in ("127.0.0.1:443", "169.254.169.254:443", "[::1]:443"):
            with self.subTest(target=target):
                status, headers, _ = self._request("CONNECT", target)
                self.assertEqual(status, 403)
                self.assertEqual(headers.get("X-Proxy-Guard"), "deny")

    def test_allowed_target_is_explicitly_validation_only(self):
        status, headers, body = self._request("GET", "http://93.184.216.34/")
        self.assertEqual(status, 501)
        self.assertEqual(headers.get("X-Proxy-Guard"), "allow-validation-only")
        self.assertEqual(headers.get("X-Proxy-Guard-Mode"), "validation-only")
        self.assertIn(b"does not forward", body)

        status, headers, _ = self._request("CONNECT", "93.184.216.34:443")
        self.assertEqual(status, 501)
        self.assertEqual(headers.get("X-Proxy-Guard"), "allow-validation-only")

    def test_origin_form_uses_host_header(self):
        status, _, _ = self._request("GET", "/path", {"Host": "127.0.0.1"})
        self.assertEqual(status, 403)
        status, headers, _ = self._request(
            "GET", "/path", {"Host": "93.184.216.34"}
        )
        self.assertEqual(status, 501)
        self.assertEqual(headers.get("X-Proxy-Guard"), "allow-validation-only")

    def test_handler_calls_ssrf_guard_for_connect_and_http(self):
        with mock.patch.object(
            proxy_guard.ssrf_guard, "is_safe_url", return_value=False
        ) as mocked:
            status_get, _, _ = self._request("GET", "http://93.184.216.34/")
            status_connect, _, _ = self._request(
                "CONNECT", "93.184.216.34:443"
            )
        self.assertEqual(status_get, 403)
        self.assertEqual(status_connect, 403)
        self.assertEqual(mocked.call_count, 2)
        called_urls = [call.args[0] for call in mocked.call_args_list]
        self.assertIn("http://93.184.216.34/", called_urls)
        self.assertIn("https://93.184.216.34:443/", called_urls)


class SecretGuardTests(unittest.TestCase):
    def test_secret_filenames(self):
        for name in (
            ".env",
            "/app/.env",
            ".env.local",
            "config/.env.production",
            "id_rsa",
            "home/.ssh/id_ed25519",
            "keys/server.pem",
            "private.KEY",
            ".aws/credentials",
            "C:\\Users\\alice\\.aws\\credentials",
            "credentials",
            ".netrc",
            "bundle.p12",
        ):
            with self.subTest(name=name):
                self.assertTrue(secret_guard.is_secret_filename(name))

        for name in (
            "",
            "notes.txt",
            "id_rsa.pub",
            "readme.md",
            "image.png",
            "config.json",
            "public.pem.txt",
            None,
        ):
            with self.subTest(name=name):
                self.assertFalse(secret_guard.is_secret_filename(name))

    def test_shannon_entropy(self):
        self.assertEqual(secret_guard.shannon_entropy(""), 0.0)
        self.assertAlmostEqual(secret_guard.shannon_entropy("aaaa"), 0.0)
        self.assertAlmostEqual(secret_guard.shannon_entropy("aabb"), 1.0)
        self.assertAlmostEqual(secret_guard.shannon_entropy("abcd"), 2.0)
        self.assertAlmostEqual(
            secret_guard.shannon_entropy("abcdefgh"), 3.0
        )

    def test_scan_private_key_headers(self):
        for header in (
            "PRIVATE KEY",
            "OPENSSH PRIVATE KEY",
            "RSA PRIVATE KEY",
            "EC PRIVATE KEY",
            "ENCRYPTED PRIVATE KEY",
        ):
            text = "-----BEGIN {}-----\nU0FOREJPRQ==\n-----END {}-----\n".format(
                header, header
            )
            with self.subTest(header=header):
                labels = secret_guard.scan_secret_content(text)
                self.assertEqual(labels, [secret_guard.RULE_PRIVATE_KEY])

        # 缺少 END 的半个私钥头同样必须命中。
        self.assertIn(
            secret_guard.RULE_PRIVATE_KEY,
            secret_guard.scan_secret_content("-----BEGIN PRIVATE KEY-----\nabc"),
        )
        self.assertEqual(
            secret_guard.scan_secret_content(
                "-----BEGIN PUBLIC KEY-----\nAAAA\n-----END PUBLIC KEY-----"
            ),
            [],
        )

    def test_scan_aws_key_and_high_entropy_token(self):
        aws = "AKIA" + "ABCDEFGHIJKLMNOP"
        self.assertEqual(
            secret_guard.scan_secret_content("id=" + aws + "\n"),
            [secret_guard.RULE_AWS_ACCESS_KEY],
        )
        token = "tok_fake_5f3a9c2e7b1d4a6f8c0e"
        self.assertEqual(
            secret_guard.scan_secret_content("token=" + token),
            [secret_guard.RULE_HIGH_ENTROPY],
        )
        self.assertEqual(
            secret_guard.scan_secret_content("normal log line user=alice action=login"),
            [],
        )

    def test_scan_returns_all_labels_in_rule_order(self):
        text = (
            "-----BEGIN PRIVATE KEY-----\nU0FOREJPRQ==\n-----END PRIVATE KEY-----\n"
            "aws=AKIAABCDEFGHIJKLMNOP\n"
            "token=tok_fake_5f3a9c2e7b1d4a6f8c0e\n"
        )
        self.assertEqual(
            secret_guard.scan_secret_content(text),
            [
                secret_guard.RULE_PRIVATE_KEY,
                secret_guard.RULE_AWS_ACCESS_KEY,
                secret_guard.RULE_HIGH_ENTROPY,
            ],
        )

    def test_high_entropy_requires_length_and_entropy(self):
        self.assertEqual(secret_guard.scan_secret_content("a" * 64), [])
        self.assertEqual(secret_guard.scan_secret_content("short123"), [])
        self.assertEqual(secret_guard.scan_secret_content("hello world"), [])


class MaskerTests(unittest.TestCase):
    def test_masks_private_key_block_and_preserves_context(self):
        text = (
            "before\n-----BEGIN OPENSSH PRIVATE KEY-----\n"
            "U0FOREJPWF9GQUtFX0tFWV9ET19OT1RfVVNFXw==\n"
            "-----END OPENSSH PRIVATE KEY-----\nafter\n"
        )
        masked = masker.mask_secret(text)
        self.assertNotIn("PRIVATE KEY", masked)
        self.assertIn("before", masked)
        self.assertIn("after", masked)
        self.assertIn(masker.REDACTED, masked)
        self.assertEqual(secret_guard.scan_secret_content(masked), [])

    def test_masks_aws_key_and_high_entropy_token(self):
        aws = "AKIA" + "ABCDEFGHIJKLMNOP"
        token = "tok_fake_5f3a9c2e7b1d4a6f8c0e"
        masked = masker.mask_secret(
            "aws={} other={} end".format(aws, token)
        )
        self.assertEqual(masked, "aws=[REDACTED] other=[REDACTED] end")

    def test_masks_sensitive_key_value_fields(self):
        self.assertEqual(
            masker.mask_secret("user=alice password=FakePassw0rd!2024"),
            "user=alice password=[REDACTED]",
        )
        self.assertEqual(
            masker.mask_secret(
                '{"user": "alice", "password": "hunter2", "token": "abc123"}'
            ),
            '{"user": "alice", "password": "[REDACTED]", "token": "[REDACTED]"}',
        )
        self.assertEqual(
            masker.mask_secret("Authorization: Bearer fake.token.value"),
            "Authorization: [REDACTED]",
        )
        self.assertEqual(
            masker.mask_secret("api_token = secret-value"),
            "api_token = [REDACTED]",
        )

    def test_plain_text_and_empty_input(self):
        self.assertEqual(masker.mask_secret("nothing sensitive here"), "nothing sensitive here")
        self.assertEqual(masker.mask_secret(""), "")
        self.assertEqual(masker.mask_secret(None), "")


class CryptoHelperTests(unittest.TestCase):
    def test_hash_and_verify_round_trip(self):
        stored = crypto_helper.hash_password("fake-pass", iterations=1000)
        self.assertTrue(stored.startswith(crypto_helper.ALGORITHM + "$1000$"))
        self.assertEqual(len(stored.split("$")), 4)
        self.assertTrue(crypto_helper.verify_password("fake-pass", stored))
        self.assertFalse(crypto_helper.verify_password("wrong-pass", stored))

    def test_random_salt_makes_hashes_differ(self):
        first = crypto_helper.hash_password("same-pass", iterations=1000)
        second = crypto_helper.hash_password("same-pass", iterations=1000)
        self.assertNotEqual(first, second)
        self.assertTrue(crypto_helper.verify_password("same-pass", first))
        self.assertTrue(crypto_helper.verify_password("same-pass", second))

    def test_fixed_salt_is_deterministic(self):
        salt = b"0123456789abcdef"
        first = crypto_helper.hash_password("pw", salt=salt, iterations=1000)
        second = crypto_helper.hash_password("pw", salt=salt, iterations=1000)
        self.assertEqual(first, second)

    def test_malformed_or_tampered_hashes_are_rejected(self):
        stored = crypto_helper.hash_password("pw", iterations=1000)
        algorithm, iterations, salt_hex, hash_hex = stored.split("$")
        tampered = "$".join([algorithm, iterations, salt_hex, "00" * 32])
        for bad in (
            "",
            "plain-text",
            "md5$1000$00$00",
            "pbkdf2_sha256$abc$" + salt_hex + "$" + hash_hex,
            "pbkdf2_sha256$0$" + salt_hex + "$" + hash_hex,
            "pbkdf2_sha256$1000$zz$" + hash_hex,
            tampered,
            None,
        ):
            with self.subTest(bad=bad):
                self.assertFalse(crypto_helper.verify_password("pw", bad))

    def test_constant_time_compare(self):
        self.assertTrue(crypto_helper.constant_time_compare("abc", "abc"))
        self.assertTrue(crypto_helper.constant_time_compare("中文", "中文".encode("utf-8")))
        self.assertTrue(crypto_helper.constant_time_compare(b"\x00\x01", b"\x00\x01"))
        self.assertFalse(crypto_helper.constant_time_compare("abc", "abd"))
        self.assertFalse(crypto_helper.constant_time_compare("abc", "abcd"))
        self.assertFalse(crypto_helper.constant_time_compare("abc", 123))
        self.assertFalse(crypto_helper.constant_time_compare(None, None))


if __name__ == "__main__":
    unittest.main()
