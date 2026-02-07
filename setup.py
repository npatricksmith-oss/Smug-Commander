from setuptools import setup, find_packages

setup(
    name="smug-commander",
    version="0.1.0",
    packages=find_packages(),
    install_requires=[
        "typer",
        "requests",
        "requests-oauthlib",
        "python-dotenv",
        "rich",
    ],
    entry_points={
        "console_scripts": [
            "smug=smug_commander.main:app",
        ],
    },
)
