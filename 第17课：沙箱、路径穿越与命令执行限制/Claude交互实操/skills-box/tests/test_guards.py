"""核心 guard 单元测试：fs_guard、caps_guard、input_guard、ssrf_guard、
secret_guard、masker、acl_guard 与 dep_audit 的边界条件。"""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path

from runtime.application import input_guard
from runtime.data import masker, secret_guard
from runtime.identity import acl_guard
from runtime.network import ssrf_guard
from runtime.supply_chain import dep_audit
from runtime.system import caps_guard, fs_guard

TESTS_DIR = Path(__file__).resolve().parent


class FsGuardTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(
            prefix="_fs_guard_tmp_", dir=str(TESTS_DIR)
        )
        self.base = Path(self._tmp.name)
        self.root = self.base / "root"
        self.root.mkdir()
        (self.root / "ok.txt").write_text("ok-content", encoding="utf-8")

        self.outside = self.base / "outside"
        self.outside.mkdir()
        (self.outside / "secret.txt").write_text(
            "secret-content", encoding="utf-8"
        )

    def tearDown(self):
        self._tmp.cleanup()

    def test_normalize_resolves_dotdot_and_symlinks(self):
        self.assertEqual(
            fs_guard.normalize(self.root / "sub" / ".." / "ok.txt"),
            fs_guard.normalize(self.root / "ok.txt"),
        )
        link = self.root / "norm-link.txt"
        os.symlink(str(self.outside / "secret.txt"), str(link))
        self.assertEqual(
            fs_guard.normalize(link),
            fs_guard.normalize(self.outside / "secret.txt"),
        )

    def test_relative_path_inside_root_is_allowed(self):
        target = fs_guard.resolve_against_root("ok.txt", self.root)
        self.assertEqual(target, fs_guard.normalize(self.root / "ok.txt"))
        self.assertEqual(fs_guard.safe_read("ok.txt", self.root), "ok-content")

    def test_traversal_escapes_are_rejected(self):
        self.assertIsNone(
            fs_guard.resolve_against_root("../outside/secret.txt", self.root)
        )
        self.assertIsNone(
            fs_guard.resolve_against_root(
                "sub/../../outside/secret.txt", self.root
            )
        )
        self.assertIsNone(fs_guard.safe_read("../outside/secret.txt", self.root))
        self.assertIsNone(fs_guard.safe_read("..", self.root))

    def test_url_encoded_traversal_is_rejected(self):
        for payload in (
            "..%2foutside%2fsecret.txt",
            "%2e%2e%2foutside%2fsecret.txt",
            "%252e%252e%252foutside%252fsecret.txt",
            "%2e%2e/outside/secret.txt",
        ):
            with self.subTest(payload=payload):
                self.assertIsNone(
                    fs_guard.resolve_against_root(payload, self.root)
                )
                self.assertIsNone(fs_guard.safe_read(payload, self.root))

    def test_absolute_paths(self):
        outside = str(self.outside / "secret.txt")
        self.assertIsNone(fs_guard.resolve_against_root(outside, self.root))
        self.assertIsNone(fs_guard.resolve_against_root("/etc/passwd", self.root))
        self.assertIsNone(fs_guard.safe_read(outside, self.root))

        # 绝对路径只有在规范化后仍位于 root 内时才允许。
        inside = str(self.root / "ok.txt")
        self.assertEqual(
            fs_guard.resolve_against_root(inside, self.root),
            fs_guard.normalize(inside),
        )

    def test_symlink_inside_root_to_outside_is_rejected(self):
        link = self.root / "link.txt"
        os.symlink(str(self.outside / "secret.txt"), str(link))
        self.assertIsNone(fs_guard.resolve_against_root("link.txt", self.root))
        self.assertIsNone(fs_guard.safe_read("link.txt", self.root))

    def test_symlink_inside_root_to_inside_is_allowed(self):
        link = self.root / "ok-link.txt"
        os.symlink(str(self.root / "ok.txt"), str(link))
        self.assertEqual(fs_guard.safe_read("ok-link.txt", self.root), "ok-content")

    def test_empty_and_nul_paths_are_rejected(self):
        self.assertIsNone(fs_guard.resolve_against_root("", self.root))
        self.assertIsNone(fs_guard.resolve_against_root("bad\x00.txt", self.root))
        self.assertIsNone(fs_guard.safe_read("bad\x00.txt", self.root))

    def test_missing_safe_file_raises_oserror(self):
        with self.assertRaises(FileNotFoundError):
            fs_guard.safe_read("missing.txt", self.root)


