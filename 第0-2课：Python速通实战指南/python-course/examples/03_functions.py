def greet(name, greeting="你好"):
    """打招呼，greeting 有默认值。"""
    return f"{greeting}，{name}"


def f(a, b, *args, **kwargs):
    print(a, b, args, kwargs)


def max_of(a, b, c):
    return max(a, b, c)


print(greet("小明"))
print(greet("小红", "早上好"))

f(1, 2, 3, 4, name="x", age=18)

print("最大的:", max_of(3, 9, 5))

# lambda 匿名函数
square = lambda x: x ** 2
print("5 的平方:", square(5))
