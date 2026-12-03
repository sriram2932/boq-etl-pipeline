"""Report rendering: plain text for the terminal, Markdown for sharing."""

MONEY = "SGD {:,.2f}"


def _money(value):
    return MONEY.format(value)


def render_text(report):
    """Render a run report as plain text."""
    lines = [
        "BOQ ETL run report",
        f"Run {report['run_id']} at {report['started_at']}",
        f"Mode: {report['mode']}",
        f"Inputs: {', '.join(report['input_files'])}",
        "",
        f"Rows read:      {report['rows_read']}",
        f"Rows loaded:    {report['rows_loaded']}",
        f"Rows rejected:  {report['rows_rejected']}",
        f"Rows duplicate: {report['rows_duplicate']}",
        f"Warnings:       {report['warnings']}",
        f"Total value:    {_money(report['total_value'])}",
        "",
    ]
    if report["per_file"]:
        lines.append("Per file:")
        for entry in report["per_file"]:
            lines.append(
                f"  {entry['file']}: read {entry['rows_read']},"
                f" loaded {entry['loaded']}, rejected {entry['rejected']},"
                f" duplicates {entry['duplicates']}"
            )
        lines.append("")
    lines.append("Value by trade:")
    for trade in report["trades"]:
        lines.append(
            f"  {trade['trade']}: {trade['items']} items,"
            f" {_money(trade['value'])}"
        )
    if report["reasons"]:
        lines.append("")
        lines.append("Rejection reasons:")
        for reason in report["reasons"]:
            lines.append(f"  {reason['count']}x {reason['reason']}")
    if report.get("export_path"):
        lines.append("")
        lines.append(
            f"Clean export: {report['export_path']}"
            f" ({report['exported_rows']} rows)"
        )
    return "\n".join(lines)


def render_markdown(report):
    """Render a run report as Markdown."""
    lines = [
        "# BOQ ETL run report",
        "",
        f"Run {report['run_id']} at {report['started_at']} ({report['mode']} mode).",
        "",
        f"Inputs: {', '.join(report['input_files'])}",
        "",
        "| Measure | Count |",
        "| --- | ---: |",
        f"| Rows read | {report['rows_read']} |",
        f"| Rows loaded | {report['rows_loaded']} |",
        f"| Rows rejected | {report['rows_rejected']} |",
        f"| Rows duplicate | {report['rows_duplicate']} |",
        f"| Warnings | {report['warnings']} |",
        f"| Total value | {_money(report['total_value'])} |",
        "",
    ]
    if report["per_file"]:
        lines.extend([
            "## Per file",
            "",
            "| File | Read | Loaded | Rejected | Duplicates |",
            "| --- | ---: | ---: | ---: | ---: |",
        ])
        for entry in report["per_file"]:
            lines.append(
                f"| {entry['file']} | {entry['rows_read']} | {entry['loaded']} |"
                f" {entry['rejected']} | {entry['duplicates']} |"
            )
        lines.append("")
    lines.append("## Value by trade")
    lines.append("")
    lines.append("| Trade | Items | Value |")
    lines.append("| --- | ---: | ---: |")
    for trade in report["trades"]:
        lines.append(
            f"| {trade['trade']} | {trade['items']} | {_money(trade['value'])} |"
        )
    if report["reasons"]:
        lines.append("")
        lines.append("## Rejection reasons")
        lines.append("")
        for reason in report["reasons"]:
            lines.append(f"- {reason['count']}x {reason['reason']}")
    if report.get("export_path"):
        lines.append("")
        lines.append(
            f"Clean export: `{report['export_path']}`"
            f" ({report['exported_rows']} rows)."
        )
    return "\n".join(lines) + "\n"
