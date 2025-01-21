"""Setup configuration for avct package."""
from setuptools import setup, find_packages

setup(
    name="avct",
    version="0.1.0",
    packages=find_packages(where="src"),
    package_dir={"": "src"},
    install_requires=[
        "click>=8.0.0",
        "pytube>=12.0.0",
        "openai>=1.0.0",
        "langchain>=0.1.0",
        "opencv-python>=4.8.0",
        "numpy>=1.24.0",
        "reportlab>=4.2.0",
    ],
    entry_points={
        "console_scripts": [
            "avct=avct.cli:cli",
        ],
    },
)
