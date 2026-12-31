import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

MAX_SQL_LENGTH = 10_000
MAX_RESULT_ROWS = 500
_ALLOWED_QUERY_TYPES = (exp.Select, exp.Union, exp.Intersect, exp.Except)
_FORBIDDEN_TYPES = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Create,
    exp.Drop,
    exp.Alter,
    exp.Command,
)


class QueryRejected(ValueError):
    pass


def validate_select(sql: str, allowed_tables: set[str]) -> str:
    if not isinstance(sql, str) or not sql.strip():
        raise QueryRejected("A SQL query is required.")
    if len(sql) > MAX_SQL_LENGTH:
        raise QueryRejected("The SQL query is too long.")

    try:
        statements = sqlglot.parse(sql, read="sqlite")
    except ParseError as error:
        raise QueryRejected("The SQL query could not be parsed.") from error

    if len(statements) != 1 or statements[0] is None:
        raise QueryRejected("Exactly one SQL statement is allowed.")

    query = statements[0]
    if not isinstance(query, _ALLOWED_QUERY_TYPES):
        raise QueryRejected("Only read-only SELECT queries are allowed.")
    if any(isinstance(node, _FORBIDDEN_TYPES) for node in query.walk()):
        raise QueryRejected("The query contains a prohibited SQL operation.")

    with_clause = query.args.get("with")
    if with_clause and with_clause.args.get("recursive"):
        raise QueryRejected("Recursive common table expressions are not allowed.")
    cte_names = {
        cte.alias_or_name.casefold()
        for cte in query.find_all(exp.CTE)
    }
    available_tables = {table.casefold() for table in allowed_tables}
    for table in query.find_all(exp.Table):
        if not isinstance(table.this, exp.Identifier):
            raise QueryRejected("Table-valued functions are not allowed.")
        if table.db or table.catalog:
            raise QueryRejected("Qualified database and catalog names are not allowed.")
        if (
            table.name.casefold() not in available_tables
            and table.name.casefold() not in cte_names
        ):
            raise QueryRejected(f"Access to table '{table.name}' is not allowed.")
    if any(
        isinstance(function, exp.Anonymous)
        and function.name.casefold() in {"load_extension", "readfile", "writefile"}
        for function in query.find_all(exp.Func)
    ):
        raise QueryRejected("File and extension-loading functions are not allowed.")

    limit = query.args.get("limit")
    if limit is None:
        query.set(
            "limit",
            exp.Limit(expression=exp.Literal.number(MAX_RESULT_ROWS)),
        )
    else:
        limit_value = limit.expression
        if (
            not isinstance(limit_value, exp.Literal)
            or not limit_value.is_number
            or not limit_value.this.isdigit()
        ):
            query.set(
                "limit",
                exp.Limit(expression=exp.Literal.number(MAX_RESULT_ROWS)),
            )
        elif int(limit_value.this) > MAX_RESULT_ROWS:
            query.set(
                "limit",
                exp.Limit(expression=exp.Literal.number(MAX_RESULT_ROWS)),
            )

    return query.sql(dialect="sqlite")
