"""Helpers for running static SQL files through async drivers.

asyncpg does not accept multiple statements in a single prepared statement, so
schema files must be split before execution. This splitter only treats a
semicolon as a statement boundary when it is outside single-quoted strings,
dollar-quoted function bodies and line comments.
"""

from __future__ import annotations


def split_sql_statements(sql: str) -> list[str]:
    """Return executable statements from a SQL script, in order."""
    statements: list[str] = []
    buffer: list[str] = []
    in_single_quote = False
    in_dollar_quote = False
    in_line_comment = False
    index = 0
    length = len(sql)

    while index < length:
        char = sql[index]

        if in_line_comment:
            buffer.append(char)
            if char == "\n":
                in_line_comment = False
            index += 1
            continue

        if (
            not in_single_quote
            and not in_dollar_quote
            and sql.startswith("--", index)
        ):
            in_line_comment = True
            buffer.append("--")
            index += 2
            continue

        if not in_single_quote and sql.startswith("$$", index):
            in_dollar_quote = not in_dollar_quote
            buffer.append("$$")
            index += 2
            continue

        if not in_dollar_quote and char == "'":
            # SQL escapes a literal quote by doubling it, which toggles twice.
            in_single_quote = not in_single_quote
            buffer.append(char)
            index += 1
            continue

        if char == ";" and not in_single_quote and not in_dollar_quote:
            statement = "".join(buffer).strip()
            if statement:
                statements.append(statement)
            buffer = []
            index += 1
            continue

        buffer.append(char)
        index += 1

    remainder = "".join(buffer).strip()
    if remainder:
        statements.append(remainder)
    return statements
