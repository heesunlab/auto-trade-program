"""
MySQL connection helper.
매 거래 사이클은 1분 간격이므로 operation마다 새 커넥션을 생성·반환한다.
DB_HOST가 없으면 전체 DB 기능을 비활성화한다.
"""
from contextlib import contextmanager
from typing import Generator

import pymysql
import pymysql.cursors

from config.settings import config
from utils.logger import get_logger

logger = get_logger(__name__)


@contextmanager
def db_cursor() -> Generator[pymysql.cursors.DictCursor | None, None, None]:
    """DB 커서를 컨텍스트 매니저로 제공. DB 미설정 또는 오류 시 None을 yield."""
    if not config.database.enabled:
        yield None
        return

    conn = None
    try:
        conn = pymysql.connect(
            host=config.database.host,
            port=config.database.port,
            user=config.database.user,
            password=config.database.password,
            database=config.database.name,
            charset="utf8mb4",
            cursorclass=pymysql.cursors.DictCursor,
        )
        with conn.cursor() as cur:
            yield cur
        conn.commit()
    except Exception as e:
        if conn:
            conn.rollback()
        logger.error(f"[DB] 오류: {e}")
        yield None
    finally:
        if conn:
            conn.close()
