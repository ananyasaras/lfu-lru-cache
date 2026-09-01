from setuptools import find_packages, setup

setup(
    name="lru-lfu-cache",
    version="1.0.0",
    description="Thread-safe O(1) LRU and LFU cache implementations",
    packages=find_packages(exclude=["tests"]),
    python_requires=">=3.8",
    extras_require={"dev": ["pytest>=7.0"]},
)
