import hashlib
import json
import logging
from unittest.mock import patch

from mysql_readonly_dba_mcp.audit import AUDIT_LOGGER_NAME, log_query_event


class TestLogQueryEventFields:
    def test_all_required_fields_present(self, caplog):
        with caplog.at_level(logging.INFO, logger=AUDIT_LOGGER_NAME):
            log_query_event(tool="execute_query", sql="SELECT 1", database="mydb")

        assert len(caplog.records) == 1
        event = json.loads(caplog.records[0].message)
        assert "timestamp" in event
        assert event["tool"] == "execute_query"
        assert event["database"] == "mydb"
        assert "query_hash" in event
        assert "user" in event

    def test_query_hash_is_sha256(self, caplog):
        sql = "SELECT * FROM users"
        with caplog.at_level(logging.INFO, logger=AUDIT_LOGGER_NAME):
            log_query_event(tool="execute_query", sql=sql, database="mydb")

        event = json.loads(caplog.records[0].message)
        expected = hashlib.sha256(sql.encode("utf-8")).hexdigest()
        assert event["query_hash"] == expected

    def test_database_none_emits_empty_string(self, caplog):
        with caplog.at_level(logging.INFO, logger=AUDIT_LOGGER_NAME):
            log_query_event(tool="execute_query", sql="SELECT 1", database=None)

        event = json.loads(caplog.records[0].message)
        assert event["database"] == ""


class TestAuditUser:
    def test_user_from_env(self, caplog, monkeypatch):
        monkeypatch.setenv("MYSQL_USER", "alice")
        with caplog.at_level(logging.INFO, logger=AUDIT_LOGGER_NAME):
            log_query_event(tool="execute_query", sql="SELECT 1", database=None)

        event = json.loads(caplog.records[0].message)
        assert event["user"] == "alice"

    def test_user_defaults_to_unknown(self, caplog, monkeypatch):
        monkeypatch.delenv("MYSQL_USER", raising=False)
        with caplog.at_level(logging.INFO, logger=AUDIT_LOGGER_NAME):
            log_query_event(tool="execute_query", sql="SELECT 1", database=None)

        event = json.loads(caplog.records[0].message)
        assert event["user"] == "unknown"


class TestAuditSilentOnFailure:
    def test_logger_exception_does_not_propagate(self):
        with patch.object(logging.Logger, "info", side_effect=RuntimeError("broken")):
            # Must not raise
            log_query_event(tool="execute_query", sql="SELECT 1", database="mydb")
