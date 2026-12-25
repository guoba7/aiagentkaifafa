"""Create an editable evidence matrix. No network or external dependencies."""
from pathlib import Path
import csv

def main():
    output = Path(__file__).with_name("我的岗位匹配表.csv")
    if output.exists():
        print("已有个人表格，不覆盖：", output)
        return
    rows = [
        ["JD来源与日期", "职责原文", "工作产物", "本人行动", "验证材料", "未验证范围"],
        ["请填真实来源", "示例：建设知识库", "可追溯的检索链路", "请替换为真实经历", "样本/代码/逐题结果", "例如未上线"],
        ["", "", "", "", "", ""],
        ["", "", "", "", "", ""],
    ]
    with output.open("w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f).writerows(rows)
    print("已生成：", output)

if __name__ == "__main__":
    main()
