"""
Setup configuration for the Zapier Triggers API Python client.
"""

from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="zapier-triggers",
    version="1.0.0",
    author="Zapier",
    author_email="support@zapier.com",
    description="Official Python client for the Zapier Triggers API",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/zapier/zapier-triggers-api",
    packages=find_packages(),
    classifiers=[
        "Development Status :: 5 - Production/Stable",
        "Intended Audience :: Developers",
        "Topic :: Software Development :: Libraries :: Python Modules",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
    ],
    python_requires=">=3.8",
    install_requires=[
        "requests>=2.31.0",
        "pydantic>=2.0.0",
        "urllib3>=2.0.0",
    ],
    extras_require={
        "dev": [
            "pytest>=7.4.0",
            "pytest-cov>=4.1.0",
            "black>=23.7.0",
            "ruff>=0.0.282",
            "mypy>=1.5.0",
            "types-requests>=2.31.0",
        ],
    },
    keywords="zapier triggers api webhook events automation",
    project_urls={
        "Bug Reports": "https://github.com/zapier/zapier-triggers-api/issues",
        "Documentation": "https://zapier.com/docs/triggers-api",
        "Source": "https://github.com/zapier/zapier-triggers-api",
    },
)
