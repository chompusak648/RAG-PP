import json
from google import genai
from google.genai import types

from backend.config import settings
# 1. นำเข้าเฉพาะเครื่องมือ SQL และ วาดกราฟ (เอา web_search ออกแล้ว!)
from backend.sql.sql_tool import run_readonly_sql, generate_sql_chart
from backend.sql.schema_reader import format_schema_as_doc, get_allowed_tables
from backend.rag.prompts import SQL_SYSTEM, SQL_ANSWER_SYSTEM, SQL_ANSWER_USER, SQL_SCHEMA_ANSWER


def _make_query_sql_declaration(allowed_tables: list[str]) -> dict:
    return {
        "name": "query_sql",
        "description": (
            "Execute a READ-ONLY SELECT query on PostgreSQL and return rows as JSON. "
            f"Allowed tables: {', '.join(allowed_tables)}. "
            "Always include LIMIT."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "sql": {
                    "type": "STRING",
                    "description": "A valid READ-ONLY SELECT SQL query with LIMIT clause.",
                }
            },
            "required": ["sql"],
        },
    }

def _make_generate_chart_declaration(allowed_tables: list[str]) -> dict:
    return {
        "name": "generate_sql_chart",
        "description": (
            "Execute a READ-ONLY SELECT query to generate a chart (bar, line, or pie). "
            f"Allowed tables: {', '.join(allowed_tables)}. "
            "USE THIS ONLY WHEN the user explicitly asks for a plot, graph, chart, or visual representation. "
            "Returns a markdown image string."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "sql": {"type": "STRING", "description": "A valid READ-ONLY SELECT SQL query returning exactly 2 columns for x and y axes."},
                "chart_type": {"type": "STRING", "description": "Type of chart: 'bar', 'line', or 'pie'."},
                "x_column": {"type": "STRING", "description": "Column name for X axis (labels or categories)."},
                "y_column": {"type": "STRING", "description": "Column name for Y axis (numeric values)."},
                "title": {"type": "STRING", "description": "Title of the chart in Thai."}
            },
            "required": ["sql", "chart_type", "x_column", "y_column", "title"],
        },
    }


def _build_schema_summary(schema_text: str) -> str:
    lines = []
    for line in schema_text.splitlines():
        stripped = line.strip()
        if (stripped.startswith("┌─ TABLE:") or
                stripped.startswith("│  •") or
                stripped.startswith("│      ↳") or
                stripped.startswith("┌─ VIEWS")):
            lines.append(line)
    return "\n".join(lines)