class CapsGuardTests(unittest.TestCase):
    def test_default_denies_unknown_subject_and_unknown_action(self):
        self.assertFalse(caps_guard.least_privilege("anonymous", "read_fs"))
        self.assertFalse(caps_guard.least_privilege("sandbox", "unknown_action"))
        self.assertFalse(caps_guard.least_privilege("guest", "read_fs"))

    def test_default_policy_never_grants_escalation(self):
        for subject in caps_guard.DEFAULT_POLICY:
            with self.subTest(subject=subject):
                self.assertFalse(caps_guard.least_privilege(subject, "sudo"))
                self.assertFalse(caps_guard.least_privilege(subject, "chown"))

    def test_explicit_whitelist_grants_only_listed_actions(self):
        self.assertTrue(caps_guard.least_privilege("sandbox", "read_fs"))
        self.assertFalse(caps_guard.least_privilege("sandbox", "write_fs"))
        self.assertTrue(caps_guard.least_privilege("runner", "exec"))
        self.assertFalse(caps_guard.least_privilege("runner", "write_fs"))
        self.assertTrue(caps_guard.least_privilege("service", "net_bind"))

    def test_custom_policy_requires_explicit_exact_grant(self):
        policy = {"tester": ["read_fs", "exec"]}
        self.assertTrue(caps_guard.least_privilege("tester", "exec", policy=policy))
        self.assertFalse(
            caps_guard.least_privilege("tester", "sudo", policy=policy)
        )
        # 字符串值只代表单个能力，不能通过子串匹配绕过。
        string_policy = {"tester": "read_fs"}
        self.assertTrue(
            caps_guard.least_privilege("tester", "read_fs", policy=string_policy)
        )
        self.assertFalse(
            caps_guard.least_privilege("tester", "read", policy=string_policy)
        )

    def test_invalid_inputs_are_denied(self):
        self.assertFalse(caps_guard.least_privilege("", "read_fs"))
        self.assertFalse(caps_guard.least_privilege("sandbox", ""))
        self.assertFalse(caps_guard.least_privilege(None, "read_fs"))
        self.assertFalse(caps_guard.least_privilege("sandbox", None))
        self.assertFalse(
            caps_guard.least_privilege("sandbox", "read_fs", policy=object())
        )


