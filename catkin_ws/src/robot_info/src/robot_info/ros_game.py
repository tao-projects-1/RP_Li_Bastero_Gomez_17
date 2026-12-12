"""Adapter between the original game and the ROS nodes.

``ddr.py`` keeps the code of ``game.py`` (gameplay, balance and original
screens untouched; only the constructor accepts an already open window).
This class adds the setup screens required by the ROS workflow, without
changing a single rule of the game:

    language menu  ->  player selection (existing players or "new player")
                   ->  profile form (only for a new player)
                   ->  Welcome -> Game -> Final  ->  ENTER: play again

It also decides where the arrow keys come from: the window while the setup
screens are open, ``/keyboard_control`` during the game (``control_node``), and
the window again as a fallback if ``control_node`` is not running.
"""

import time

import pygame

from .ddr import (LANG_OPTIONS, STATE_GAME_OVER, STATE_LANGUAGE, STATE_PLAYING,
                  STATE_WELCOME, TEXTS, Game)

#: /keyboard_control value -> original DDR Bomb lane (0 left, 1 down, 2 up, 3 right)
COMMAND_TO_LANE = {"LEFT": 0, "DOWN": 1, "UP": 2, "RIGHT": 3}
LANE_TO_COMMAND = {0: "LEFT", 1: "DOWN", 2: "UP", 3: "RIGHT"}

KEY_TO_COMMAND = {
    pygame.K_LEFT: "LEFT",
    pygame.K_RIGHT: "RIGHT",
    pygame.K_UP: "UP",
    pygame.K_DOWN: "DOWN",
}


