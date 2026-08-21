"""Demonstrate a basic Python class by creating an instance and printing a greeting."""

class MyClass:
    x=5
    def __init__(self, name, age):
        self.name = name
        self.age = age
    
    def say_hi(self):
        print("Hello, my name is", self.name)

instance = MyClass("Bob", 213)
instance.say_hi()
