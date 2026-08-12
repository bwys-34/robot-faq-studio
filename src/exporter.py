"""Excel 导出模块：把问答列表写成平台固定格式

平台（灵心灵创群控）要求表头严格为：
  Question | Answer
所以导出的表把 question→Question、answer→Answer 后再写 Excel。
"""
import pandas as pd


def export_to_excel(qa_list: list[dict], filepath: str) -> str:
    """把问答列表写入 xlsx 文件，返回保存路径

    qa_list 形如 [{"question": "...", "answer": "..."}, ...]
    """
    df = pd.DataFrame(qa_list, columns=["question", "answer"])
    # 改成平台要求的表头
    df = df.rename(columns={"question": "Question", "answer": "Answer"})
    df.to_excel(filepath, index=False)
    return filepath