class RosDdrGame(Game):
    """Original game + language menu, player selection and profile form."""

    UI_MENU = "menu"
    UI_SELECT = "select"
    UI_FORM = "form"

    FORM_LIMITS = (60, 30, 3)

    DIFFICULTY_PROFILES = {
        "easy": {"speed": 0.75, "interval": 1.30, "bomb": 0.60},
        "medium": {"speed": 1.00, "interval": 1.00, "bomb": 1.00},
        "hard": {"speed": 1.35, "interval": 0.72, "bomb": 1.40},
    }

    PLAYER_COLORS = {
        1: ("Red", (220, 50, 65), (255, 130, 140), (100, 20, 28)),
        2: ("Purple", (150, 60, 230), (205, 140, 255), (60, 15, 90)),
        3: ("Blue", (55, 125, 240), (130, 190, 255), (20, 45, 105)),
    }

    def __init__(self, language="en", language_menu=True):
        self.player_name = ""
        self.player_username = ""
        self.player_age = 0

        self.difficulty = "medium"
        self.player_color_code = 2
        self.perfect_hits = 0
        self.good_hits = 0
        self.bombs_dodged = 0
        self.misses = 0
        self.bomb_hits = 0

        self.ui = self.UI_MENU if language_menu else self.UI_SELECT
        self.players = []
        self.select_index = 0
        self.form_values = ["", "", ""]
        self.form_index = 0
        self.form_error = ""
        self.form_note = ""

        self.ros_input_active = False
        self.fallback_moves = 0
        self._recent = {"window": None, "ros": None}
        self._dedup_seconds = 0.15

        # Reuse the window created by ``Display`` instead of opening another one
        screen = None
        if pygame.get_init() and pygame.display.get_init():
            screen = pygame.display.get_surface()
        super().__init__(screen=screen)
        self.set_player_color(2)
        self.lang = language if language in TEXTS else "en"
        self.state = STATE_LANGUAGE if language_menu else STATE_WELCOME

    def reset(self):
        super().reset()
        self.perfect_hits = 0
        self.good_hits = 0
        self.bombs_dodged = 0
        self.misses = 0
        self.bomb_hits = 0

    def set_difficulty(self, difficulty):
        """Update the difficulty profile if valid."""
        key = str(difficulty).strip().lower()
        if key not in self.DIFFICULTY_PROFILES:
            return False
        self.difficulty = key
        return True

    def set_player_color(self, color_code):
        """Update player avatar and target-arrow color (1=Red, 2=Purple, 3=Blue)."""
        try:
            code = int(color_code)
        except (TypeError, ValueError):
            return None
        spec = self.PLAYER_COLORS.get(code)
        if spec is None:
            return None
        name, body, light, dark = spec
        self.player_color_code = code
        self.player_color = body
        self.player_color_light = light
        self.player_color_dark = dark
        return name

    def fall_speed(self):
        mult = self.DIFFICULTY_PROFILES[self.difficulty]["speed"]
        return min(super().fall_speed() * mult, 960.0)

    def spawn_interval(self):
        mult = self.DIFFICULTY_PROFILES[self.difficulty]["interval"]
        return max(0.20, super().spawn_interval() * mult)

    def bomb_chance(self):
        mult = self.DIFFICULTY_PROFILES[self.difficulty]["bomb"]
        return min(max(super().bomb_chance() * mult, 0.05), 0.45)

    def press_lane(self, lane):
        prev_resolved = self.resolved
        prev_state = self.state
        super().press_lane(lane)
        if self.resolved > prev_resolved:
            if self.feedback_text == self.t("feedback_perfect"):
                self.perfect_hits += 1
            else:
                self.good_hits += 1
        elif (self.state == STATE_GAME_OVER and prev_state != STATE_GAME_OVER
              and self.death_reason_key == "reason_bomb"):
            self.bomb_hits += 1

    def update(self, dt):
        prev_lives = self.lives
        prev_resolved = self.resolved
        super().update(dt)
        new_misses = max(0, prev_lives - self.lives)
        new_resolved = max(0, self.resolved - prev_resolved)
        new_dodged = max(0, new_resolved - new_misses)
        self.misses += new_misses
        self.bombs_dodged += new_dodged

    def score_percentage(self):
        """Return the player's current round accuracy as an integer percentage (0..100)."""
        total_events = (self.perfect_hits + self.good_hits
                        + self.bombs_dodged + self.misses + self.bomb_hits)
        if total_events <= 0:
            return 0
        weighted_hits = (100 * self.perfect_hits
                         + 50 * self.good_hits
                         + 100 * self.bombs_dodged)
        return int(round(weighted_hits / float(total_events)))

    # ------------------------------------------------------------ player data
    def set_players(self, players):
        self.players = list(players)
        self.select_index = min(self.select_index, max(0, len(self.players)))

    def selected_player(self):
        """Return the highlighted player, or ``None`` for the "new player" row."""
        if self.select_index >= len(self.players):
            return None
        return self.players[self.select_index]

    def set_profile(self, name, username, age):
        self.player_name = name
        self.player_username = username
        self.player_age = age

    def clear_form(self):
        self.form_values = ["", "", ""]
        self.form_index = 0
        self.form_error = ""
        self.form_note = ""

    def validate_form(self):
        name, username, age_text = self.form_values
        if not name.strip():
            return "err_name"
        if not username.strip() or " " in username or "\t" in username:
            return "err_username"
        try:
            age = int(age_text)
        except (TypeError, ValueError):
            return "err_age"
        return None if 1 <= age <= 120 else "err_age"

    # ---------------------------------------------------------------- screens
    def open_menu(self):
        self.ui = self.UI_MENU
        self.state = STATE_LANGUAGE

    def open_selection(self):
        self.ui = self.UI_SELECT
        self.select_index = 0

    def open_form(self):
        self.ui = self.UI_FORM
        self.clear_form()

    def show_welcome(self):
        self.ui = None
        self.state = STATE_WELCOME

    def start_game(self):
        self.ui = None
        self.reset()
        self.state = STATE_PLAYING

    def is_game_over(self):
        return self.state == STATE_GAME_OVER

    def back_to_selection(self):
        """After the Final screen: allow another round."""
        self.open_selection()

    # ------------------------------------------------------------------ input
    def note_command(self, source, command):
        self._recent[source] = (command, time.time())

    def is_twin(self, source, command):
        """True when the *other* source just handled the same arrow key."""
        other = "ros" if source == "window" else "window"
        last = self._recent.get(other)
        if last is None or last[0] != command:
            return False
        if (time.time() - last[1]) > self._dedup_seconds:
            return False
        self._recent[other] = None
        return True

    def handle_keys(self, key_events):
        """Route the keys typed in the window.  Returns one action string."""
        action = None
        for event in key_events:
            # ESC always quits (except in the form, where it clears the field)
            if event.key == pygame.K_ESCAPE and self.ui != self.UI_FORM:
                return "quit"
            new_action = None
            if self.ui == self.UI_MENU:
                new_action = self._menu_key(event)
            elif self.ui == self.UI_SELECT:
                new_action = self._select_key(event)
            elif self.ui == self.UI_FORM:
                new_action = self._form_key(event)
            elif self.state == STATE_PLAYING and not self.ros_input_active:
                new_action = self._game_key(event)
            elif self.state == STATE_GAME_OVER:
                new_action = self._final_key(event)
            if new_action:
                action = new_action
            if action == "quit":
                return action
        return action

    def _menu_key(self, event):
        command = {pygame.K_UP: "UP", pygame.K_w: "UP",
                   pygame.K_DOWN: "DOWN", pygame.K_s: "DOWN"}.get(event.key)
        if command:
            # the same physical key may also reach control_node (X11/pynput
            # backends): apply it as a *window* command so the dedup works
            return self.apply_ros_command(command, source="window")
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE,
                         pygame.K_RIGHT):
            return self.confirm_language()
        if event.key == pygame.K_ESCAPE:
            return "quit"
        return None

    def _select_key(self, event):
        total = len(self.players) + 1          # +1 = "new player"
        command = {pygame.K_UP: "UP", pygame.K_w: "UP",
                   pygame.K_DOWN: "DOWN", pygame.K_s: "DOWN"}.get(event.key)
        if command:
            if self.is_twin("window", command):
                return None
            self.note_command("window", command)
            step = -1 if command == "UP" else 1
            self.select_index = (self.select_index + step) % total
            return "select_move"
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE,
                         pygame.K_RIGHT):
            return "select_confirm"
        if event.key == pygame.K_ESCAPE:
            return "quit"
        return None

    def _form_key(self, event):
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER):
            self.form_error = ""
            if self.form_index < len(self.form_values) - 1:
                self.form_index += 1
                return "form_next"
            return "form_submit"
        if event.key in (pygame.K_TAB, pygame.K_DOWN):
            self.form_index = (self.form_index + 1) % len(self.form_values)
            return "form_switch"
        if event.key == pygame.K_UP:
            self.form_index = (self.form_index - 1) % len(self.form_values)
            return "form_switch"
        if event.key == pygame.K_BACKSPACE:
            self.form_values[self.form_index] = self.form_values[self.form_index][:-1]
            return "form_backspace"
        if event.key == pygame.K_ESCAPE:
            self.form_values[self.form_index] = ""
            return "form_clear"

        char = event.unicode or ""
        if len(char) != 1 or not char.isprintable():
            return None
        if self.form_index == 2 and not char.isdigit():
            return None
        if len(self.form_values[self.form_index]) >= self.FORM_LIMITS[self.form_index]:
            return None
        self.form_values[self.form_index] += char
        return "form_typed"

    def _game_key(self, event):
        command = KEY_TO_COMMAND.get(event.key)
        if command is None:
            return "quit" if event.key == pygame.K_ESCAPE else None
        if self.is_twin("window", command):
            return None
        self.note_command("window", command)
        self.fallback_moves += 1
        self.press_lane(COMMAND_TO_LANE[command])
        return "fallback_" + command

    def _final_key(self, event):
        if event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
            return "play_again"
        if event.key == pygame.K_ESCAPE:
            return "quit"
        return None

    # -------------------------------------------------------------- ROS input
    def confirm_language(self):
        self.lang = LANG_OPTIONS[self.selected_lang_idx][1]
        self.open_selection()
        return "language_confirmed"

    def apply_ros_command(self, command, source="ros"):
        """Apply one /keyboard_control command (control_node, or the window)."""
        if command not in COMMAND_TO_LANE:
            return "invalid"
        if self.is_twin(source, command):
            return "dedup"
        self.note_command(source, command)

        if self.ui == self.UI_MENU:
            if command == "UP":
                self.selected_lang_idx = (self.selected_lang_idx - 1) % len(LANG_OPTIONS)
                return "menu_select"
            if command == "DOWN":
                self.selected_lang_idx = (self.selected_lang_idx + 1) % len(LANG_OPTIONS)
                return "menu_select"
            if command == "RIGHT":
                return self.confirm_language()
            return "menu_ignored"

        if self.ui == self.UI_SELECT:
            total = len(self.players) + 1
            if command == "UP":
                self.select_index = (self.select_index - 1) % total
                return "select_move"
            if command == "DOWN":
                self.select_index = (self.select_index + 1) % total
                return "select_move"
            if command == "RIGHT":
                return "select_confirm"
            return "select_ignored"

        if self.ui == self.UI_FORM:
            return "form_ignored"

        if self.state == STATE_PLAYING:
            self.ros_input_active = True
            self.press_lane(COMMAND_TO_LANE[command])
            return "lane_{}".format(COMMAND_TO_LANE[command])
        return "ignored"
