"""应用层补充 guard 单元测试：deser_guard、sql_guard、upload_guard。"""

from __future__ import annotations

import unittest

from runtime.application import deser_guard, sql_guard, upload_guard


PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
JPG_MAGIC = b"\xff\xd8\xff"
PDF_MAGIC = b"%PDF"


class DeserGuardTests(unittest.TestCase):
    def test_safe_load_accepts_normal_json(self):
        decision = deser_guard.safe_load(
            '{"user": "alice", "roles": ["reader"], "active": true}', "json"
        )
        self.assertTrue(decision.allowed)
        self.assertEqual(decision.reason, "")
        self.assertEqual(
            decision.value,
            {"user": "alice", "roles": ["reader"], "active": True},
        )

        bytes_decision = deser_guard.safe_load(b'{"ok": true}', " JSON ")
        self.assertTrue(bytes_decision.allowed)
        self.assertEqual(bytes_decision.value, {"ok": True})

        list_decision = deser_guard.safe_load("[1, 2, 3]", "json")
        self.assertTrue(list_decision.allowed)
        self.assertEqual(list_decision.value, [1, 2, 3])

    def test_safe_load_rejects_unsafe_formats(self):
        for fmt in ("pickle", "yaml", "marshal", "shelve", "Pickle", " YAML "):
            with self.subTest(fmt=fmt):
                decision = deser_guard.safe_load('{"ok": true}', fmt)
                self.assertFalse(decision.allowed)
                self.assertIsNone(decision.value)
                self.assertIn("禁止", decision.reason)

    def test_safe_load_rejects_unknown_and_invalid_formats(self):
        for fmt in ("toml", "xml", "", None, 123):
            with self.subTest(fmt=fmt):
                decision = deser_guard.safe_load('{"ok": true}', fmt)
                self.assertFalse(decision.allowed)
                self.assertIsNone(decision.value)
                self.assertTrue(decision.reason)

    def test_safe_load_detects_dangerous_features(self):
        payloads = (
            '{"x": "__import__(\'os\').system(\'id\')"}',
            '{"cmd": "os.system(\\"id\\")"}',
            '{"fn": "eval(1+1)"}',
            '{"fn": "exec(1)"}',
            '{"m": "subprocess.Popen"}',
            '{"r": "__reduce__"}',
            '{"b": "__builtins__"}',
            '{"s": "__subclasses__"}',
            '{"f": "open(\\"/etc/passwd\\")"}',
        )
        for payload in payloads:
            with self.subTest(payload=payload):
                decision = deser_guard.safe_load(payload, "json")
                self.assertFalse(decision.allowed)
                self.assertIsNone(decision.value)
                self.assertIn("危险", decision.reason)

    def test_safe_load_word_boundaries_do_not_flag_ordinary_words(self):
        decision = deser_guard.safe_load(
            '{"word": "medieval", "role": "executive", "note": "evaluate"}',
            "json",
        )
        self.assertTrue(decision.allowed)
        self.assertEqual(
            decision.value,
            {"word": "medieval", "role": "executive", "note": "evaluate"},
        )

    def test_safe_load_handles_invalid_json_and_bad_input(self):
        malformed = deser_guard.safe_load('{"a":', "json")
        self.assertFalse(malformed.allowed)
        self.assertIn("JSON 解析失败", malformed.reason)

        empty = deser_guard.safe_load("", "json")
        self.assertFalse(empty.allowed)
        self.assertIn("JSON 解析失败", empty.reason)

        bad_utf8 = deser_guard.safe_load(b"\xff\xfe", "json")
        self.assertFalse(bad_utf8.allowed)
        self.assertIn("UTF-8", bad_utf8.reason)

        for data in (None, 123, [], object()):
            with self.subTest(data=data):
                decision = deser_guard.safe_load(data, "json")
                self.assertFalse(decision.allowed)
                self.assertTrue(decision.reason)


