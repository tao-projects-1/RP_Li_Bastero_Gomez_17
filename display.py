"""pygame window, fonts and event pump (no game logic, no ROS).

The window is the only input owner for the *setup* screens (language menu,
player selection, profile form); during the game the arrows arrive from
``control_node`` unless it is not running, in which case the window is used.
"""

import os

import pygame

from .ddr import (BG_COLOR, LANE_LINE, PURPLE_LIGHT, SCREEN_HEIGHT, SCREEN_WIDTH)


class Display:
    """Owns the pygame surface and the font cache."""

    def __init__(self, caption="DDR BOMB - ROS1"):
        pygame.init()
        pygame.display.set_caption(caption)
        self.surface = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.fonts = {
            "title": pygame.font.SysFont("arial", 46, bold=True),
            "big": pygame.font.SysFont("arial", 30, bold=True),
            "normal": pygame.font.SysFont("arial", 22),
            "small": pygame.font.SysFont("arial", 18),
            "tiny": pygame.font.SysFont("arial", 15),
        }
        self.surface.fill(BG_COLOR)
        pygame.display.flip()
        self.grab_focus()

    def grab_focus(self):
        """Give the X keyboard focus to the game window.

        Without a window manager the new window is not focused automatically, so
        the keys typed in it would go nowhere.  Reserving the focus here makes
        the game playable straight away (the player can still click elsewhere).
        """
        if not os.environ.get("DISPLAY"):
            return
        try:
            import ctypes
            import ctypes.util

            window_id = pygame.display.get_wm_info().get("window")
            if not window_id:
                return
            x11 = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
            x11.XOpenDisplay.restype = ctypes.c_void_p
            x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
            x11.XSetInputFocus.argtypes = [ctypes.c_void_p, ctypes.c_ulong,
                                          ctypes.c_int, ctypes.c_ulong]
            x11.XRaiseWindow.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
            x11.XFlush.argtypes = [ctypes.c_void_p]
            display = x11.XOpenDisplay(None)
            if not display:
                return
            x11.XRaiseWindow(display, window_id)
            x11.XSetInputFocus(display, window_id, 1, 0)  # RevertToPointerRoot
            x11.XFlush(display)
        except Exception:
            pass

    def poll_events(self):
        """Return ``(quit_requested, key_events)``."""
        quit_requested = False
        keys = []
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                quit_requested = True
            elif event.type == pygame.KEYDOWN:
                keys.append(event)
        return quit_requested, keys

    def flip(self):
        pygame.display.flip()

    def close(self):
        pygame.display.quit()
        pygame.quit()


__all__ = ["Display", "LANE_LINE", "PURPLE_LIGHT"]