def sql_rag_answer(engine, question: str) -> dict:
    # 🌟 ฝัง API KEY ใหม่ของคุณไว้ตรงนี้เรียบร้อยแล้วครับ!
    client = genai.Client(api_key="AIzaSyALGXIAb72mY6mYo1qHUO0NOeXT-Kj3P2s")
    tool_trace = []

    try:
        schema_text = format_schema_as_doc(engine)
        allowed_tables = get_allowed_tables(engine)
        tool_trace.append({"tool": "schema_reader", "tables": allowed_tables})
    except Exception as e:
        schema_text = "(ไม่สามารถอ่าน schema ได้)"
        allowed_tables = settings.allowed_tables
        tool_trace.append({"tool": "schema_reader", "error": str(e)})

    # ลบคำสั่งบังคับหาเน็ตออกแล้ว
    system_prompt = SQL_SYSTEM.format(schema=schema_text)

    # 2. เหลือเครื่องมือแค่ 2 ชิ้นเท่านั้น! ไม่มีเว็บเสิร์ชแล้ว
    tools = [types.Tool(function_declarations=[
        _make_query_sql_declaration(allowed_tables),
        _make_generate_chart_declaration(allowed_tables)
    ])]
    
    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        tools=tools,
        temperature=0.0,
    )

    contents = [types.Content(role="user", parts=[types.Part(text=question)])]

    resp = client.models.generate_content(
        model=settings.chat_model,
        contents=contents,
        config=config,
    )

    candidate = resp.candidates[0]
    parts = candidate.content.parts

    function_call = None
    for part in parts:
        if hasattr(part, "function_call") and part.function_call:
            function_call = part.function_call
            break

    if not function_call:
        answer_text = "".join(p.text for p in parts if hasattr(p, "text") and p.text).strip()

        if answer_text.strip().startswith("SCHEMA_OVERVIEW"):
            tool_trace.append({"tool": "schema_overview"})
            schema_summary = _build_schema_summary(schema_text)
            overview_prompt = SQL_SCHEMA_ANSWER.format(schema_summary=schema_summary)
            overview_config = types.GenerateContentConfig(temperature=0.3)
            overview_resp = client.models.generate_content(
                model=settings.chat_model,
                contents=[types.Content(role="user", parts=[types.Part(text=overview_prompt)])],
                config=overview_config,
            )
            return {
                "answer_text": overview_resp.text or "ไม่สามารถสรุปได้",
                "sql": None,
                "results": None,
                "tool_trace": tool_trace,
            }

        if answer_text.strip().startswith("CANNOT_QUERY"):
            tool_trace.append({"tool": "cannot_query", "reason": answer_text})
            return {
                "answer_text": "คำถามนี้ไม่เกี่ยวกับข้อมูลในฐานข้อมูลครับ",
                "sql": None,
                "results": None,
                "tool_trace": tool_trace,
            }

        sql_candidate = answer_text.strip().rstrip(";")
        if sql_candidate.upper().startswith("SELECT"):
            tool_trace.append({"tool": "sql_fallback", "note": "model returned SQL as text", "sql": sql_candidate})
            try:
                results = run_readonly_sql(engine, sql_candidate)
                tool_trace.append({"tool": "sql_execute", "rows_returned": len(results)})

                row_count = len(results)
                display_results = results[:50] if row_count > 50 else results
                results_json = json.dumps(display_results, ensure_ascii=False, default=str, indent=2)

                answer_prompt = SQL_ANSWER_USER.format(
                    question=question,
                    sql=sql_candidate,
                    row_count=row_count,
                    results=results_json,
                )
                answer_config = types.GenerateContentConfig(
                    system_instruction=SQL_ANSWER_SYSTEM,
                    temperature=0.3,
                )
                answer_resp = client.models.generate_content(
                    model=settings.chat_model,
                    contents=[types.Content(role="user", parts=[types.Part(text=answer_prompt)])],
                    config=answer_config,
                )
                tool_trace.append({"tool": "sql_answer_synthesis", "input_rows": row_count})
                return {
                    "answer_text": answer_resp.text or "ไม่สามารถสรุปคำตอบได้",
                    "sql": sql_candidate,
                    "results": results,
                    "tool_trace": tool_trace,
                }
            except Exception as e:
                tool_trace.append({"tool": "sql_fallback_execute", "error": str(e)})

        return {
            "answer_text": answer_text or "ไม่สามารถสร้าง SQL ได้ กรุณาถามคำถามให้ชัดเจนขึ้น",
            "sql": None,
            "results": None,
            "tool_trace": tool_trace,
        }

    # ========================================================
    # 3. หาก AI เลือกสร้างกราฟ (generate_sql_chart)
    # ========================================================
    if function_call.name == "generate_sql_chart":
        args = function_call.args
        sql = args.get("sql", "").strip()
        chart_type = args.get("chart_type", "bar")
        x_col = args.get("x_column", "")
        y_col = args.get("y_column", "")
        title = args.get("title", "กราฟแสดงข้อมูล")
        
        tool_trace.append({"tool": "generate_sql_chart", "sql": sql, "chart_type": chart_type})
        
        try:
            chart_markdown = generate_sql_chart(engine, sql, chart_type, x_col, y_col, title)
            return {
                "answer_text": chart_markdown,
                "sql": sql,
                "results": None,
                "tool_trace": tool_trace,
            }
        except Exception as e:
            return {
                "answer_text": f"เกิดข้อผิดพลาดในการวาดกราฟ: {str(e)}",
                "sql": sql,
                "results": None,
                "tool_trace": tool_trace,
            }

    # ========================================================
    # 4. กรณี AI เลือกดึงข้อมูลปกติ (query_sql) แบบเดิม
    # ========================================================
    elif function_call.name == "query_sql":
        sql = function_call.args.get("sql", "").strip()
        tool_trace.append({"tool": "sql_generate", "sql": sql})

        try:
            results = run_readonly_sql(engine, sql)
            tool_trace.append({"tool": "sql_execute", "rows_returned": len(results)})
        except Exception as e:
            tool_trace.append({"tool": "sql_execute", "error": str(e)})
            return {
                "answer_text": f"เกิดข้อผิดพลาดในการ query ข้อมูล: {str(e)}",
                "sql": sql,
                "results": None,
                "tool_trace": tool_trace,
            }

        row_count = len(results)
        display_results = results[:50] if row_count > 50 else results
        results_json = json.dumps(display_results, ensure_ascii=False, default=str, indent=2)

        answer_prompt = SQL_ANSWER_USER.format(
            question=question,
            sql=sql,
            row_count=row_count,
            results=results_json,
        )

        answer_config = types.GenerateContentConfig(
            system_instruction=SQL_ANSWER_SYSTEM,
            temperature=0.3,
        )

        answer_resp = client.models.generate_content(
            model=settings.chat_model,
            contents=[types.Content(role="user", parts=[types.Part(text=answer_prompt)])],
            config=answer_config,
        )

        answer_text = answer_resp.text or "ไม่สามารถสรุปคำตอบได้"
        tool_trace.append({"tool": "sql_answer_synthesis", "input_rows": row_count})

        return {
            "answer_text": answer_text,
            "sql": sql,
            "results": results,
            "tool_trace": tool_trace,
        }
    
    else:
        return {
            "answer_text": "ไม่พบเครื่องมือที่ AI เลือกใช้",
            "sql": None,
            "results": None,
            "tool_trace": tool_trace,
        }