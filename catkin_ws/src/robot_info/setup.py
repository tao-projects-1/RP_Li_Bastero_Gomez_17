#!/usr/bin/env python3
"""catkin_python_setup() entry point.

Exposes the ``robot_info`` module (src/robot_info) so the four scripts can simply do
``from robot_info.storage import Storage`` after ``catkin_make`` + ``source
devel/setup.bash``.
"""

from distutils.core import setup

from catkin_pkg.python_setup import generate_distutils_setup

setup_args = generate_distutils_setup(
    packages=["robot_info"],
    package_dir={"": "src"},
)

setup(**setup_args)
