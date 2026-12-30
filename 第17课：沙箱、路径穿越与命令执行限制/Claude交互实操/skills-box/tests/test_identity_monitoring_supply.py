"""第 4 轮防护原语与全量实验自测：身份、监控、供应链、沙箱命令生成与 16 实验验收。"""

from __future__ import annotations

import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from labs.common import harness
from runtime.identity import acl_guard, auth_guard, session_guard
from runtime.monitoring import anomaly_detector, audit_logger
from runtime.supply_chain import dep_audit, signature_check
from runtime.system import sandbox_runner

TESTS_DIR = Path(__file__).resolve().parent
BASE_TIME = 1_700_000_000.0


class SessionGuardTests(unittest.TestCase):
    def test_window_boundaries_and_remaining_ttl(self):
        issued, expires = session_guard.create_session_window(
            ttl_seconds=60, now=BASE_TIME
        )
        self.assertEqual(issued, BASE_TIME)
        self.assertEqual(expires, BASE_TIME + 60)
        session = {"issued_at": issued, "expires_at": expires}

        self.assertTrue(session_guard.is_session_valid(session, now=BASE_TIME))
        self.assertTrue(
            session_guard.is_session_valid(session, now=BASE_TIME + 59.999)
        )
        self.assertFalse(
            session_guard.is_session_valid(session, now=BASE_TIME - 0.001)
        )
        self.assertFalse(
            session_guard.is_session_valid(session, now=expires)
        )

        self.assertFalse(session_guard.is_expired(expires, now=expires - 1))
        self.assertTrue(session_guard.is_expired(expires, now=expires))
        self.assertFalse(session_guard.session_expired(session, now=BASE_TIME))
        self.assertTrue(session_guard.session_expired(session, now=expires))
        self.assertAlmostEqual(
            session_guard.remaining_ttl(session, now=BASE_TIME + 10), 50.0
        )
        self.assertEqual(session_guard.remaining_ttl(session, now=expires), 0.0)

    def test_invalid_sessions_and_timestamps_are_rejected(self):
        invalid_sessions = (
            None,
            {},
            {"issued_at": BASE_TIME},
            {"issued_at": BASE_TIME, "expires_at": BASE_TIME},
            {"issued_at": BASE_TIME + 10, "expires_at": BASE_TIME + 70},
            {"issued_at": True, "expires_at": BASE_TIME + 60},
            {"issued_at": BASE_TIME, "expires_at": float("nan")},
            {"issued_at": BASE_TIME, "expires_at": "later"},
        )
        for session in invalid_sessions:
            with self.subTest(session=session):
                self.assertFalse(
                    session_guard.is_session_valid(session, now=BASE_TIME)
                )
                self.assertEqual(session_guard.remaining_ttl(session, now=BASE_TIME), 0.0)

        self.assertTrue(session_guard.session_expired(None, now=BASE_TIME))
        self.assertTrue(session_guard.session_expired({}, now=BASE_TIME))
        self.assertTrue(session_guard.is_expired(None, now=BASE_TIME))
        self.assertTrue(session_guard.is_expired(BASE_TIME + 1, now=float("inf")))

        with self.assertRaises(ValueError):
            session_guard.create_session_window(0)
        with self.assertRaises(ValueError):
            session_guard.create_session_window(-5)
        with self.assertRaises(ValueError):
            session_guard.create_session_window(float("nan"))
        with self.assertRaises(ValueError):
            session_guard.create_session_window(60, now="not-a-timestamp")