class SqlGuardTests(unittest.TestCase):
    def test_accepts_benign_values(self):
        for value in (
            "alice",
            "alice@example.test",
            "hello world",
            "user_123",
            "",
            "order",
            "android",
            "dropbox",
        ):
            with self.subTest(value=value):
                decision = sql_guard.detect_sql_injection(value)
                self.assertTrue(decision.allowed)
                self.assertEqual(decision.reason, "")

    def test_detects_comment_tokens(self):
        for payload, token in (
            ("admin' --", "--"),
            ("admin'#", "#"),
            ("1 /* comment */", "/*"),
            ("x */ OR 1=1", "*/"),
        ):
            with self.subTest(payload=payload):
                decision = sql_guard.detect_sql_injection(payload)
                self.assertFalse(decision.allowed)
                self.assertIn("注释", decision.reason)
                self.assertIn(token, decision.reason)

    def test_detects_tautology_conditions(self):
        for payload in ("'1'='1'", "x' AND '1'='1", "1=1", "1 = 1"):
            with self.subTest(payload=payload):
                decision = sql_guard.detect_sql_injection(payload)
                self.assertFalse(decision.allowed)
                self.assertIn("恒真", decision.reason)

    def test_detects_stacked_queries(self):
        for payload in (
            "1; DROP TABLE users",
            "1;select * from users",
            "foo;bar",
        ):
            with self.subTest(payload=payload):
                decision = sql_guard.detect_sql_injection(payload)
                self.assertFalse(decision.allowed)
                self.assertIn("堆叠", decision.reason)

    def test_detects_dangerous_keywords_case_insensitively(self):
        cases = (
            ("' UNION SELECT password FROM users", "UNION"),
            ("select * from users", "SELECT"),
            ("insert into logs values (1)", "INSERT"),
            ("update users set role = 'x'", "UPDATE"),
            ("delete from users", "DELETE"),
            ("drop table users", "DROP"),
            ("alter table users", "ALTER"),
            ("truncate table users", "TRUNCATE"),
            ("id = 1 OR id = 2", "OR"),
            ("id = 1 AND active = 1", "AND"),
            ("where id = 1", "WHERE"),
            ("from users", "FROM"),
            ("EXEC sp_who", "EXEC"),
            ("EXECUTE sp_who", "EXECUTE"),
            ("information_schema.tables", "INFORMATION_SCHEMA"),
        )
        for payload, keyword in cases:
            with self.subTest(payload=payload):
                decision = sql_guard.detect_sql_injection(payload)
                self.assertFalse(decision.allowed)
                self.assertIn(keyword, decision.reason)

    def test_normalize_lowercases_and_collapses_whitespace(self):
        self.assertEqual(
            sql_guard._normalize("  SELECT\t *\n FROM   Users  "),
            "select * from users",
        )
        self.assertEqual(sql_guard._normalize(""), "")
        self.assertEqual(sql_guard._normalize(None), "")

    def test_non_string_input_is_rejected(self):
        for value in (None, 123, [], {}, object()):
            with self.subTest(value=value):
                decision = sql_guard.detect_sql_injection(value)
                self.assertFalse(decision.allowed)
                self.assertIn("不是字符串", decision.reason)

    def test_parametrize_query_keeps_sql_and_params_separate(self):
        sql = "SELECT * FROM users WHERE name = ? AND role = ?"
        query, params = sql_guard.parametrize_query(sql, ["alice", "admin"])
        self.assertEqual(query, sql)
        self.assertEqual(params, ("alice", "admin"))

        payload = "alice' OR '1'='1"
        query2, params2 = sql_guard.parametrize_query(
            "SELECT * FROM users WHERE name = ?", [payload]
        )
        self.assertEqual(query2, "SELECT * FROM users WHERE name = ?")
        self.assertNotIn(payload, query2)
        self.assertEqual(params2, (payload,))

        with self.assertRaises(ValueError):
            sql_guard.parametrize_query("SELECT * FROM users WHERE id = ?", [])
        with self.assertRaises(TypeError):
            sql_guard.parametrize_query("SELECT * FROM users WHERE id = ?", "1")
        with self.assertRaises(ValueError):
            sql_guard.parametrize_query("", [])


