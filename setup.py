from setuptools import setup, find_packages

setup(
    name="mcl-launcher",
    version="1.5.0",
    description="A fast, lightweight terminal Minecraft launcher for Linux",
    author="Success",
    packages=find_packages(),
    install_requires=[
        "portablemc>=4.4,<5",
    ],
    entry_points={
        "console_scripts": [
            "mcl=mcl_launcher.cli:main",
        ],
    },
    python_requires=">=3.8",
)