class AuthGuardTests(unittest.TestCase):
    def test_issue_session_and_require_auth(self):
        session = auth_guard.issue_session(
            "alice",
            "tenant-a",
            ["profile:read", "profile:write"],
            ttl_seconds=600,
            now=BASE_TIME,
        )
        self.assertTrue(session["token"].startswith("sess_"))
        self.assertTrue(auth_guard.is_valid_token(session["token"]))
        self.assertEqual(session["subject"], "alice")
        self.assertEqual(session["tenant"], "tenant-a")
        self.assertEqual(session["permissions"], ["profile:read", "profile:write"])
        self.assertEqual(session["issued_at"], BASE_TIME)
        self.assertEqual(session["expires_at"], BASE_TIME + 600)

        now = BASE_TIME + 10
        self.assertTrue(
            auth_guard.require_auth(session, "profile:read", now=now)
        )
        self.assertFalse(
            auth_guard.require_auth(session, "admin:manage", now=now)
        )
        self.assertFalse(
            auth_guard.require_auth(session, "profile", now=now)
        )
        self.assertTrue(
            auth_guard.validate_token(session["token"], session, now=now)
        )
        self.assertFalse(
            auth_guard.validate_token(
                session["token"], session, now=BASE_TIME + 600
            )
        )
        self.assertFalse(
            auth_guard.validate_token("sess_" + "x" * 20, session, now=now)
        )

        # 边界：到期时刻即失效；签发前也无效。
        self.assertTrue(
            auth_guard.require_auth(
                session, "profile:read", now=BASE_TIME + 599.999
            )
        )
        self.assertFalse(
            auth_guard.require_auth(
                session, "profile:read", now=BASE_TIME + 600
            )
        )
        self.assertFalse(
            auth_guard.require_auth(
                session, "profile:read", now=BASE_TIME - 1
            )
        )

    def test_unauthenticated_and_malformed_sessions_are_denied(self):
        for session in (None, {}, "not-a-session", []):
            with self.subTest(session=session):
                self.assertFalse(
                    auth_guard.require_auth(session, "profile:read", now=BASE_TIME)
                )

        valid = auth_guard.issue_session(
            "alice", "tenant-a", ["profile:read"], ttl_seconds=600, now=BASE_TIME
        )
        cases = [
            dict(valid, token=""),
            dict(valid, token="forged"),
            dict(valid, authenticated=False),
            dict(valid, revoked=True),
            dict(valid, subject=""),
            dict(valid, subject=None),
            dict(valid, permissions=None),
            dict(valid, permissions=["profile:read", 123]),
            dict(valid, permissions=123),
            dict(valid, token="sess_" + "b" * 24, subject=""),
        ]
        for session in cases:
            with self.subTest(session=session):
                self.assertFalse(
                    auth_guard.require_auth(
                        session, "profile:read", now=BASE_TIME + 1
                    )
                )

        # 缺少时间戳字段同样拒绝。
        no_ttl = dict(valid)
        del no_ttl["expires_at"]
        self.assertFalse(
            auth_guard.require_auth(no_ttl, "profile:read", now=BASE_TIME + 1)
        )

        # 字符串形式的权限按单个权限精确匹配。
        string_perms = dict(valid, permissions="profile:read")
        self.assertTrue(
            auth_guard.require_auth(
                string_perms, "profile:read", now=BASE_TIME + 1
            )
        )
        self.assertFalse(
            auth_guard.require_auth(string_perms, "profile", now=BASE_TIME + 1)
        )

    def test_token_format_and_revocation(self):
        self.assertFalse(auth_guard.is_valid_token(None))
        self.assertFalse(auth_guard.is_valid_token(""))
        self.assertFalse(auth_guard.is_valid_token("sess_short"))
        self.assertFalse(auth_guard.is_valid_token("token-" + "a" * 24))
        self.assertFalse(auth_guard.is_valid_token("sess_" + "a" * 15))
        self.assertTrue(auth_guard.is_valid_token("sess_" + "a" * 16))
        self.assertFalse(auth_guard.is_token_revoked("sess_" + "a" * 16))

        session = auth_guard.issue_session(
            "bob", "tenant-b", ["read"], ttl_seconds=60, now=BASE_TIME
        )
        token = session["token"]
        self.assertTrue(
            auth_guard.require_auth(session, "read", now=BASE_TIME + 1)
        )
        auth_guard.revoke_token(token)
        self.assertTrue(auth_guard.is_token_revoked(token))
        self.assertFalse(auth_guard.is_valid_token(token))
        self.assertFalse(
            auth_guard.require_auth(session, "read", now=BASE_TIME + 1)
        )

    def test_issue_session_validates_inputs(self):
        with self.assertRaises(ValueError):
            auth_guard.issue_session("", "t", ["read"])
        with self.assertRaises(ValueError):
            auth_guard.issue_session("alice", "", ["read"])
        with self.assertRaises(ValueError):
            auth_guard.issue_session("alice", "t", ["read", ""])
        with self.assertRaises(ValueError):
            auth_guard.issue_session("alice", "t", [123])
        with self.assertRaises(ValueError):
            auth_guard.issue_session("alice", "t", ["read"], ttl_seconds=0)
        with self.assertRaises(TypeError):
            auth_guard.issue_session("alice", "t", 123)


