import hashlib
import hmac
import json
import os
import re
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

# defines supported datatypes for replication
SUPPORTED = {
    "text", "character varying", "character",
    "smallint", "integer", "bigint", "numeric", "boolean",
    "date", "timestamp with time zone", "timestamp without time zone", "uuid",
}

# defines replacement values for given datatypes
CONSTANTS = {
    "text": "MASKED",
    "character varying": "MASKED",
    "character": "MASKED",
    "smallint": 0,
    "integer": 0,
    "bigint": 0,
    "numeric": "0",
    "boolean": "f",
    "date": "2000-01-01",
    "timestamp with time zone": "2000-01-01 00:00:00+00",
    "timestamp without time zone": "2000-01-01 00:00:00",
    "uuid": "00000000-0000-0000-0000-000000000000",
}

# columns covered by a primary key, unique constraint, or unique index
UNIQUE_COLS_SQL = """
    SELECT DISTINCT COALESCE(p.relname, c.relname), a.attname
    FROM pg_index ix
    JOIN pg_class c ON c.oid = ix.indrelid
    JOIN pg_namespace n ON n.oid = c.relnamespace
    JOIN pg_attribute a ON a.attrelid = ix.indrelid AND a.attnum = ANY(ix.indkey)
    LEFT JOIN pg_inherits inh ON inh.inhrelid = c.oid
    LEFT JOIN pg_class p ON p.oid = inh.inhparent
    WHERE ix.indisunique AND n.nspname = 'public' AND a.attnum > 0
"""

# (child_table, child_col, parent_table, parent_col) for every foreign key
FK_PAIRS_SQL = """
    SELECT DISTINCT COALESCE(cp.relname, c.relname), ca.attname,
                    COALESCE(rp.relname, r.relname), ra.attname
    FROM pg_constraint con
    CROSS JOIN LATERAL unnest(con.conkey, con.confkey) AS k(child_att, parent_att)
    JOIN pg_class c ON c.oid = con.conrelid
    JOIN pg_namespace n ON n.oid = c.relnamespace
    JOIN pg_class r ON r.oid = con.confrelid
    JOIN pg_attribute ca ON ca.attrelid = con.conrelid AND ca.attnum = k.child_att
    JOIN pg_attribute ra ON ra.attrelid = con.confrelid AND ra.attnum = k.parent_att
    LEFT JOIN pg_inherits ci ON ci.inhrelid = c.oid
    LEFT JOIN pg_class cp ON cp.oid = ci.inhparent
    LEFT JOIN pg_inherits ri ON ri.inhrelid = r.oid
    LEFT JOIN pg_class rp ON rp.oid = ri.inhparent
    WHERE con.contype = 'f' AND n.nspname = 'public'
"""


class RulesError(Exception):
    pass

# function to define how to load rules file.
def load_rules(path="rules.json"):
    with open(path, encoding="utf-8") as f:
        return json.load(f)

# formatting function
def _base(typ):
    return typ.split("(")[0].strip()

# function that fetches what hashed masked key columns are being replicated and masked.
def fetch_key_info(cur):
    """Run on the source inside the snapshot. Returns (key_cols, fk_pairs)."""
    cur.execute(UNIQUE_COLS_SQL)
    key_cols = set(cur.fetchall())
    cur.execute(FK_PAIRS_SQL)
    fk_pairs = cur.fetchall()
    for ct, cc, pt, pc in fk_pairs:
        key_cols.add((ct, cc))
        key_cols.add((pt, pc))
    return key_cols, fk_pairs

# function for validating rules based on database schema before starting true replication.
def validate_rules(rules, schema, fk_pairs):
    """Fail before any data moves if the rules don't match the source."""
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

    def masked(t, c):
        return c in rules.get(t, {})

    for ct, cc, pt, pc in fk_pairs:
        if masked(ct, cc) != masked(pt, pc):
            errors.append(f"{ct}.{cc} -> {pt}.{pc}: mask both sides of the foreign key or neither")

    if errors:
        raise RulesError("\n".join(errors))


def masking_plan(rules, key_cols):
    """table -> column -> 'hash' or 'constant'. Useful to print or log."""
    return {
        table: {col: ("hash" if (table, col) in key_cols else "constant") for col in cols}
        for table, cols in rules.items()
    }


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


# ---- dummy values ----
def _truncate(typ, s):
    m = re.search(r"\((\d+)\)", typ)
    return s[:int(m.group(1))] if m else s


def constant_value(typ):
    base = _base(typ)
    value = CONSTANTS[base]
    return _truncate(typ, value) if base in ("text", "character varying", "character") else value


def hashed_value(typ, value, secret):
    h = hmac.new(secret, value.encode("utf-8"), hashlib.sha256).hexdigest()
    n = int(h, 16)
    base = _base(typ)

    if base in ("text", "character varying", "character"):
        return _truncate(typ, f"m_{h[:16]}")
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


def make_line_masker(table, columns, table_rules, key_cols):
    """Returns a function that masks one COPY text line (bytes in, bytes out)."""
    targets = []
    for i, (col, typ, _) in enumerate(columns):
        if col in table_rules:
            method = "hash" if (table, col) in key_cols else "constant"
            targets.append((i, typ, method))

    secret = None
    if any(method == "hash" for _, _, method in targets):
        secret = os.environ["MASK_SECRET"].encode("utf-8")

    width = len(columns)

    def mask(line):
        text = line.decode("utf-8")
        if text.endswith("\n"):
            text = text[:-1]
        fields = text.split("\t")
        if len(fields) != width:
            raise RulesError(f"{table}: expected {width} fields, got {len(fields)}")
        for i, typ, method in targets:
            if fields[i] == r"\N":
                continue                                  # NULL stays NULL
            if method == "constant":
                fields[i] = escape(constant_value(typ))   # no unescape or hashing needed
            else:
                fields[i] = escape(hashed_value(typ, unescape(fields[i]), secret))
        return ("\t".join(fields) + "\n").encode("utf-8")

    return mask