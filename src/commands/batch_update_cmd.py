import click

from src.models.fields import STANDARD_FIELDS
from src.store.repository import HeritageRepository
from src.utils.formatters import print_table


@click.command(help="按条件批量修正字段")
@click.option("--db", default="heritage.db", show_default=True)
@click.option("--where", "where_", multiple=True, help="AND 条件，如 category=传统技艺")
@click.option("--set", "set_", multiple=True, required=True, help="字段赋值，如 endangerment=濒危")
@click.option("--yes", is_flag=True, help="跳过确认直接执行")
@click.option("--limit", default=10, show_default=True, help="预览显示条数")
def batch_update(db: str, where_: tuple[str, ...], set_: tuple[str, ...], yes: bool, limit: int) -> None:
    repo = HeritageRepository(db)

    for expression in where_:
        if ">=" in expression:
            field, _ = expression.split(">=", 1)
        elif "=" in expression:
            field, _ = expression.split("=", 1)
        else:
            raise click.BadParameter(f"查询条件格式错误: {expression}，应为 field=value 或 field>=value")
        field = field.strip()
        if field not in STANDARD_FIELDS:
            raise click.BadParameter(f"未知查询字段: {field}，可用字段: {', '.join(STANDARD_FIELDS)}")

    updates: dict[str, str] = {}
    for assignment in set_:
        if "=" not in assignment:
            raise click.BadParameter(f"字段赋值格式错误: {assignment}，应为 field=value")
        field, value = assignment.split("=", 1)
        field = field.strip()
        if field not in STANDARD_FIELDS:
            raise click.BadParameter(f"未知字段: {field}，可用字段: {', '.join(STANDARD_FIELDS)}")
        updates[field] = value.strip()

    preview_rows = repo.fetch(where=list(where_) or None, limit=limit)
    total_count = len(preview_rows)
    if total_count >= limit:
        all_rows = repo.fetch(where=list(where_) or None)
        total_count = len(all_rows)

    if total_count == 0:
        click.echo("没有匹配的记录。")
        return

    click.echo(f"\n受影响记录数: [bold yellow]{total_count}[/bold yellow]")
    click.echo("将更新以下字段:")
    for field, value in updates.items():
        click.echo(f"  - {field}: {value}")

    click.echo(f"\n预览（前 {min(limit, total_count)} 条）:")
    preview_headers = ["project_name", "project_code", "category"] + list(updates.keys())
    preview_data = []
    for row in preview_rows[:limit]:
        row_data = [row["project_name"], row["project_code"], row["category"]]
        for field in updates.keys():
            row_data.append(str(row[field]) if row[field] is not None else "")
        preview_data.append(tuple(row_data))
    print_table(preview_headers, preview_data)

    if not yes:
        click.echo()
        if not click.confirm(f"确认要更新以上 {total_count} 条记录吗？", default=False):
            click.echo("已取消操作。")
            return

    updated = repo.batch_update(where=list(where_) or None, updates=updates)
    click.echo(f"\n[bold green]更新完成: {updated} 条记录已修改[/bold green]")