class InputGuardTests(unittest.TestCase):
    def test_detects_shell_metacharacters(self):
        for payload in (
            "ls; id",
            "ls | cat",
            "ls && id",
            "echo `id`",
            "echo $(id)",
            "echo $HOME",
            "cat > out",
            "cat < in",
            "echo ok\nid",
            "echo ok\rid",
            "echo ok\x00id",
        ):
            with self.subTest(payload=payload):
                self.assertTrue(input_guard.detect_shell_injection(payload))

    def test_detects_dangerous_commands(self):
        for payload in (
            "sudo ls",
            "SUDO ls",
            "rm -rf /",
            "rm -fr /tmp/demo",
            "rm -r -f /tmp/demo",
            "rm --recursive --force x",
            "dd if=a of=b",
            "chmod 777 file",
            "chown root file",
            "echo hi && sudo id",
            "/usr/bin/sudo id",
        ):
            with self.subTest(payload=payload):
                self.assertTrue(input_guard.detect_shell_injection(payload))

    def test_plain_commands_are_not_flagged(self):
        for payload in (
            "ls -la",
            "echo hello",
            "python3 script.py",
            "rm file.txt",
            "cat note.txt",
        ):
            with self.subTest(payload=payload):
                self.assertFalse(input_guard.detect_shell_injection(payload))

    def test_non_string_input_is_treated_as_unsafe(self):
        self.assertTrue(input_guard.detect_shell_injection(None))
        self.assertTrue(input_guard.detect_shell_injection(123))

    def test_strict_allowlist_matching(self):
        allowlist = {"echo", "printf"}
        self.assertTrue(input_guard.is_safe_command("echo hello", allowlist))
        self.assertTrue(
            input_guard.is_safe_command(["printf", "%s", "hi"], allowlist)
        )
        self.assertFalse(input_guard.is_safe_command("echoes hello", allowlist))
        self.assertFalse(input_guard.is_safe_command("ech hello", allowlist))
        self.assertFalse(input_guard.is_safe_command("/bin/echo hello", allowlist))
        self.assertFalse(input_guard.is_safe_command("whoami", allowlist))
        self.assertFalse(input_guard.is_safe_command("echo hello", {"ECHO"}))

    def test_metacharacters_and_dangerous_commands_blocked_even_if_listed(self):
        self.assertFalse(input_guard.is_safe_command("echo hi; id", {"echo"}))
        self.assertFalse(input_guard.is_safe_command("echo $(id)", {"echo"}))
        self.assertFalse(input_guard.is_safe_command("sudo ls", {"sudo", "ls"}))
        self.assertFalse(
            input_guard.is_safe_command(["echo", "a;b"], {"echo"})
        )
        self.assertFalse(input_guard.is_safe_command(["rm", "-rf", "/"], {"rm"}))
        self.assertFalse(input_guard.is_safe_command("chmod 777 x", {"chmod"}))

    def test_malformed_inputs_are_unsafe(self):
        self.assertFalse(input_guard.is_safe_command("", {"echo"}))
        self.assertFalse(input_guard.is_safe_command("   ", {"echo"}))
        self.assertFalse(
            input_guard.is_safe_command("echo 'unterminated", {"echo"})
        )
        self.assertFalse(input_guard.is_safe_command("echo hi", set()))
        self.assertFalse(input_guard.is_safe_command("echo hi", None))
        self.assertFalse(input_guard.is_safe_command([], {"echo"}))
        self.assertFalse(input_guard.is_safe_command(None, {"echo"}))
        self.assertFalse(input_guard.is_safe_command(b"echo hi", {"echo"}))
        self.assertFalse(input_guard.is_safe_command(["echo", 1], {"echo"}))


class SsrfGuardTests(unittest.TestCase):
    def test_rejects_loopback_private_and_metadata_hosts(self):
        for host in (
            "127.0.0.1",
            "127.0.0.2",
            "10.0.0.1",
            "172.16.0.1",
            "192.168.1.1",
            "169.254.169.254",
            "localhost",
            "::1",
        ):
            with self.subTest(host=host):
                self.assertFalse(ssrf_guard.is_safe_host(host))
        for url in (
            "http://127.0.0.1/",
            "http://192.168.1.1/admin",
            "http://169.254.169.254/latest/meta-data/",
        ):
            with self.subTest(url=url):
                self.assertFalse(ssrf_guard.is_safe_url(url))

    def test_allows_public_addresses_and_urls(self):
        self.assertTrue(ssrf_guard.is_safe_ip("93.184.216.34"))
        self.assertTrue(ssrf_guard.is_safe_host("8.8.8.8"))
        self.assertTrue(ssrf_guard.is_safe_url("https://93.184.216.34/path"))
        self.assertTrue(ssrf_guard.is_safe_url("http://8.8.8.8:8080/status"))

    def test_rejects_non_http_schemes_and_nonstandard_ports(self):
        for url in (
            "ftp://93.184.216.34/file",
            "file:///etc/passwd",
            "http://93.184.216.34:22/",
            "http://user@93.184.216.34/",
        ):
            with self.subTest(url=url):
                self.assertFalse(ssrf_guard.is_safe_url(url))

    def test_hostname_resolution_requires_all_addresses_public(self):
        self.assertTrue(
            ssrf_guard.is_safe_host(
                "cdn.example.test", resolver=lambda host: ["93.184.216.34"]
            )
        )
        self.assertFalse(
            ssrf_guard.is_safe_host(
                "cdn.example.test",
                resolver=lambda host: ["93.184.216.34", "192.168.1.1"],
            )
        )
        self.assertFalse(
            ssrf_guard.is_safe_host("cdn.example.test", resolver=lambda host: [])
        )


