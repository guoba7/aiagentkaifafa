# list：可变、有序
nums = [1, 2, 3]
nums.append(4)
print("list:", nums)
print("下标 0:", nums[0])
print("倒数第一个:", nums[-1])
print("切片 1:3:", nums[1:3])

# tuple：不可变、有序，可解包
point = (3, 4)
x, y = point
print("解包:", x, y)

# dict：键值对，最常用
user = {"name": "小明", "age": 18}
user["city"] = "上海"
print("dict:", user)
print("get 安全取值:", user.get("city", "未知"))

# set：去重
s = {1, 2, 2, 3}
print("set 去重:", s)

# 推导式
squares = [n ** 2 for n in range(5)]
evens = [n for n in nums if n % 2 == 0]
print("平方:", squares)
print("偶数:", evens)
