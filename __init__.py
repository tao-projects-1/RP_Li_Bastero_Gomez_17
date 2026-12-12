"""Reusable modules of the ROS1 game package (PDF "Option 1" structure).

``ddr``        the first-assignment game (``game.py``) with its rules untouched
``ros_game``   adapter: setup screens + /keyboard_control -> original lanes
``display``    pygame window, fonts and event pump
``sprites``    small drawing primitives for the ROS screens
``renderer``   composition of every screen (menu, selection, form, game)
``storage``    SQLite persistence (players + results), standard library only
"""

from .ros_game import COMMAND_TO_LANE, LANE_TO_COMMAND, RosDdrGame
from .storage import Storage

__all__ = ["COMMAND_TO_LANE", "LANE_TO_COMMAND", "RosDdrGame", "Storage"]
