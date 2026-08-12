"""测试 Excel 导出模块：导出的列名必须与平台格式一致"""
import pandas as pd

from src.exporter import export_to_excel


def test_export_columns(tmp_path):
    """平台格式要求表头是 Question / Answer 两列"""
    qa = [{"question": "Q1", "answer": "A1"}]
    path = tmp_path / "out.xlsx"
    export_to_excel(qa, str(path))
    df = pd.read_excel(path)
    assert list(df.columns) == ["Question", "Answer"]


def test_export_row_count(tmp_path):
    """导出的行数应与问答数量一致"""
    qa = [
        {"question": "Q1", "answer": "A1"},
        {"question": "Q2", "answer": "A2"},
    ]
    path = tmp_path / "out.xlsx"
    export_to_excel(qa, str(path))
    df = pd.read_excel(path)
    assert len(df) == 2
