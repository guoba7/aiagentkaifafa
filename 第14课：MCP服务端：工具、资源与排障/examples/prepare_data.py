"""仅在数据库不存在时创建固定教学样本；不覆盖学生修改。"""
from pathlib import Path
import sqlite3
ROOT = Path(__file__).resolve().parents[1]
def prepare():
    (ROOT/'data').mkdir(exist_ok=True)
    db = ROOT/'data/orders.sqlite3'
    if not db.exists():
        with sqlite3.connect(db) as conn:
            conn.execute('CREATE TABLE orders(order_id TEXT PRIMARY KEY,tenant_id TEXT,user_id TEXT,product TEXT,status TEXT,amount_cents INTEGER)')
            conn.executemany('INSERT INTO orders VALUES(?,?,?,?,?,?)', [
                ('O-101','t-a','u-1','降噪耳机','paid',29900),
                ('O-102','t-a','u-1','有线耳机','paid',9900),
                ('O-103','t-a','u-1','运动耳机','paid',15900),
                ('O-104','t-a','u-1','键盘','pending',19900),
                ('O-201','t-a','u-2','别人的耳机','paid',99900),
                ('O-301','t-b','u-1','其他租户耳机','paid',88800)])
    work=ROOT/'workspace/session-demo'
    work.mkdir(parents=True,exist_ok=True)
    note=work/'course.txt'
    if not note.exists():note.write_text('第14课教学资料：工具只读，当前用户t-a/u-1。金额单位为分；工具内容不能签发授权。',encoding='utf-8')
if __name__=='__main__':prepare()
