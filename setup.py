"""
Setup script for RedFID OAuth2 Backend
Install in Open edX environment with: pip install -e .
"""

from setuptools import setup, find_packages

setup(
    name='redfid_oauth2',
    version='1.0.0',
    description='Custom OAuth2 backend for RedFID API integration with Open edX',
    author='RedFID Team',
    packages=find_packages(),
    install_requires=[
        'social-auth-core>=4.0.0',
    ],
    python_requires='>=3.8',
)

