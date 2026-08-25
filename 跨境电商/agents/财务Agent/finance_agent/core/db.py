"""
财务Agent 数据库连接模块
──────────────────────────────────────────
复用 procurement_db 数据库，提供同步查询/插入
"""
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker
import logging

logger = logging.getLogger("finance_db")

DB_URL = "mysql+pymysql://root:123456@127.0.0.1:3306/procurement_db?charset=utf8mb4"

engine = create_engine(
    DB_URL,
    pool_size=5,
    max_overflow=10,
    pool_recycle=3600,
    echo=False,
)

SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def get_db():
    """获取数据库 session（上下文管理器方式）"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def execute_query(sql: str, params: dict = None) -> list:
    """执行查询 SQL，返回字典列表"""
    with engine.connect() as conn:
        result = conn.execute(text(sql), params or {})
        rows = [dict(row._mapping) for row in result]
        return rows


def execute_insert(sql: str, params: dict = None) -> int:
    """执行插入/更新 SQL，返回影响的行数"""
    with engine.connect() as conn:
        result = conn.execute(text(sql), params or {})
        conn.commit()
        return result.rowcount


def execute_many(sql: str, params_list: list) -> int:
    """批量执行 SQL"""
    with engine.connect() as conn:
        result = conn.execute(text(sql), params_list)
        conn.commit()
        return result.rowcount