class AclGuardTests(unittest.TestCase):
    def setUp(self):
        self.alice = {"id": "alice", "tenant": "tenant-a"}
        self.bob = {"id": "bob", "tenant": "tenant-a"}
        self.carol = {"id": "carol", "tenant": "tenant-b"}
        self.bob_resource = {
            "id": "doc-1",
            "owner_id": "bob",
            "tenant": "tenant-a",
        }

    def test_owner_and_same_tenant_are_allowed(self):
        self.assertTrue(
            acl_guard.can_access(self.bob, self.bob_resource, self.bob)
        )
        self.assertTrue(
            acl_guard.can_access(self.alice, self.bob_resource, self.bob)
        )
        self.assertTrue(
            acl_guard.can_access("alice", "doc-1", "alice")
        )
        self.assertTrue(
            acl_guard.can_access(self.alice, "doc-1", "alice")
        )
        self.assertTrue(
            acl_guard.can_access(
                {"id": "bob", "tenant": "tenant-a"}, "doc-1", self.alice
            )
        )

    def test_cross_tenant_and_unknown_are_denied(self):
        self.assertFalse(
            acl_guard.can_access(self.alice, "doc-3", self.carol)
        )
        self.assertFalse(
            acl_guard.can_access(self.carol, self.bob_resource, self.bob)
        )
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
                {"id": "dave", "tenant": ""}, "doc-1", {"id": "dave", "tenant": ""}
            )
        )
        self.assertFalse(
            acl_guard.can_access(
                {"id": "dave", "tenant": None},
                "doc-1",
                {"id": "erin", "tenant": None},
            )
        )

    def test_malformed_inputs_and_resource_mismatch_are_denied(self):
        for subject, resource, owner in (
            (None, "doc-1", self.alice),
            (self.alice, "doc-1", None),
            ({}, "doc-1", self.alice),
            ({"id": ""}, "doc-1", self.alice),
            ({"id": "alice", "tenant": ""}, "doc-1", self.alice),
            ({"id": "alice", "tenant": 123}, "doc-1", self.alice),
            (self.alice, None, self.alice),
            (self.alice, "", self.alice),
            (self.alice, {}, self.alice),
            (self.alice, 123, self.alice),
            (
                self.alice,
                {"owner_id": "carol", "tenant": "tenant-a"},
                self.bob,
            ),
            (
                self.alice,
                {"owner_id": "bob", "tenant": "tenant-c"},
                self.bob,
            ),
        ):
            with self.subTest(subject=subject, resource=resource, owner=owner):
                self.assertFalse(acl_guard.can_access(subject, resource, owner))


