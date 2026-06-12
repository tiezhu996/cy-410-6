from pathlib import Path

import click
import pytest
from click.testing import CliRunner

from src.cli import cli
from src.core.importer import DataImporter
from src.store.repository import HeritageRepository


@pytest.fixture
def sample_db(tmp_path: Path) -> str:
    db_path = str(tmp_path / "heritage.db")
    DataImporter().import_file("tests/fixtures/sample.csv", db_path)
    return db_path


def test_batch_update_normal_update(sample_db: str) -> None:
    runner = CliRunner()
    result = runner.invoke(
        cli,
        ["batch-update", "--db", sample_db, "--where", "category=技艺", "--set", "endangerment=濒危", "--yes"],
    )
    assert result.exit_code == 0, result.output
    assert "更新完成" in result.output
    assert "1 条记录已修改" in result.output

    rows = HeritageRepository(sample_db).fetch()
    by_name = {row["project_name"]: dict(row) for row in rows}
    assert by_name["青瓷烧制技艺"]["endangerment"] == "濒危"
    assert by_name["剪纸"]["endangerment"] == "一般"


def test_batch_update_cancel_not_written(sample_db: str) -> None:
    before = HeritageRepository(sample_db).fetch()
    before_endanger = {row["project_name"]: row["endangerment"] for row in before}

    runner = CliRunner()
    result = runner.invoke(
        cli,
        ["batch-update", "--db", sample_db, "--where", "category=技艺", "--set", "endangerment=濒危"],
        input="n\n",
    )
    assert result.exit_code == 0, result.output
    assert "已取消操作" in result.output

    after = HeritageRepository(sample_db).fetch()
    after_endanger = {row["project_name"]: row["endangerment"] for row in after}
    assert after_endanger == before_endanger


def test_batch_update_invalid_field_rejected(sample_db: str) -> None:
    runner = CliRunner()

    result_where = runner.invoke(
        cli,
        ["batch-update", "--db", sample_db, "--where", "invalid_field=xxx", "--set", "endangerment=濒危", "--yes"],
    )
    assert result_where.exit_code != 0
    assert "未知查询字段" in result_where.output or "未知查询字段: invalid_field" in result_where.output

    result_set = runner.invoke(
        cli,
        ["batch-update", "--db", sample_db, "--where", "category=技艺", "--set", "invalid_field=xxx", "--yes"],
    )
    assert result_set.exit_code != 0
    assert "未知字段" in result_set.output


def test_batch_update_malicious_condition_cannot_expand_match(sample_db: str) -> None:
    runner = CliRunner()

    result_id = runner.invoke(
        cli,
        ["batch-update", "--db", sample_db, "--where", "id>=1", "--set", "endangerment=濒危", "--yes"],
    )
    assert result_id.exit_code != 0, "id 不在标准字段内，应被拒绝"

    result_anomaly = runner.invoke(
        cli,
        ["batch-update", "--db", sample_db, "--where", "is_anomaly=0", "--set", "endangerment=濒危", "--yes"],
    )
    assert result_anomaly.exit_code != 0, "is_anomaly 不在标准字段内，应被拒绝"

    result_created = runner.invoke(
        cli,
        ["batch-update", "--db", sample_db, "--where", "created_at>=2020", "--set", "endangerment=濒危", "--yes"],
    )
    assert result_created.exit_code != 0, "created_at 不在标准字段内，应被拒绝"

    result_no_operator = runner.invoke(
        cli,
        ["batch-update", "--db", sample_db, "--where", "category技艺", "--set", "endangerment=濒危", "--yes"],
    )
    assert result_no_operator.exit_code != 0, "不含运算符的异常格式应被拒绝"

    rows = HeritageRepository(sample_db).fetch()
    for row in rows:
        assert row["endangerment"] != "濒危", "异常条件不应导致任何记录被更新"


def test_repository_where_field_validation(sample_db: str) -> None:
    repo = HeritageRepository(sample_db)

    with pytest.raises(ValueError, match="未知查询字段"):
        repo.fetch(where=["invalid_field=xxx"])

    with pytest.raises(ValueError, match="未知查询字段"):
        repo.batch_update(where=["invalid_field=xxx"], updates={"endangerment": "濒危"})

    with pytest.raises(ValueError, match="未知更新字段"):
        repo.batch_update(where=["category=技艺"], updates={"invalid_field": "xxx"})
