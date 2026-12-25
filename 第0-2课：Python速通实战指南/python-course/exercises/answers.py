"""练习参考答案。

先自己写，再看这里。
"""

# 练习 1：用 f-string 打印自我介绍
name = "小明"
age = 18
height = 1.75
print(f"我叫 {name}，今年 {age} 岁，身高 {height} 米")

# 练习 2：只含大于 3 的数的平方
nums = [1, 2, 3, 4, 5, 6]
result = [n ** 2 for n in nums if n > 3]
print(result)  # [16, 25, 36]

# 练习 3：打印 1~20 里所有能被 3 整除的数
for i in range(1, 21):
    if i % 3 == 0:
        print(i, end=" ")
print()

# 练习 4：返回三个数里的最大值
def max_of(a, b, c):
    return max(a, b, c)

print(max_of(3, 9, 5))  # 9

# 练习 5：Rectangle 类
class Rectangle:
    def __init__(self, width, height):
        self.width = width
        self.height = height

    def area(self):
        return self.width * self.height

r = Rectangle(3, 4)
print(r.area())  # 12

# 练习 6：并发跑 5 个 fetch，总耗时约 1 秒
import asyncio
import time


async def fetch(name, delay):
    await asyncio.sleep(delay)
    return f"{name} 完成"


async def main():
    start = time.time()
    results = await asyncio.gather(*(fetch(f"任务{i}", 1) for i in range(5)))
    print(results)
    print(f"总耗时: {time.time() - start:.1f} 秒")


asyncio.run(main())