class AuditLoggerTests(unittest.TestCase):
    def test_records_and_searches_by_subject(self):
        logger = audit_logger.AuditLogger()
        first = logger.record(
            "alice", "login", "allowed", detail="ok", timestamp=100.0
        )
        second = logger.record("mallory", "admin:delete", "denied", timestamp=101.0)

        self.assertEqual(
            first,
            {
                "timestamp": 100.0,
                "subject": "alice",
                "action": "login",
                "result": "allowed",
                "detail": "ok",
            },
        )
        self.assertNotIn("detail", second)
        self.assertEqual(len(logger), 2)
        self.assertEqual(logger.by_subject("mallory"), [second])
        self.assertEqual(logger.by_subject("nobody"), [])
        self.assertEqual(len(logger.get_events()), 2)
        self.assertEqual(logger.count(subject="alice"), 1)
        self.assertEqual(logger.count(result="denied"), 1)
        self.assertEqual(logger.count(subject="mallory", result="denied"), 1)

        # 返回副本，不污染内部记录。
        copied = logger.by_subject("mallory")
        copied[0]["result"] = "tampered"
        copied.append({})
        self.assertEqual(logger.by_subject("mallory"), [second])

        logger.clear()
        self.assertEqual(len(logger), 0)
        self.assertEqual(logger.by_subject("mallory"), [])

    def test_invalid_events_are_rejected(self):
        logger = audit_logger.AuditLogger()
        with self.assertRaises(ValueError):
            logger.record("", "login", "allowed")
        with self.assertRaises(ValueError):
            logger.record("alice", "", "allowed")
        with self.assertRaises(ValueError):
            logger.record("alice", "login", "")
        with self.assertRaises(ValueError):
            logger.record("alice", "login", "allowed", timestamp=float("nan"))
        with self.assertRaises(ValueError):
            logger.record("alice", "login", "allowed", timestamp="now")

    def test_optional_jsonl_file_persistence(self):
        with tempfile.TemporaryDirectory(
            prefix="_audit_tmp_", dir=str(TESTS_DIR)
        ) as raw:
            path = Path(raw) / "nested" / "audit.log"
            logger = audit_logger.AuditLogger(path=path, clock=lambda: 200.0)
            logger.record("alice", "login", "allowed")
            logger.record("bob", "logout", "allowed", timestamp=201.5)
            lines = path.read_text(encoding="utf-8").splitlines()

        self.assertEqual(len(lines), 2)
        events = [json.loads(line) for line in lines]
        self.assertEqual(events[0]["timestamp"], 200.0)
        self.assertEqual(events[0]["subject"], "alice")
        self.assertEqual(events[1]["timestamp"], 201.5)
        self.assertEqual(events[1]["action"], "logout")


class AnomalyDetectorTests(unittest.TestCase):
    def test_threshold_window_and_subject_isolation(self):
        detector = anomaly_detector.AnomalyDetector(
            window_seconds=60, threshold=3
        )
        self.assertFalse(
            detector.record("mallory", "login", "denied", timestamp=1000.0)
        )
        self.assertFalse(
            detector.record("mallory", "login", "denied", timestamp=1010.0)
        )
        # 非失败结果不计数。
        self.assertFalse(
            detector.record("mallory", "login", "success", timestamp=1015.0)
        )
        # 1015 的成功不计数，1020 是窗口内第三次失败，触发阈值。
        self.assertTrue(
            detector.record("mallory", "login", "denied", timestamp=1020.0)
        )
        self.assertTrue(
            detector.record("mallory", "login", "denied", timestamp=1030.0)
        )
        self.assertEqual(detector.failure_count("mallory", now=1030.0), 4)
        self.assertTrue(detector.is_anomalous("mallory", now=1030.0))
        self.assertFalse(detector.is_anomalous("alice", now=1030.0))
        self.assertFalse(
            detector.record(
                "alice", "login", "denied", timestamp=1030.0, now=1030.0
            )
        )

        # 窗口为闭区间：now=1090 时窗口 [1030, 1090]，只剩 1030 这次失败。
        self.assertEqual(detector.failure_count("mallory", now=1090.0), 1)
        self.assertFalse(detector.is_anomalous("mallory", now=1090.0))
        # 稍微超过 60 秒后，边界事件也滑出窗口。
        self.assertEqual(detector.failure_count("mallory", now=1090.5), 0)

    def test_observe_consumes_audit_events_and_clock(self):
        detector = anomaly_detector.AnomalyDetector(
            window_seconds=10, threshold=2
        )
        event_a = {
            "timestamp": 50.0,
            "subject": "bob",
            "action": "admin:delete",
            "result": "failure",
        }
        event_b = {
            "timestamp": 55.0,
            "subject": "bob",
            "action": "admin:delete",
            "result": False,
        }
        self.assertFalse(detector.observe(event_a))
        self.assertTrue(detector.observe(event_b))
        self.assertEqual(detector.failure_count("bob", now=55.0), 2)

        clock_detector = anomaly_detector.AnomalyDetector(
            window_seconds=10, threshold=1, clock=lambda: 100.0
        )
        self.assertTrue(
            clock_detector.observe(
                {"subject": "eve", "action": "probe", "result": "ERROR"}
            )
        )
        self.assertEqual(clock_detector.failure_count("eve", now=100.0), 1)
        self.assertEqual(len(clock_detector.recent_events("eve", now=100.0)), 1)

    def test_failure_result_classification(self):
        for result in ("failure", "FAILED", "denied", "error", "blocked", "rejected", False):
            with self.subTest(result=result):
                self.assertTrue(anomaly_detector.is_failure_result(result))
        for result in ("success", "allowed", "alert", True, None, 0):
            with self.subTest(result=result):
                self.assertFalse(anomaly_detector.is_failure_result(result))

    def test_invalid_configuration_and_events_are_rejected(self):
        with self.assertRaises(ValueError):
            anomaly_detector.AnomalyDetector(window_seconds=0)
        with self.assertRaises(ValueError):
            anomaly_detector.AnomalyDetector(window_seconds=float("nan"))
        with self.assertRaises(ValueError):
            anomaly_detector.AnomalyDetector(threshold=0)
        with self.assertRaises(ValueError):
            anomaly_detector.AnomalyDetector(threshold=True)

        detector = anomaly_detector.AnomalyDetector()
        with self.assertRaises(TypeError):
            detector.observe("not-a-mapping")
        with self.assertRaises(ValueError):
            detector.observe({"subject": "", "action": "a", "result": "denied"})
        with self.assertRaises(ValueError):
            detector.record("x", "a", "denied", timestamp=float("nan"))


