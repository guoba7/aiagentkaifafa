import asyncio
import time


async def fetch(name, delay):
    """模拟一个耗时的网络请求"""
    await asyncio.sleep(delay)
    return f"{name} 完成"


async def main():
    start = time.time()
    # 并发跑三个任务，总耗时 = 最长那个（3 秒），而不是相加（6 秒）
    results = await asyncio.gather(
        fetch("A", 3),
        fetch("B", 2),
        fetch("C", 1),
    )
    print(results)
    print(f"总耗时: {time.time() - start:.1f} 秒")


asyncio.run(main())
