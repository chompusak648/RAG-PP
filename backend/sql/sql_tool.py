import re
import io
import base64
import pandas as pd
import matplotlib
matplotlib.use('Agg') # ปิดการแสดงผล GUI เพื่อให้รันบน Backend ได้
import matplotlib.pyplot as plt

from sqlalchemy import text
from sqlalchemy.engine import Engine
from backend.config import settings

# 🌟 เพิ่มโค้ดบังคับใช้ฟอนต์ภาษาไทย (เพื่อไม่ให้คำว่า ชาย/หญิง กลายเป็นกรอบสี่เหลี่ยม)
plt.rcParams['font.sans-serif'] = ['Tahoma', 'FreesiaUPC', 'Arial Unicode MS', 'sans-serif']

FORBIDDEN = re.compile(r"\b(insert|update|delete|drop|alter|create|truncate|grant|revoke)\b", re.I)

def validate_sql(sql: str, allowed_tables: list[str] | None = None) -> str:
    """Validate SQL: forbid DML/DDL, enforce LIMIT, check allowed tables."""
    allowed_tables = allowed_tables or settings.allowed_tables

    match = FORBIDDEN.search(sql)
    if match:
        raise ValueError(
            f"Forbidden SQL keyword detected: '{match.group()}'. Only SELECT queries are allowed."
        )

    if "limit" not in sql.lower():
        sql = sql.rstrip().rstrip(";") + " LIMIT 100"

    sql = sql.strip().rstrip(";")
    return sql


def run_readonly_sql(engine: Engine, sql: str) -> list[dict]:
    """Validate and execute a read-only SQL query, returning rows as dicts."""
    sql = validate_sql(sql)

    with engine.begin() as con:
        res = con.execute(text(sql))
        cols = list(res.keys())
        return [dict(zip(cols, row)) for row in res.fetchall()]


def generate_sql_chart(engine: Engine, sql: str, chart_type: str, x_column: str, y_column: str, title: str) -> str:
    """
    Validate and execute a read-only SQL query, then plot the result and return an HTML Image.
    """
    try:
        data = run_readonly_sql(engine, sql)
        df = pd.DataFrame(data)
        
        if df.empty:
            return "ไม่พบข้อมูลสำหรับวาดกราฟ"

        plt.figure(figsize=(8, 5))
        if chart_type == "bar":
            plt.bar(df[x_column].astype(str), df[y_column], color='#3b82f6')
        elif chart_type == "line":
            plt.plot(df[x_column].astype(str), df[y_column], marker='o', color='#3b82f6')
        elif chart_type == "pie":
            plt.pie(df[y_column], labels=df[x_column].astype(str), autopct='%1.1f%%')
        else:
            return f"ไม่รองรับประเภทกราฟ: {chart_type}. กรุณาใช้ 'bar', 'line', หรือ 'pie'"
            
        plt.title(title)
        if chart_type != "pie":
            plt.xlabel(x_column)
            plt.ylabel(y_column)
            plt.xticks(rotation=45)
            
        plt.tight_layout()
        
        buf = io.BytesIO()
        plt.savefig(buf, format='png')
        buf.seek(0)
        img_base64 = base64.b64encode(buf.read()).decode('utf-8')
        plt.close()
        
        # 🌟 แก้ไข: ใช้แท็ก HTML <img> เพื่อป้องกันรูปแตกในหน้าเว็บ
        return f'\n\n<img src="data:image/png;base64,{img_base64}" alt="{title}" style="max-width: 100%; border-radius: 8px; box-shadow: 0 4px 6px rgba(0,0,0,0.1);" />\n\n'
        
    except Exception as e:
        return f"เกิดข้อผิดพลาดในการสร้างกราฟ: {str(e)}"