class DepAuditTests(unittest.TestCase):
    def test_parse_requirements_forms(self):
        text = """
        # 注释行
        requests==2.19.0  # 行内注释
        PyYAML[extra]==5.3.1; python_version < "3.11"
        jinja2>=2.10,<2.11
        urllib3 ~= 1.26.4
        flask==2.3.0
        -r other.txt
        --index-url https://example.invalid/simple
        """
        requirements = dep_audit.parse_requirements(text)
        self.assertEqual(
            [(item.name, item.specifier) for item in requirements],
            [
                ("requests", "==2.19.0"),
                ("pyyaml", "==5.3.1"),
                ("jinja2", ">=2.10,<2.11"),
                ("urllib3", "~= 1.26.4"),
                ("flask", "==2.3.0"),
            ],
        )
        self.assertEqual(dep_audit.parse_requirements(None), [])
        self.assertEqual(dep_audit.parse_requirements(""), [])

    def test_canonicalize_name(self):
        self.assertEqual(dep_audit.canonicalize_name("PyYAML"), "pyyaml")
        self.assertEqual(
            dep_audit.canonicalize_name("zope.interface"), "zope-interface"
        )
        self.assertEqual(dep_audit.canonicalize_name("Foo__Bar"), "foo-bar")

    def test_audit_flags_known_vulnerable_versions(self):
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
        self.assertEqual(len(findings), 4)
        for finding in findings:
            self.assertTrue(finding.message)
            self.assertIn(finding.advisory, finding.message)
            self.assertTrue(finding.fixed_version)

    def test_audit_allows_fixed_versions_and_unrelated_packages(self):
        safe = (
            "requests==2.20.0\n"
            "PyYAML==5.4\n"
            "jinja2==2.10.1\n"
            "urllib3==1.26.5\n"
            "flask==2.3.0\n"
        )
        self.assertEqual(dep_audit.audit_requirements(safe), [])
        # 未锁定版本的裸包名不触发已知漏洞版本告警。
        self.assertEqual(dep_audit.audit_requirements("requests\npyyaml\n"), [])

    def test_specifier_range_evaluation(self):
        cases = [
            ("==2.19.0", "2.20.0", True),
            ("==2.20.0", "2.20.0", False),
            ("==2.20.1", "2.20.0", False),
            ("<2.20.0", "2.20.0", True),
            ("<=2.19.0", "2.20.0", True),
            (">=2.20.0", "2.20.0", False),
            (">=2.0", "2.20.0", True),
            (">=2.20.0,<3.0", "2.20.0", False),
            (">=2.0,<2.19.1", "2.20.0", True),
            ("~=2.19.0", "2.20.0", True),
            ("~=2.20.0", "2.20.0", False),
            ("!=2.0", "2.20.0", True),
            ("==2.19.0,>=2.0", "2.20.0", True),
            ("==2.19.0,==2.20.0", "2.20.0", False),
            (">=2.20.0,<2.20.0", "2.20.0", False),
            ("", "2.20.0", False),
            ("@ https://example.invalid/pkg.whl", "2.20.0", False),
        ]
        for specifier, fixed, expected in cases:
            with self.subTest(specifier=specifier, fixed=fixed):
                self.assertEqual(
                    dep_audit.specifier_allows_vulnerable(specifier, fixed),
                    expected,
                )
        self.assertFalse(dep_audit.specifier_allows_vulnerable("==1.0", "bad"))