class UploadGuardTests(unittest.TestCase):
    def test_sanitize_filename_strips_directories_and_dangerous_chars(self):
        self.assertEqual(upload_guard.sanitize_filename("../../etc/passwd"), "passwd")
        self.assertEqual(
            upload_guard.sanitize_filename("..\\..\\windows\\photo.jpg"),
            "photo.jpg",
        )
        self.assertEqual(
            upload_guard.sanitize_filename("my file(1).png"), "my_file_1_.png"
        )
        self.assertEqual(
            upload_guard.sanitize_filename("/abs/path/evil;rm.sh"), "evil_rm.sh"
        )
        self.assertEqual(upload_guard.sanitize_filename(".env"), "env")
        self.assertEqual(
            upload_guard.sanitize_filename("....//....//x.txt"), "x.txt"
        )
        self.assertEqual(upload_guard.sanitize_filename("a..b.jpg"), "a.b.jpg")

        for bad in ("", "..", "...", "/", "\\", "///", None, 123):
            with self.subTest(bad=bad):
                self.assertEqual(upload_guard.sanitize_filename(bad), "")

    def test_sanitize_filename_output_only_safe_charset(self):
        sanitized = upload_guard.sanitize_filename(
            "  space;$(id)<script>.PNG  "
        )
        self.assertTrue(sanitized)
        self.assertRegex(sanitized, r"^[A-Za-z0-9._-]+$")
        for char in ("/", "\\", ";", "$", "(", ")", "<", ">", " "):
            self.assertNotIn(char, sanitized)

    def test_sniff_mime_accepts_valid_magic_bytes(self):
        self.assertTrue(upload_guard.sniff_mime(PNG_MAGIC + b"rest", ".png"))
        self.assertTrue(upload_guard.sniff_mime(PNG_MAGIC, ".PNG"))
        self.assertTrue(upload_guard.sniff_mime(PNG_MAGIC, "png"))
        self.assertTrue(
            upload_guard.sniff_mime(JPG_MAGIC + b"\xe0rest", ".jpg")
        )
        self.assertTrue(upload_guard.sniff_mime(b"GIF87arest", ".gif"))
        self.assertTrue(upload_guard.sniff_mime(b"GIF89arest", ".gif"))
        self.assertTrue(upload_guard.sniff_mime(PDF_MAGIC + b"-1.7", ".pdf"))
        self.assertTrue(upload_guard.sniff_mime(b"hello text", ".txt"))
        self.assertTrue(upload_guard.sniff_mime(b"", ".txt"))
        self.assertTrue(upload_guard.sniff_mime("hello text", ".txt"))

    def test_sniff_mime_rejects_wrong_magic_and_disallowed_ext(self):
        cases = (
            (PNG_MAGIC, ".jpg"),
            (b"not png", ".png"),
            (b"GIF88a", ".gif"),
            (b"PDF", ".pdf"),
            (b"", ".png"),
            (b"payload", ".exe"),
            (b"payload", ".php"),
            (b"<svg/>", ".svg"),
            (PNG_MAGIC, ""),
            (None, ".png"),
            (123, ".txt"),
        )
        for content, ext in cases:
            with self.subTest(content=content, ext=ext):
                self.assertFalse(upload_guard.sniff_mime(content, ext))

    def test_validate_upload_accepts_valid_files(self):
        decision = upload_guard.validate_upload(
            "photo.jpg", JPG_MAGIC + b"\xe0rest"
        )
        self.assertTrue(decision.allowed)
        self.assertEqual(decision.reason, "")
        self.assertEqual(decision.safe_name, "photo.jpg")

        decision = upload_guard.validate_upload("../../docs/note.txt", b"hello")
        self.assertTrue(decision.allowed)
        self.assertEqual(decision.safe_name, "note.txt")

        decision = upload_guard.validate_upload(
            "C:\\temp\\report.pdf", PDF_MAGIC + b"-1.4 rest"
        )
        self.assertTrue(decision.allowed)
        self.assertEqual(decision.safe_name, "report.pdf")

        decision = upload_guard.validate_upload(
            "my file.PNG", PNG_MAGIC + b"data"
        )
        self.assertTrue(decision.allowed)
        self.assertEqual(decision.safe_name, "my_file.PNG")

    def test_validate_upload_rejects_bad_names_extensions_and_magic(self):
        for filename in ("", "..", "...", "/"):
            with self.subTest(filename=filename):
                decision = upload_guard.validate_upload(filename, b"data")
                self.assertFalse(decision.allowed)
                self.assertTrue(decision.reason)
                self.assertEqual(decision.safe_name, "")

        decision = upload_guard.validate_upload("shell.php", PDF_MAGIC)
        self.assertFalse(decision.allowed)
        self.assertIn("扩展名", decision.reason)
        self.assertEqual(decision.safe_name, "shell.php")

        decision = upload_guard.validate_upload("../escape.jpg", PNG_MAGIC)
        self.assertFalse(decision.allowed)
        self.assertIn("魔数", decision.reason)
        self.assertEqual(decision.safe_name, "escape.jpg")

        decision = upload_guard.validate_upload("fake.png", b"<script>")
        self.assertFalse(decision.allowed)
        self.assertIn("魔数", decision.reason)

        decision = upload_guard.validate_upload("README", b"hello")
        self.assertFalse(decision.allowed)
        self.assertIn("扩展名", decision.reason)

    def test_validate_upload_handles_non_ascii_name_safely(self):
        decision = upload_guard.validate_upload("测试图片.png", PNG_MAGIC)
        self.assertTrue(decision.allowed)
        self.assertRegex(decision.safe_name, r"^[A-Za-z0-9._-]+$")
        self.assertTrue(decision.safe_name.endswith(".png"))

    def test_allowed_table_has_required_magics(self):
        self.assertEqual(
            set(upload_guard._ALLOWED),
            {".jpg", ".png", ".gif", ".pdf", ".txt"},
        )
        self.assertEqual(upload_guard._ALLOWED[".jpg"], b"\xff\xd8\xff")
        self.assertEqual(upload_guard._ALLOWED[".png"], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(
            tuple(upload_guard._ALLOWED[".gif"]), (b"GIF87a", b"GIF89a")
        )
        self.assertEqual(upload_guard._ALLOWED[".pdf"], b"%PDF")
        self.assertIsNone(upload_guard._ALLOWED[".txt"])


if __name__ == "__main__":
    unittest.main()