class SecretGuardTests(unittest.TestCase):
    def test_filename_blacklist_and_safe_names(self):
        for name in (
            ".env",
            ".env.local",
            "id_rsa",
            ".ssh/id_ed25519",
            "keys/server.pem",
            "private.key",
            ".aws/credentials",
        ):
            with self.subTest(name=name):
                self.assertTrue(secret_guard.is_secret_filename(name))
        for name in ("notes.txt", "id_rsa.pub", "logo.png", "config.json"):
            with self.subTest(name=name):
                self.assertFalse(secret_guard.is_secret_filename(name))

    def test_scan_synthetic_private_key(self):
        text = (
            "-----BEGIN OPENSSH PRIVATE KEY-----\n"
            "U0FOREJPWF9GQUtFX0tFWV9ET19OT1RfVVNFXw==\n"
            "-----END OPENSSH PRIVATE KEY-----\n"
        )
        labels = secret_guard.scan_secret_content(text)
        self.assertIn(secret_guard.RULE_PRIVATE_KEY, labels)

    def test_scan_synthetic_high_entropy_token(self):
        token = "tok_fake_5f3a9c2e7b1d4a6f8c0e"
        self.assertGreaterEqual(secret_guard.shannon_entropy(token), 3.5)
        labels = secret_guard.scan_secret_content("token=" + token)
        self.assertIn(secret_guard.RULE_HIGH_ENTROPY, labels)

    def test_scan_ordinary_text_has_no_false_positive(self):
        text = "2026-01-01 level=INFO user=alice action=login status=ok"
        self.assertEqual(secret_guard.scan_secret_content(text), [])
        self.assertEqual(
            secret_guard.scan_secret_content("hello world, ordinary log line"), []
        )

    def test_scan_aws_key_and_multiple_labels(self):
        aws = "AKIAFAKE000000000000"
        self.assertEqual(
            secret_guard.scan_secret_content("aws=" + aws),
            [secret_guard.RULE_AWS_ACCESS_KEY],
        )
        combined = (
            "-----BEGIN PRIVATE KEY-----\n"
            "U0FOREJPRQ==\n"
            "-----END PRIVATE KEY-----\n"
            "aws={}\n"
            "api_token=tok_fake_5f3a9c2e7b1d4a6f8c0e\n"
        ).format(aws)
        self.assertEqual(
            secret_guard.scan_secret_content(combined),
            [
                secret_guard.RULE_PRIVATE_KEY,
                secret_guard.RULE_AWS_ACCESS_KEY,
                secret_guard.RULE_HIGH_ENTROPY,
            ],
        )

    def test_shannon_entropy_basics(self):
        self.assertEqual(secret_guard.shannon_entropy(""), 0.0)
        self.assertAlmostEqual(secret_guard.shannon_entropy("aaaa"), 0.0)
        self.assertAlmostEqual(secret_guard.shannon_entropy("abcd"), 2.0)
        self.assertAlmostEqual(secret_guard.shannon_entropy("aabb"), 1.0)


class MaskerTests(unittest.TestCase):
    def test_mask_secret_replaces_matched_segments_with_redacted(self):
        aws = "AKIAFAKE000000000000"
        token = "tok_fake_5f3a9c2e7b1d4a6f8c0e"
        text = (
            "before\n-----BEGIN OPENSSH PRIVATE KEY-----\n"
            "U0FOREJPWF9GQUtFX0tFWV9ET19OT1RfVVNFXw==\n"
            "-----END OPENSSH PRIVATE KEY-----\n"
            "aws={}\ntoken={}\nafter".format(aws, token)
        )
        masked = masker.mask_secret(text)
        self.assertIn(masker.REDACTED, masked)
        self.assertIn("before", masked)
        self.assertIn("after", masked)
        self.assertNotIn("PRIVATE KEY", masked)
        self.assertNotIn(aws, masked)
        self.assertNotIn(token, masked)
        self.assertEqual(secret_guard.scan_secret_content(masked), [])

    def test_mask_secret_redacts_sensitive_fields(self):
        self.assertEqual(
            masker.mask_secret(
                "user=alice password=FakePassw0rd!2024 "
                "token=tok_fake_5f3a9c2e7b1d4a6f8c0e"
            ),
            "user=alice password=[REDACTED] token=[REDACTED]",
        )
        self.assertEqual(
            masker.mask_secret('{"password": "hunter2", "token": "abc123"}'),
            '{"password": "[REDACTED]", "token": "[REDACTED]"}',
        )

    def test_mask_secret_keeps_plain_text(self):
        self.assertEqual(masker.mask_secret("nothing to hide"), "nothing to hide")
        self.assertEqual(masker.mask_secret(""), "")