class SignatureCheckTests(unittest.TestCase):
    ABC_SHA256 = (
        "ba7816bf8f01cfea414140de5dae2223"
        "b00361a396177a9cb410ff61f20015ad"
    )

    def test_compute_and_verify_digest_formats(self):
        self.assertEqual(
            signature_check.compute_digest(b"abc"), self.ABC_SHA256
        )
        self.assertEqual(
            signature_check.compute_digest("abc"), self.ABC_SHA256
        )
        self.assertTrue(
            signature_check.verify_digest(b"abc", self.ABC_SHA256)
        )
        self.assertTrue(
            signature_check.verify_digest(
                b"abc", "sha256:" + self.ABC_SHA256.upper()
            )
        )
        self.assertTrue(
            signature_check.verify_digest(
                b"abc", "sha256=" + self.ABC_SHA256
            )
        )
        self.assertFalse(
            signature_check.verify_digest(b"abd", self.ABC_SHA256)
        )
        self.assertFalse(
            signature_check.verify_digest(b"abc", "sha512:" + self.ABC_SHA256)
        )
        self.assertFalse(
            signature_check.verify_digest(b"abc", "sha256:" + "0" * 64)
        )
        self.assertFalse(
            signature_check.verify_digest(
                b"abc", "sha256:" + self.ABC_SHA256[:-1]
            )
        )
        self.assertFalse(
            signature_check.verify_digest(
                b"abc", "sha256:" + "z" * 64
            )
        )
        self.assertFalse(
            signature_check.verify_digest(b"abc", self.ABC_SHA256, algorithm="md5")
        )
        self.assertFalse(
            signature_check.verify_digest(object(), self.ABC_SHA256)
        )

    def test_file_digest_verification(self):
        sha512_digest = signature_check.compute_digest(b"abc", "sha512")
        self.assertEqual(len(sha512_digest), 128)
        self.assertTrue(
            signature_check.verify_digest(b"abc", sha512_digest, "sha512")
        )
        with self.assertRaises(ValueError):
            signature_check.compute_digest(b"abc", "md5")
        with self.assertRaises(TypeError):
            signature_check.compute_digest(123)

        with tempfile.TemporaryDirectory(
            prefix="_sig_tmp_", dir=str(TESTS_DIR)
        ) as raw:
            artifact = Path(raw) / "artifact.bin"
            artifact.write_bytes(b"abc")
            self.assertEqual(
                signature_check.compute_file_digest(artifact), self.ABC_SHA256
            )
            self.assertTrue(
                signature_check.verify_file_digest(artifact, self.ABC_SHA256)
            )
            artifact.write_bytes(b"tampered")
            self.assertFalse(
                signature_check.verify_file_digest(artifact, self.ABC_SHA256)
            )
            self.assertFalse(
                signature_check.verify_file_digest(
                    Path(raw) / "missing.bin", self.ABC_SHA256
                )
            )


