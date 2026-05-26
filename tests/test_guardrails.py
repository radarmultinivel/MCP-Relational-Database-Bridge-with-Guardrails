# Desenvolvido por L. A. Leandro Sao Jose dos Campos- SP - 26/05/2026

import pytest
from src.guardrails.ast_validator import validate_and_sanitize_sql


class TestGuardrailsValidator:
    def test_select_with_limit_passes(self):
        sql = "SELECT id, name FROM users LIMIT 10;"
        result = validate_and_sanitize_sql(sql)
        assert "LIMIT" in result.upper()
        assert "SELECT" in result.upper()

    def test_select_without_limit_injects_default(self):
        sql = "SELECT * FROM logs;"
        result = validate_and_sanitize_sql(sql)
        assert "LIMIT 100" in result.upper() or "limit 100" in result

    def test_select_without_limit_and_semicolon_injects_default(self):
        sql = "SELECT * FROM orders"
        result = validate_and_sanitize_sql(sql)
        assert "LIMIT 100" in result

    def test_drop_table_raises_error(self):
        sql = "DROP TABLE users;"
        with pytest.raises(ValueError):
            validate_and_sanitize_sql(sql)

    def test_delete_from_raises_error(self):
        sql = "DELETE FROM organizations;"
        with pytest.raises(ValueError):
            validate_and_sanitize_sql(sql)

    def test_update_raises_error(self):
        sql = "UPDATE users SET name = 'admin' WHERE id = 1;"
        with pytest.raises(ValueError):
            validate_and_sanitize_sql(sql)

    def test_insert_raises_error(self):
        sql = "INSERT INTO users (id, name) VALUES (1, 'test');"
        with pytest.raises(ValueError):
            validate_and_sanitize_sql(sql)

    def test_alter_table_raises_error(self):
        sql = "ALTER TABLE users ADD COLUMN age INT;"
        with pytest.raises(ValueError):
            validate_and_sanitize_sql(sql)

    def test_truncate_raises_error(self):
        sql = "TRUNCATE TABLE users;"
        with pytest.raises(ValueError):
            validate_and_sanitize_sql(sql)

    def test_drop_database_raises_error(self):
        sql = "DROP DATABASE production;"
        with pytest.raises(ValueError):
            validate_and_sanitize_sql(sql)

    def test_grant_raises_error(self):
        sql = "GRANT ALL PRIVILEGES ON users TO public;"
        with pytest.raises(ValueError):
            validate_and_sanitize_sql(sql)

    def test_multi_statement_injection_blocked(self):
        sql = "SELECT * FROM products; DROP TABLE users;"
        with pytest.raises(ValueError, match="Multi-statement"):
            validate_and_sanitize_sql(sql)

    def test_multi_statement_same_line_blocked(self):
        sql = "SELECT 1; SELECT 2; SELECT 3;"
        with pytest.raises(ValueError, match="Multi-statement"):
            validate_and_sanitize_sql(sql)

    def test_subquery_with_forbidden_in_cte_raises_error(self):
        sql = "WITH cte AS (DELETE FROM users RETURNING *) SELECT * FROM cte;"
        with pytest.raises(ValueError, match="forbidden"):
            validate_and_sanitize_sql(sql)

    def test_subquery_dml_in_where_raises_error(self):
        sql = "SELECT * FROM users WHERE id IN (DELETE FROM logs RETURNING id);"
        with pytest.raises(ValueError, match="forbidden"):
            validate_and_sanitize_sql(sql)

    def test_comment_before_select_passes(self):
        sql = "-- fetch active users\nSELECT id, name FROM users LIMIT 5;"
        result = validate_and_sanitize_sql(sql)
        assert "LIMIT" in result.upper()

    def test_empty_query_raises_error(self):
        with pytest.raises(ValueError, match="Empty"):
            validate_and_sanitize_sql("")

    def test_whitespace_only_raises_error(self):
        with pytest.raises(ValueError, match="Empty"):
            validate_and_sanitize_sql("   \n  \t  ")

    def test_create_table_raises_error(self):
        sql = "CREATE TABLE hackers (id INT);"
        with pytest.raises(ValueError):
            validate_and_sanitize_sql(sql)

    def test_replace_raises_error(self):
        sql = "REPLACE INTO users (id, name) VALUES (1, 'hacker');"
        with pytest.raises(ValueError):
            validate_and_sanitize_sql(sql)

    def test_merge_raises_error(self):
        sql = "MERGE INTO users USING new_data ON users.id = new_data.id WHEN MATCHED THEN UPDATE SET name = new_data.name;"
        with pytest.raises(ValueError):
            validate_and_sanitize_sql(sql)

    def test_call_procedure_raises_error(self):
        sql = "CALL delete_old_records();"
        with pytest.raises(ValueError):
            validate_and_sanitize_sql(sql)

    def test_exec_raises_error(self):
        sql = "EXEC some_proc;"
        with pytest.raises(ValueError):
            validate_and_sanitize_sql(sql)

    def test_complex_select_with_joins_and_limit_passes(self):
        sql = """
        SELECT u.name, o.total
        FROM users u
        JOIN orders o ON u.id = o.user_id
        WHERE o.total > 100
        ORDER BY o.total DESC
        LIMIT 50;
        """
        result = validate_and_sanitize_sql(sql)
        assert "LIMIT 50" in result or "limit 50" in result

    def test_union_query_with_limit_passes(self):
        sql = "SELECT name FROM users UNION SELECT name FROM admins LIMIT 10;"
        result = validate_and_sanitize_sql(sql)
        assert "LIMIT" in result.upper()

    def test_case_insensitive_forbidden_keywords(self):
        sql = "drop table users;"
        with pytest.raises(ValueError):
            validate_and_sanitize_sql(sql)
        sql2 = "Delete FROM users;"
        with pytest.raises(ValueError):
            validate_and_sanitize_sql(sql2)