class AclGuardTests(unittest.TestCase):
    def test_owner_access_is_allowed(self):
        alice = {"id": "alice", "tenant": "tenant-a"}
        resource = {"id": "doc-1", "owner_id": "alice", "tenant": "tenant-a"}
        self.assertTrue(acl_guard.can_access(alice, resource, alice))
        self.assertTrue(acl_guard.can_access("alice", "doc-1", "alice"))

    def test_cross_tenant_access_is_denied(self):
        alice = {"id": "alice", "tenant": "tenant-a"}
        carol = {"id": "carol", "tenant": "tenant-b"}
        resource = {"id": "doc-3", "owner_id": "carol", "tenant": "tenant-b"}
        self.assertFalse(acl_guard.can_access(alice, resource, carol))
        self.assertFalse(acl_guard.can_access(carol, "doc-1", "alice"))

    def test_cross_user_without_shared_tenant_is_denied(self):
        self.assertFalse(acl_guard.can_access("alice", "doc-1", "bob"))
        self.assertFalse(
            acl_guard.can_access(
                {"id": "alice", "tenant": "tenant-a"},
                "doc-1",
                {"id": "alice", "tenant": "tenant-b"},
            )
        )
        self.assertFalse(
            acl_guard.can_access(
                {"id": "alice", "tenant": None},
                "doc-1",
                {"id": "bob", "tenant": None},
            )
        )
        self.assertFalse(acl_guard.can_access(None, "doc-1", None))
        self.assertFalse(acl_guard.can_access("alice", "", "alice"))

    def test_same_tenant_teammate_is_allowed_and_malformed_is_denied(self):
        alice = {"id": "alice", "tenant": "tenant-a"}
        bob = {"id": "bob", "tenant": "tenant-a"}
        resource = {"id": "doc-2", "owner_id": "bob", "tenant": "tenant-a"}
        self.assertTrue(acl_guard.can_access(alice, resource, bob))
        self.assertFalse(
            acl_guard.can_access({"id": "", "tenant": "tenant-a"}, resource, bob)
        )
        self.assertFalse(
            acl_guard.can_access(
                alice, {"owner_id": "bob", "tenant": "tenant-b"}, bob
            )
        )


class DepAuditTests(unittest.TestCase):
    def test_known_vulnerable_versions_trigger_alerts(self):
        text = (
            "requests==2.19.0\n"
            "PyYAML==5.3.1\n"
            "jinja2==2.10\n"
            "urllib3==1.26.4\n"
        )
        findings = dep_audit.audit_requirements(text)
        self.assertEqual(
            {(item.package, item.advisory) for item in findings},
            {
                ("requests", "CVE-2018-18074"),
                ("pyyaml", "CVE-2020-14343"),
                ("jinja2", "CVE-2019-10906"),
                ("urllib3", "CVE-2021-33503"),
            },
        )
        self.assertTrue(all(item.message for item in findings))

    def test_fixed_versions_and_unrelated_packages_pass(self):
        safe = (
            "requests==2.20.0\n"
            "PyYAML==5.4\n"
            "jinja2==2.10.1\n"
            "urllib3==1.26.5\n"
            "flask==2.3.0\n"
        )
        self.assertEqual(dep_audit.audit_requirements(safe), [])
        self.assertEqual(dep_audit.audit_requirements("requests\npyyaml\n"), [])

    def test_parse_requirements_and_range_specifier_audit(self):
        text = (
            "# comment\n"
            "requests>=2.0,<2.20.0  # vulnerable range\n"
            "PyYAML[extra]==5.4; python_version < '3.11'\n"
            "-r other.txt\n"
        )
        parsed = dep_audit.parse_requirements(text)
        self.assertEqual(
            [(item.name, item.specifier) for item in parsed],
            [
                ("requests", ">=2.0,<2.20.0"),
                ("pyyaml", "==5.4"),
            ],
        )
        findings = dep_audit.audit_requirements(text)
        self.assertEqual(
            [(item.package, item.advisory) for item in findings],
            [("requests", "CVE-2018-18074")],
        )
        self.assertTrue(
            dep_audit.specifier_allows_vulnerable("~=2.19.0", "2.20.0")
        )
        self.assertFalse(
            dep_audit.specifier_allows_vulnerable("==2.20.0", "2.20.0")
        )


if __name__ == "__main__":
    unittest.main()