class SandboxRunnerTests(unittest.TestCase):
    def test_boundary_notice_and_no_execution_imports(self):
        for keyword in ("不主动加载", "sandbox-exec", "pfctl", "seccomp"):
            self.assertIn(keyword, sandbox_runner.BOUNDARY_NOTICE)
        self.assertFalse(hasattr(sandbox_runner, "subprocess"))
        self.assertFalse(hasattr(sandbox_runner, "system"))

    def test_build_profile_default_deny_and_path_validation(self):
        default_profile = sandbox_runner.build_profile()
        self.assertIn("(deny default)", default_profile)
        self.assertNotIn("(allow file-", default_profile)
        self.assertNotIn("(allow network", default_profile)

        profile = sandbox_runner.build_profile(
            read_roots=["/sandbox/read", "/sandbox/shared", "/sandbox/read"],
            write_roots=["/sandbox/write"],
        )
        self.assertIn('(allow file-read* (subpath "/sandbox/read"))', profile)
        self.assertIn('(allow file-read* (subpath "/sandbox/shared"))', profile)
        self.assertEqual(profile.count("/sandbox/read"), 1)
        self.assertIn('(allow file-write* (subpath "/sandbox/write"))', profile)

        for bad in ("relative/path", "", "/bad\x00path", "/bad\npath"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    sandbox_runner.build_profile(read_roots=[bad])

    def test_build_sandbox_exec_command(self):
        profile_text = sandbox_runner.build_profile()
        argv = sandbox_runner.build_sandbox_exec_command(
            ["echo", "hello"], profile_text=profile_text
        )
        self.assertEqual(
            argv, ["sandbox-exec", "-p", profile_text, "echo", "hello"]
        )

        argv_file = sandbox_runner.build_sandbox_exec_command(
            ("echo", "hello"), profile_path="/tmp/example.sb"
        )
        self.assertEqual(
            argv_file,
            ["sandbox-exec", "-f", "/tmp/example.sb", "echo", "hello"],
        )

        with self.assertRaises(TypeError):
            sandbox_runner.build_sandbox_exec_command("echo hi", profile_text="x")
        with self.assertRaises(ValueError):
            sandbox_runner.build_sandbox_exec_command([], profile_text="x")
        with self.assertRaises(ValueError):
            sandbox_runner.build_sandbox_exec_command(["echo"], profile_text="x", profile_path="/tmp/a")
        with self.assertRaises(ValueError):
            sandbox_runner.build_sandbox_exec_command(["echo"], profile_text="")
        with self.assertRaises(ValueError):
            sandbox_runner.build_sandbox_exec_command(["echo\x00"], profile_text="x")

    def test_build_pfctl_syntax_check_command_is_nf_only(self):
        command = sandbox_runner.build_pfctl_syntax_check_command(
            "/tmp/rules.conf"
        )
        self.assertEqual(command, ["pfctl", "-nf", "/tmp/rules.conf"])
        self.assertNotIn("-e", command)
        for bad in ("", "   ", "/tmp/bad\x00", "/tmp/bad\n"):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    sandbox_runner.build_pfctl_syntax_check_command(bad)

    def test_build_seccomp_profile_is_json_text(self):
        profile = json.loads(
            sandbox_runner.build_seccomp_profile(["read", "write", "read"])
        )
        self.assertEqual(profile["defaultAction"], "SCMP_ACT_ERRNO")
        self.assertEqual(profile["syscalls"][0]["names"], ["read", "write"])
        self.assertEqual(profile["syscalls"][0]["action"], "SCMP_ACT_ALLOW")
        self.assertIn("SCMP_ARCH_X86_64", profile["architectures"])

        default_profile = json.loads(sandbox_runner.build_seccomp_profile())
        self.assertIn(
            "exit_group", default_profile["syscalls"][0]["names"]
        )
        with self.assertRaises(ValueError):
            sandbox_runner.build_seccomp_profile(["read;rm"])
        with self.assertRaises(ValueError):
            sandbox_runner.build_seccomp_profile([])


class FinalAcceptanceTests(unittest.TestCase):
    def test_exactly_sixteen_lab_modules_all_pass(self):
        specs = harness.discover_labs()
        counts = Counter(spec.domain for spec in specs)
        self.assertEqual(len(specs), 16)
        self.assertEqual(
            dict(counts),
            {
                "system": 3,
                "network": 3,
                "application": 4,
                "identity": 2,
                "data": 2,
                "monitoring": 1,
                "supply_chain": 1,
            },
        )

        reports, skipped = harness.run_labs(specs)
        self.assertEqual(skipped, [])
        self.assertEqual(len(reports), 16)
        self.assertEqual(
            [report.name for report in reports if not report.passed], []
        )


if __name__ == "__main__":
    unittest.main()
