# 01 · Python 语法最小集

目标：掌握写脚本必需的语法 —— 变量、容器、控制流、函数、类、异步。

每节配 `examples/` 里的可运行脚本，末尾有练习（答案在 `exercises/answers.py`）。

---

## 1. 变量与类型

```python
# 数字
age = 18
price = 9.9

# 字符串
name = "小明"
greeting = '你好'          # 单双引号等价

# 布尔
is_student = True          # 注意大写 T

# f-string：往字符串里塞变量（最常用，务必会）
print(f"{name} 今年 {age} 岁")

# 类型转换
x = int("42")              # 字符串 → 整数
s = str(3.14)              # 数字 → 字符串
```

**要点**：
- 变量无需声明类型，赋值即创建。
- `f"{变量}"` 是格式化字符串的标准写法。
- `None` 表示「空值」。

**示例**：`python examples/01_variables.py`

**练习 1**：定义 `name`、`age`、`height`（浮点数）三个变量，用 f-string 打印「我叫 X，今年 Y 岁，身高 Z 米」。

---

## 2. 容器

### list 列表（可变、有序）
```python
nums = [1, 2, 3]
nums.append(4)             # 追加
nums[0]                    # 按下标取，0 开始
nums[-1]                   # 倒数第一个
nums[1:3]                  # 切片，取下标 1~2
```

### tuple 元组（不可变、有序）
```python
point = (3, 4)
x, y = point               # 解包
```

### dict 字典（键值对，最常用）
```python
user = {"name": "小明", "age": 18}
user["age"]                # 取值
user["city"] = "上海"       # 加键
user.get("city", "未知")     # 安全取值，没有则用默认值
```

### set 集合（去重）
```python
s = {1, 2, 2, 3}           # {1, 2, 3}
```

### 推导式（一行生成容器）
```python
squares = [n ** 2 for n in range(5)]        # [0, 1, 4, 9, 16]
evens = [n for n in nums if n % 2 == 0]     # 带条件的过滤
```

**示例**：`python examples/02_containers.py`

**练习 2**：给定 `nums = [1, 2, 3, 4, 5, 6]`，用推导式生成一个新列表，只含大于 3 的数的平方（结果 `[16, 25, 36]`）。

---

## 3. 控制流

```python
# if / elif / else
score = 85
if score >= 90:
    print("A")
elif score >= 60:
    print("及格")
else:
    print("不及格")

# for 循环
for n in [1, 2, 3]:
    print(n)

for i in range(5):         # 0 到 4
    print(i)

# while 循环
i = 0
while i < 3:
    print(i)
    i += 1

# try / except：出错不崩，捕获处理
try:
    result = 10 / 0
except ZeroDivisionError:
    print("不能除以 0")
```

**要点**：
- Python 用**缩进**表示代码块（4 个空格），不要混用 Tab。
- 遍历字典用 `for k, v in d.items()`。

**练习 3**：写一个循环，打印 1 到 20 里所有能被 3 整除的数（3, 6, 9, ...）。

---

## 4. 函数

```python
def greet(name, greeting="你好"):
    """打招呼，greeting 有默认值。"""
    return f"{greeting}，{name}"

print(greet("小明"))                # 你好，小明
print(greet("小红", "早上好"))       # 早上好，小红
```

**参数形式**：
```python
def f(a, b, *args, **kwargs):
    # a, b：位置参数
    # *args：多余的位置参数，打包成元组
    # **kwargs：多余的关键字参数，打包成字典
    print(a, b, args, kwargs)

f(1, 2, 3, 4, name="x", age=18)
# 1 2 (3, 4) {'name': 'x', 'age': 18}
```

**lambda（匿名函数）**：
```python
square = lambda x: x ** 2
print(square(5))           # 25
```

**示例**：`python examples/03_functions.py`

**练习 4**：写一个函数 `max_of(a, b, c)`，返回三个数里最大的那个。

---

## 5. 类（面向对象最小集）

```python
class Dog:
    def __init__(self, name):        # 构造函数，创建时自动调用
        self.name = name             # self 指向实例本身

    def bark(self):                  # 方法
        return f"{self.name}：汪！"

d = Dog("旺财")
print(d.bark())                      # 旺财：汪！
```

**继承**：
```python
class Animal:
    def __init__(self, name):
        self.name = name

    def speak(self):
        return "..."

class Cat(Animal):                   # Cat 继承 Animal
    def speak(self):                 # 覆盖父类方法
        return f"{self.name}：喵~"

print(Cat("咪咪").speak())           # 咪咪：喵~
```

**要点**：
- `__init__` 是初始化方法，`self` 代表实例自身，每个方法第一个参数都是 `self`。
- 继承 = 复用父类代码，覆盖 = 子类改行为。
- 对速通来说，会用「类 + `__init__` + 方法 + 简单继承」就够应付绝大多数场景。

**示例**：`python examples/04_classes.py`

**练习 5**：写一个 `Rectangle` 类，构造函数接收 `width` 和 `height`，提供 `area()` 方法返回面积。

---

## 6. 异步最小集（async/await）

**为什么需要？** 调用网络/IO 时会「干等」。异步让多个等待「重叠」进行，省时间。

```python
import asyncio

async def fetch(name, delay):
    """模拟一个耗时的网络请求"""
    await asyncio.sleep(delay)       # await = 挂起等待，让出控制权
    return f"{name} 完成"

async def main():
    # 并发跑三个任务，总耗时 = 最长那个，而不是相加
    results = await asyncio.gather(
        fetch("A", 3),
        fetch("B", 2),
        fetch("C", 1),
    )
    print(results)

asyncio.run(main())                  # 入口：运行整个异步程序
```

**要点**：
- `async def` 定义协程函数，`await` 挂起等待某个异步操作。
- `asyncio.gather(...)` 并发执行多个协程。
- `asyncio.run(main())` 是程序入口。
- **并发 ≠ 并行**：异步是「单线程里切换等待」，不是多核同时跑；对网络请求这类 IO 密集场景效果极好，对 CPU 密集计算无效。

**示例**：`python examples/05_async.py`

**练习 6**：用异步写一个 `main`，并发执行 5 个 `fetch`，每个延迟 1 秒，看总耗时是不是约 1 秒。

---

## 语法总结

| 主题 | 最小必备 |
|------|---------|
| 变量 | int/float/str/bool、f-string、类型转换 |
| 容器 | list/tuple/dict/set、切片、推导式 |
| 控制流 | if/for/while/try-except、缩进即代码块 |
| 函数 | def、默认参数、`*args`/`**kwargs`、lambda |
| 类 | class、`__init__`、self、方法、继承 |
| 异步 | async/await、`asyncio.gather`、`asyncio.run` |

**下一节**：[02-llm-api.md](02-llm-api.md) 用这些语法调用大模型 API。
