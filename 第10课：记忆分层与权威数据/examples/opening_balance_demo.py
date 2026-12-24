"""第1页的独立入门示例：Python 3.11标准库，无安装依赖。

字典模拟业务库；copy模拟应用保存的一份历史快照。
只解释“副本不会自动同步”，不模拟认证、事务或真实数据库服务。
后续Notebook再用SQLite实现授权、权威读取与失效处理。
"""

DISPLAY_SOURCE = '''# ① 昨天：业务库余额1000元，应用保存一份快照
business_db = {"balance_yuan": 1000}
memory = business_db.copy()  # 复制当时的值，不是实时连接

# ② 今天：用户消费200元，业务库扣款；旧快照不会自动更新
business_db["balance_yuan"] -= 200

# ③ 错误做法：问“现在多少”，却读昨天的快照
wrong_answer = memory["balance_yuan"]       # 仍为1000

# ④ 正确做法：重新读取业务库的当前余额
right_answer = business_db["balance_yuan"]  # 已是800
print("旧快照:", wrong_answer, "元；当前查询:", right_answer, "元")'''


def opening_demo():
    # 以下步骤与DISPLAY_SOURCE逐一对应，网页离线回放这些真实Python值。
    business_db = {"balance_yuan": 1000}
    memory = business_db.copy()
    frames = [{"db": business_db["balance_yuan"], "memory": memory["balance_yuan"], "answer": None,
               "label": "昨天：应用复制了1000元。这是当时的快照。"}]
    business_db["balance_yuan"] -= 200
    frames.append({"db": business_db["balance_yuan"], "memory": memory["balance_yuan"], "answer": None,
                   "label": "今天消费200元：业务库变为800元，旧快照仍是1000元。"})
    wrong_answer = memory["balance_yuan"]
    frames.append({"db": business_db["balance_yuan"], "memory": memory["balance_yuan"], "answer": wrong_answer,
                   "label": "错误回答1000元：读的是昨天快照，根本没有查询当前业务数据。"})
    right_answer = business_db["balance_yuan"]
    frames.append({"db": business_db["balance_yuan"], "memory": memory["balance_yuan"], "answer": right_answer,
                   "label": "正确回答800元：重新读取了当前业务数据。旧快照仍为1000元，并没有被偷偷改写。"})
    namespace = {}
    # 同时核验展示代码确实给出相同结果。
    from contextlib import redirect_stdout
    from io import StringIO
    output = StringIO()
    with redirect_stdout(output):
        exec(DISPLAY_SOURCE, namespace)
    assert namespace["wrong_answer"] == 1000
    assert namespace["right_answer"] == 800
    assert namespace["memory"]["balance_yuan"] == 1000
    return {"frames": frames, "source": DISPLAY_SOURCE, "stdout": output.getvalue().strip()}


if __name__ == "__main__":
    print(opening_demo()["stdout"])
