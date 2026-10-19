import hashlib
import hmac
import json
import os
import re
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

# list of supported column types for replication
SUPPORTED = {
    "text", "character varying", "character",
    "smallint", "integer", "bigint", "numeric", "boolean",
    "date", "timestamp with time zone", "timestamp without time zone", "uuid",
} # will need to add non-default types.


class RulesError(Exception):
    pass

# open and loads rules.json file
def load_rules(path="rules.json"):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _base(typ):
    return typ.split("(")[0].strip()

# handles errors for improper rules.json config
def validate_rules(rules, schema):
    """Fail before any data moves if the rules don't match the source schema."""
    errors = []
    for table, cols in rules.items():
        if table not in schema:
            errors.append(f"{table}: table not in source")
            continue
        actual = {c: t for c, t, _ in schema[table]}
        for col, typ in cols.items():
            if col not in actual:
                errors.append(f"{table}.{col}: column not in source (or is generated)")
            elif actual[col] != typ:
                errors.append(f"{table}.{col}: rules say {typ!r}, source is {actual[col]!r}")
            elif _base(typ) not in SUPPORTED:
                errors.append(f"{table}.{col}: no masker for type {typ!r}")
    if errors:
        raise RulesError("\n".join(errors))


# ---- COPY text format helpers ----
_UNESC = {"b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t", "v": "\v", "\\": "\\"}


def unescape(field):
    if field == r"\N":
        return None
    if "\\" not in field:
        return field
    out, i = [], 0
    while i < len(field):
        if field[i] == "\\" and i + 1 < len(field):
            out.append(_UNESC.get(field[i + 1], field[i + 1]))
            i += 2
        else:
            out.append(field[i])
            i += 1
    return "".join(out)


def escape(value):
    if value is None:
        return r"\N"
    return (str(value).replace("\\", "\\\\").replace("\t", "\\t")
            .replace("\n", "\\n").replace("\r", "\\r"))


# ---- dummy value generation ----
def fake_value(col, typ, value, secret):
    if value is None:
        return None                       # keep NULLs as NULL
    h = hmac.new(secret, value.encode("utf-8"), hashlib.sha256).hexdigest()
    n = int(h, 16)
    base = _base(typ)

    if base in ("text", "character varying", "character"):
        s = f"{col}_{h[:12]}"
        m = re.search(r"\((\d+)\)", typ)
        return s[:int(m.group(1))] if m else s
    if base == "smallint":
        return n % 32767 + 1
    if base == "integer":
        return n % 2147483647 + 1
    if base == "bigint":
        return n % 9223372036854775807 + 1
    if base == "numeric":
        m = re.search(r"\((\d+),(\d+)\)", typ)
        p, s = (int(m.group(1)), int(m.group(2))) if m else (7, 2)
        return str(Decimal(n % 10 ** p).scaleb(-s))
    if base == "boolean":
        return "t" if n % 2 else "f"
    if base == "date":
        return (date(2000, 1, 1) + timedelta(days=n % 9000)).isoformat()
    if base == "timestamp with time zone":
        return (datetime(2000, 1, 1, tzinfo=timezone.utc)
                + timedelta(seconds=n % 788_400_000)).isoformat()
    if base == "timestamp without time zone":
        return (datetime(2000, 1, 1) + timedelta(seconds=n % 788_400_000)).isoformat()
    if base == "uuid":
        return str(uuid.UUID(h[:32]))
    raise RulesError(f"no masker for type {typ!r}")


def make_line_masker(table, columns, table_rules):
    """Returns a function that masks one COPY text line (bytes in, bytes out)."""
    secret = os.environ["MASK_SECRET"].encode("utf-8")
    targets = [(i, col, typ) for i, (col, typ, _) in enumerate(columns) if col in table_rules]
    width = len(columns)

    def mask(line):
        text = line.decode("utf-8")
        if text.endswith("\n"):
            text = text[:-1]
        fields = text.split("\t")          # safe: tabs inside data are escaped as \t
        if len(fields) != width:
            raise RulesError(f"{table}: expected {width} fields, got {len(fields)}")
        for i, col, typ in targets:
            fields[i] = escape(fake_value(col, typ, unescape(fields[i]), secret))
        return ("\t".join(fields) + "\n").encode("utf-8")

    return mask