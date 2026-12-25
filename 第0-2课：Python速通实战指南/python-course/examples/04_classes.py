class Dog:
    def __init__(self, name):
        self.name = name

    def bark(self):
        return f"{self.name}：汪！"


class Animal:
    def __init__(self, name):
        self.name = name

    def speak(self):
        return "..."


class Cat(Animal):
    def speak(self):
        return f"{self.name}：喵~"


class Rectangle:
    def __init__(self, width, height):
        self.width = width
        self.height = height

    def area(self):
        return self.width * self.height


d = Dog("旺财")
print(d.bark())

c = Cat("咪咪")
print(c.speak())

r = Rectangle(3, 4)
print("面积:", r.area())
