"""Shared definitions for ML modules: paths, DB connection."""
import os
import re
from pathlib import Path
from urllib.parse import quote

import psycopg2
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[1]
DATA_CSV = ROOT / "data" / "data-raw" / "online_retail.csv"
MODEL_PATH = ROOT / "ml" / "model.pkl"
METRICS_PATH = ROOT / "ml" / "metrics.json"
TESTSET_PATH = ROOT / "ml" / "test_set.pkl"


# Host/port hợp lệ sau dấu @ phân cách: hostname (có dấu chấm hoặc port)
_HOSTPORT_RE = re.compile(r"[A-Za-z0-9._\-]+(?::\d+)?\Z")


def repair_database_url(url: str) -> str:
    """Sửa URL bị sai do password chứa ký tự `@` (và `/`) chưa percent-encode.

    Cả SQLAlchemy lẫn libpq đều tách phần userinfo với host tại dấu `@` ĐẦU
    TIÊN, nên password dạng ``xxx@2007`` khiến host thành ``2007@db.xxx.co``
    -> lỗi phân giải DNS (``could not translate host name``). Tương tự, `/` trong
    password làm host bị cắt sớm. Hàm này:
    1. URL parse đúng host FQDN -> giữ nguyên (không đụng vào URL chuẩn).
    2. Ngược lại, thử các dấu `@` từ cuối về đầu, chọn vị trí cho host hợp lệ,
       rồi encode lại user/password bằng percent-encode trước khi ghép URL.
    Sửa tại đây thay vì đổi env var nên không cần đọc/ghi lại secret.
    """
    try:
        parsed = make_url(url)
    except Exception:
        parsed = None  # URL hỏng hoàn toàn -> thử sửa ở dưới

    # Bằng chứng mạnh: host parse được nhưng chứa @, hoặc parse thất bại
    strong = parsed is None or not parsed.host or "@" in parsed.host
    weak = False
    if not strong:
        if url.count("@") <= 1:
            return url  # URL chuẩn: host đúng, không có @ thừa
        # Bằng chứng yếu: authority bị cắt sớm (không có port) trong khi vẫn còn
        # @ phía sau -> nhiều khả năng password chứa / làm host parse sai
        try:
            weak = parsed.port is None
        except Exception:
            weak = True
    if not (strong or weak):
        return url  # host đã đúng (có port) -> @ còn lại nằm trong path, chuẩn

    scheme, sep, rest = url.partition("://")
    if not sep or url.count("@") <= 1:
        return url  # không có password chứa @ -> không có gì để sửa

    # Thử từng dấu @ từ cuối về đầu; vị trí đầu tiên cho host hợp lệ được chọn
    for at in range(len(rest) - 1, -1, -1):
        if rest[at] != "@":
            continue
        userinfo, after = rest[:at], rest[at + 1:]
        # host[:port] kết thúc ở dấu / (path) hoặc ? (query) đầu tiên
        cut = re.search(r"[/?]", after)
        hostport, tail = (after, "") if cut is None else (after[:cut.start()], after[cut.start():])
        if not _HOSTPORT_RE.fullmatch(hostport):
            continue
        # Chỉ chấp nhận host có dấu chấm (vd: supabase.co) hoặc có port,
        # để loại các vị trí @ nằm trong path (vd: db@x -> host "x" sai)
        if "." not in hostport.split(":", 1)[0] and ":" not in hostport:
            continue
        # Bằng chứng yếu thì phải có port (loại @ trong path kiểu db@x.y)
        if weak and ":" not in hostport:
            continue
        # Ghép lại user:password với phần đã encode (giữ nguyên % encode sẵn)
        user, colon, password = userinfo.partition(":")
        if colon:
            userinfo = quote(user, safe="%") + ":" + quote(password, safe="%")
        else:
            userinfo = quote(userinfo, safe="%")
        candidate = f"{scheme}://{userinfo}@{hostport}{tail}"
        try:
            rebuilt = make_url(candidate)
        except Exception:
            continue
        if rebuilt.host and "@" not in rebuilt.host:
            return candidate
    return url  # không tìm được vị trí hợp lệ -> giữ nguyên như cũ


def database_url() -> str:
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is required; set it in your environment.")
    # Sửa URL có password chứa @ chưa encode (lỗi hay gặp khi paste từ Supabase)
    url = repair_database_url(url)
    # Chuẩn hoá driver về psycopg2 (driver duy nhất có trong requirements.txt).
    # Scheme `postgresql://` trần khiến SQLAlchemy 2.1 chọn dialect psycopg (v3)
    # chưa được cài -> ModuleNotFoundError trên Vercel. `postgres://` (kiểu cũ)
    # cũng không phải dialect hợp lệ.
    if url.startswith("postgres://"):
        url = "postgresql+psycopg2://" + url[len("postgres://"):]
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg2://" + url[len("postgresql://"):]
    elif url.startswith("postgresql+psycopg://"):
        url = "postgresql+psycopg2://" + url[len("postgresql+psycopg://"):]
    return url


def get_engine():
    return create_engine(database_url(), pool_pre_ping=True)


def psycopg2_dsn() -> str:
    """DSN for psycopg2 (strips the +psycopg2 driver suffix if present)."""
    return database_url().replace("postgresql+psycopg2://", "postgresql://", 1)


def connect():
    return psycopg2.connect(psycopg2_dsn())
