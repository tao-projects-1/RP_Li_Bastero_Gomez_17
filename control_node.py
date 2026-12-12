#!/usr/bin/env python3
"""CONTROL_NODE - keyboard capture only (ROS1, final Part I).

This node is "responsible only for keyboard input" (assignment section
"3. Node CONTROL_NODE"): it detects the arrow keys and publishes the matching
movement command as ``std_msgs/String`` on ``/keyboard_control``.

Convention required by the assignment: descriptive strings written entirely in
capital letters -> ``RIGHT``, ``LEFT``, ``UP``, ``DOWN``.

Two backends are available:

``termios`` (default)  reads the arrow keys from this terminal, no extra
                       dependencies.  The terminal running this node must have
                       the focus when the keys are pressed.
``pynput``             global keyboard hook, works while the pygame window has
                       the focus, requires ``pip install pynput``.

Usage::

    rosrun robot_info control_node.py                 # termios backend
    rosrun robot_info control_node.py _backend:=pynput
"""

import ctypes
import ctypes.util
import os
import select
import sys
import termios
import time
import tty

import rospy
from std_msgs.msg import String


class ControlNode:
    """Publishes the arrow keys pressed by the user.  Nothing else."""

    TOPIC = "/keyboard_control"
    ESC = b"\x1b"

    #: Movement commands accepted by game_node (assignment convention:
    #: descriptive strings written entirely in capital letters).
    COMMANDS = ("LEFT", "RIGHT", "UP", "DOWN")

    #: ANSI escape sequences sent by the arrow keys in a terminal.
    KEY_SEQUENCES = {
        b"\x1b[D": "LEFT",
        b"\x1b[C": "RIGHT",
        b"\x1b[A": "UP",
        b"\x1b[B": "DOWN",
    }

    READ_TIMEOUT = 0.1
    SEQUENCE_TIMEOUT = 0.02

    def __init__(self):
        self.publisher = rospy.Publisher(self.TOPIC, String, queue_size=10)
        self.backend = str(rospy.get_param("~backend", "auto")).lower()
        self.published = 0

    # ------------------------------------------------------------- publishing
    def publish_command(self, command):
        self.publisher.publish(String(data=command))
        self.published += 1
        # hot path: keep it out of /rosout (XML-RPC) or input lag appears
        rospy.logdebug(
            "Published movement command '%s' on %s (std_msgs/String).",
            command,
            self.TOPIC,
        )
        rospy.loginfo_throttle(
            30.0,
            "control_node is alive: %d movement command(s) published on %s.",
            self.published,
            self.TOPIC,
        )

    # -------------------------------------------------------- termios backend
    def _read_key(self, fd):
        """Return one raw key sequence (or ``None`` if nothing was pressed)."""
        ready, _, _ = select.select([fd], [], [], self.READ_TIMEOUT)
        if not ready:
            return None
        data = os.read(fd, 1)
        if data != self.ESC:
            return data
        # Arrow keys start with ESC; collect the rest of the ANSI sequence.
        while len(data) < 3:
            ready, _, _ = select.select([fd], [], [], self.SEQUENCE_TIMEOUT)
            if not ready:
                break
            data += os.read(fd, 1)
        return data

    def run_termios(self):
        if not sys.stdin.isatty():
            rospy.logfatal(
                "control_node needs an interactive terminal (stdin is not a TTY). "
                "Run it in its own terminal or use _backend:=pynput."
            )
            rospy.signal_shutdown("stdin is not a TTY")
            return

        fd = sys.stdin.fileno()
        original = termios.tcgetattr(fd)
        rospy.loginfo(
            "Reading arrow keys from this terminal. Keep THIS terminal focused "
            "while playing. Press ESC (or Ctrl-C) to stop control_node."
        )
        try:
            tty.setcbreak(fd)
            while not rospy.is_shutdown():
                sequence = self._read_key(fd)
                if not sequence:
                    continue
                if sequence == self.ESC:
                    rospy.loginfo("ESC pressed: stopping control_node.")
                    rospy.signal_shutdown("ESC pressed")
                    break
                command = self.KEY_SEQUENCES.get(sequence)
                if command is None:
                    rospy.logdebug("Ignoring unmapped key sequence %r.", sequence)
                    continue
                self.publish_command(command)
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, original)
            rospy.loginfo(
                "control_node stopped after publishing %d commands.", self.published
            )

    # --------------------------------------------------------- pynput backend
    def run_pynput(self):
        try:
            from pynput import keyboard
        except ImportError:
            rospy.logfatal(
                "The pynput backend requires 'pip install pynput'. "
                "Falling back is not automatic: rerun with _backend:=termios."
            )
            rospy.signal_shutdown("pynput not installed")
            return

        mapping = {
            keyboard.Key.left: "LEFT",
            keyboard.Key.right: "RIGHT",
            keyboard.Key.up: "UP",
            keyboard.Key.down: "DOWN",
        }

        def on_press(key):
            command = mapping.get(key)
            if command is not None and not rospy.is_shutdown():
                self.publish_command(command)

        listener = keyboard.Listener(on_press=on_press)
        listener.start()
        rospy.loginfo("Global keyboard hook active (pynput). Press Ctrl-C to stop.")
        try:
            rospy.spin()
        finally:
            listener.stop()
            rospy.loginfo(
                "control_node stopped after publishing %d commands.", self.published
            )

    # ------------------------------------------------------------- X11 backend
    #: X11 keysyms of the four arrow keys.
    X11_KEYSYMS = {"LEFT": 0xFF51, "UP": 0xFF52, "RIGHT": 0xFF53, "DOWN": 0xFF54}

    def run_x11(self):
        """Global key polling on X11: works whatever window has the focus."""
        library = ctypes.util.find_library("X11") or "libX11.so.6"
        try:
            x11 = ctypes.CDLL(library)
        except OSError:
            rospy.logwarn("libX11 not available; using the terminal backend.")
            self.run_termios()
            return

        x11.XOpenDisplay.restype = ctypes.c_void_p
        x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x11.XKeysymToKeycode.restype = ctypes.c_ubyte
        x11.XKeysymToKeycode.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        x11.XQueryKeymap.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_char)]
        x11.XCloseDisplay.argtypes = [ctypes.c_void_p]

        display = x11.XOpenDisplay(None)
        if not display:
            rospy.logwarn("Cannot open the X display; using the terminal backend.")
            self.run_termios()
            return

        keycodes = {}
        for command, keysym in self.X11_KEYSYMS.items():
            code = int(x11.XKeysymToKeycode(display, keysym))
            if code:
                keycodes[command] = code
        if not keycodes:
            rospy.logwarn("No arrow-key keycodes found; using the terminal backend.")
            x11.XCloseDisplay(display)
            self.run_termios()
            return

        rospy.loginfo("Global keyboard reading active (X11): click the game window "
                      "and press the arrow keys - the terminal needs no focus.")
        state = (ctypes.c_char * 32)()
        pressed = {command: False for command in keycodes}
        try:
            while not rospy.is_shutdown():
                x11.XQueryKeymap(display, state)
                bits = bytes(state)
                for command, code in keycodes.items():
                    is_down = bool(bits[code // 8] & (1 << (code % 8)))
                    if is_down and not pressed[command]:
                        self.publish_command(command)
                    pressed[command] = is_down
                time.sleep(0.008)
        finally:
            x11.XCloseDisplay(display)
            rospy.loginfo("control_node stopped after publishing %d commands.",
                          self.published)

    # ------------------------------------------------------------------- run
    def run(self):
        if self.backend == "auto":
            try:
                import pynput  # noqa: F401

                self.backend = "pynput"
            except ImportError:
                self.backend = "x11" if os.environ.get("DISPLAY") else "termios"
            rospy.loginfo("Keyboard backend selected automatically: %s", self.backend)
        if self.backend == "pynput":
            self.run_pynput()
        elif self.backend == "x11":
            self.run_x11()
        elif self.backend == "termios":
            self.run_termios()
        else:
            rospy.logfatal(
                "Unknown backend '%s'. Use _backend:=auto|x11|termios|pynput.",
                self.backend,
            )
            rospy.signal_shutdown("unknown backend")


def main():
    rospy.init_node("control_node")
    node = ControlNode()
    rospy.loginfo(
        "control_node started: publishing RIGHT/LEFT/UP/DOWN on %s.", node.TOPIC
    )
    node.run()


if __name__ == "__main__":
    main()
