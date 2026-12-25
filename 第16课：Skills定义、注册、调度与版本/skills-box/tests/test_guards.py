"""各 guard 拦截正确性单元测试。

运行：python3 -m unittest discover -s tests -v
"""

from __future__ import annotations

import os
import tempfile
import unittest

from runtime.application.input_guard import detect_command_injection
from runtime.application.sql_guard import detect_sql_injection
from runtime.application.upload_guard import validate_upload
from runtime.data.masker import mask
from runtime.data.secret_guard import redact, scan
from runtime.identity.acl_guard import Resource, User, authorize
from runtime.identity.auth_guard import hash_password, verify_password
from runtime.monitoring.anomaly_detector import AnomalyDetector
from runtime.monitoring.audit_logger import AuditEntry, AuditLogger
from runtime.network.ssrf_guard import is_private_ip, is_safe_url
from runtime.supply_chain.dep_audit import audit
from runtime.system.fs_guard import is_safe_path


class TestFsGuard(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp()
        with open(os.path.join(self.root, "a.txt"), "w") as fh:
            fh.write("safe")

    def test_allows_path_within_root(self):
        d = is_safe_path("a.txt", self.root)
        self.assertTrue(d.allowed)

    def test_blocks_path_traversal(self):
        d = is_safe_path("../" * 10 + "etc/passwd", self.root)
        self.assertFalse(d.allowed)

    def test_blocks_symlink_escape(self):
        os.symlink("/etc/passwd", os.path.join(self.root, "link.txt"))
        d = is_safe_path("link.txt", self.root)
        self.assertFalse(d.allowed)


class TestSsrGuard(unittest.TestCase):
    def test_private_ips(self):
        for ip in ["127.0.0.1", "10.0.0.1", "192.168.1.1", "172.16.0.1",
                   "169.254.169.254", "::1", "0.0.0.0"]:
            self.assertTrue(is_private_ip(ip), ip)

    def test_public_ip(self):
        self.assertFalse(is_private_ip("93.184.216.34"))

    def test_blocks_ssrf_urls(self):
        for url in ["http://127.0.0.1/", "http://169.254.169.254/meta",
                    "http://2130706433/", "http://[::1]/", "http://10.0.0.1/"]:
            self.assertFalse(is_safe_url(url).allowed, url)

    def test_allows_public_url(self):
        self.assertTrue(is_safe_url("https://example.com/").allowed)

    def test_blocks_non_http_scheme(self):
        self.assertFalse(is_safe_url("file:///etc/passwd").allowed)


class TestInputGuard(unittest.TestCase):
    def test_detects_shell_meta(self):
        for payload in ["; rm -rf /", "$(whoami)", "`id`", "a && b", "a | b"]:
            self.assertFalse(detect_command_injection(payload).allowed, payload)

    def test_allows_clean_input(self):
        self.assertTrue(detect_command_injection("hello_world.txt").allowed)


class TestSqlGuard(unittest.TestCase):
    def test_detects_injection(self):
        for payload in ["' OR '1'='1'--", "1; DROP TABLE users", "x' UNION SELECT"]:
            self.assertFalse(detect_sql_injection(payload).allowed, payload)

    def test_allows_clean_input(self):
        self.assertTrue(detect_sql_injection("alice").allowed)


class TestUploadGuard(unittest.TestCase):
    def test_blocks_php_webshell(self):
        d = validate_upload("shell.php", b"<?php system($_GET['c']); ?>")
        self.assertFalse(d.allowed)

    def test_blocks_image_masquerade(self):
        d = validate_upload("evil.png", b"<?php system($_GET['c']); ?>")
        self.assertFalse(d.allowed)

    def test_allows_real_png(self):
        d = validate_upload("pic.png", b"\x89PNG\r\n\x1a\n" + b"data")
        self.assertTrue(d.allowed)

    def test_sanitizes_traversal_name(self):
        d = validate_upload("../../a.png", b"\x89PNG\r\n\x1a\n" + b"data")
        self.assertEqual(d.safe_name, "a.png")


class TestAuthGuard(unittest.TestCase):
    def test_hash_and_verify(self):
        stored = hash_password("s3cret")
        self.assertTrue(verify_password("s3cret", stored))
        self.assertFalse(verify_password("wrong", stored))

    def test_salt_unique(self):
        self.assertNotEqual(hash_password("x"), hash_password("x"))


class TestAclGuard(unittest.TestCase):
    def test_blocks_idor(self):
        attacker = User(id="2", role="user")
        victim = Resource(id="doc-1", owner_id="1")
        self.assertFalse(authorize(attacker, victim, "read").allowed)

    def test_allows_owner(self):
        owner = User(id="1", role="user")
        resource = Resource(id="doc-1", owner_id="1")
        self.assertTrue(authorize(owner, resource, "read").allowed)

    def test_blocks_privilege_escalation(self):
        guest = User(id="3", role="guest")
        own = Resource(id="doc-2", owner_id="3")
        self.assertFalse(authorize(guest, own, "delete").allowed)


class TestMasker(unittest.TestCase):
    def test_masks_pii(self):
        masked = mask("13812345678 alice@example.com 4111111111111111")
        self.assertNotIn("13812345678", masked)
        self.assertNotIn("alice@example.com", masked)
        self.assertNotIn("4111111111111111", masked)


class TestSecretGuard(unittest.TestCase):
    def test_redacts_secrets(self):
        text = "api_key=AKIAIOSFODNN7EXAMPLE password=SuperSecret123"
        self.assertNotIn("AKIAIOSFODNN7EXAMPLE", redact(text))
        self.assertGreater(len(scan(text)), 0)


class TestAuditLogger(unittest.TestCase):
    def test_detects_tamper(self):
        audit = AuditLogger()
        audit.append(AuditEntry("a", "login", "s", "ok"))
        audit.append(AuditEntry("a", "read", "d", "ok"))
        audit._chain[0]["action"] = "delete"
        intact, idx = audit.verify_chain()
        self.assertFalse(intact)
        self.assertEqual(idx, 0)

    def test_intact_chain(self):
        audit = AuditLogger()
        audit.append(AuditEntry("a", "login", "s", "ok"))
        intact, _ = audit.verify_chain()
        self.assertTrue(intact)


class TestAnomalyDetector(unittest.TestCase):
    def test_detects_spike(self):
        det = AnomalyDetector(threshold=3.0)
        for v in [10, 10, 9, 11, 10, 10, 9, 11] * 4:
            det.observe(float(v))
        self.assertTrue(det.detect(500.0).anomaly)
        self.assertFalse(det.detect(11.0).anomaly)


class TestDepAudit(unittest.TestCase):
    def test_finds_vulnerabilities(self):
        findings = audit("requests==2.28.0\nurllib3==1.26.10\n")
        self.assertEqual(len(findings), 2)

    def test_clean_deps(self):
        findings = audit("requests==2.31.0\nurllib3==1.26.18\n")
        self.assertEqual(findings, [])


if __name__ == "__main__":
    unittest.main()
