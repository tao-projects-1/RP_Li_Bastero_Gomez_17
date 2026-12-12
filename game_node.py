#!/usr/bin/env python3
"""GAME_NODE - the original DDR Bomb game driven by ROS.

Phases (assignment section "2. Node GAME_NODE"), each one a separate method:

``welcome_phase()``  stores the profile published by ``info_user_node`` and
                     shows the original Welcome screen with the player's name
                     ("Welcome phase started.").
``game_phase()``     runs the game; the arrows published by ``control_node`` on
                     ``/keyboard_control`` are fed into the original
                     ``Game.press_lane()`` ("Game phase started.").
``final_phase()``    detects the end of the game, calculates the score and
                     publishes it on ``/result_information`` as
                     ``std_msgs/Int64`` ("Final phase reached, calculating
                     score.").

Setup screens (drawn by this node, before the phases): language menu, player
selection (SQLite) and the profile form.  After the Final screen, ENTER starts
another round (player selection again) until the window is closed or ESC.
"""

import os
import random
import threading
import traceback

import pygame
import rospy
from std_msgs.msg import Int64, String
from std_srvs.srv import Trigger

from robotinfo_msgs.msg import GameUserMsg
from robotinfo_msgs.srv import (GetUserScore, GetUserScoreResponse,
                           SetGameDifficulty, SetGameDifficultyResponse)

from robot_info.display import Display
from robot_info.renderer import Renderer
from robot_info.ros_game import COMMAND_TO_LANE, LANE_TO_COMMAND, RosDdrGame
from robot_info.storage import Storage


class GameNode:
    """ROS shell around the unchanged DDR Bomb game."""

    PHASE_SETUP = "SETUP"
    PHASE_WELCOME = "WELCOME"
    PHASE_GAME = "GAME"
    PHASE_FINAL = "FINAL"

    USER_TOPIC = "/user_information"
    CONTROL_TOPIC = "/keyboard_control"
    RESULT_TOPIC = "/result_information"
    PROFILE_SERVICE = "/info_user_node/submit_profile"
    PROFILE_PARAMS = "/info_user_node/profile"
    USER_SCORE_SERVICE = "/user_score"
    DIFFICULTY_SERVICE = "/difficulty"
    PARAM_USER_NAME = "/user_name"
    PARAM_PLAYER_COLOR = "/change_player_color"
    PARAM_SCREEN = "/screen_param"
    VALID_DIFFICULTIES = ("easy", "medium", "hard")
    VALID_COLORS = {1: "Red", 2: "Purple", 3: "Blue"}

    def __init__(self):
        self.language = str(rospy.get_param("~language", "en"))
        self.language_menu = bool(rospy.get_param("~language_menu", True))
        self.welcome_seconds = float(rospy.get_param("~welcome_seconds", 3.0))
        self.fps = max(10, int(rospy.get_param("~fps", 60)))
        self.screenshot_dir = str(rospy.get_param("~screenshot_dir", "")).strip()
        seed = int(rospy.get_param("~seed", 0))
        if seed > 0:
            random.seed(seed)

        self.phase = self.PHASE_SETUP
        self.final_score = 0
        self.final_score_pct = 0
        self.final_stats = None
        self.rounds = 0
        self.score_published = False
        self.external_profile = False
        self.welcome_deadline = None
        self.last_tick = rospy.Time.now()
        self.screenshots_taken = set()
        self.players = []
        self.user_scores = {}
        self.player_color_code = 2
        if self.screenshot_dir:
            os.makedirs(self.screenshot_dir, exist_ok=True)

        # rospy callbacks run in their own threads: one lock for all game state
        self.lock = threading.RLock()

        self.storage = Storage(rospy.get_param("~db_path", None))
        self.display = Display()
        self.renderer = Renderer(self.display)
        self.game = RosDdrGame(language=self.language,
                               language_menu=self.language_menu)
        self.reload_players()

        self.result_publisher = rospy.Publisher(self.RESULT_TOPIC, Int64,
                                               queue_size=1, latch=True)
        self.user_subscriber = rospy.Subscriber(self.USER_TOPIC, GameUserMsg,
                                               self.user_information_callback,
                                               queue_size=10)
        self.control_subscriber = rospy.Subscriber(self.CONTROL_TOPIC, String,
                                                  self.keyboard_callback,
                                                  queue_size=10)

        rospy.set_param(self.PARAM_USER_NAME, "")
        initial_color = self._parse_color_code(
            rospy.get_param(self.PARAM_PLAYER_COLOR, 2)
        )
        if initial_color is not None:
            self.player_color_code = initial_color
        self.game.set_player_color(self.player_color_code)
        rospy.set_param(self.PARAM_PLAYER_COLOR, int(self.player_color_code))
        self.set_screen_param("phase1")

        self.user_score_service = rospy.Service(self.USER_SCORE_SERVICE,
                                                GetUserScore,
                                                self.handle_user_score)
        self.difficulty_service = rospy.Service(self.DIFFICULTY_SERVICE,
                                                SetGameDifficulty,
                                                self.handle_difficulty)
        self.param_timer = rospy.Timer(rospy.Duration(0.25),
                                       self.poll_parameters)
        self.timer = rospy.Timer(rospy.Duration(1.0 / float(self.fps)), self.loop)

        rospy.loginfo("game_node started (phase %s, %d player(s) in the database). "
                      "Subscribed to %s and %s; publishing %s; services %s and %s.",
                      self.phase, len(self.players), self.USER_TOPIC,
                      self.CONTROL_TOPIC, self.RESULT_TOPIC,
                      self.USER_SCORE_SERVICE, self.DIFFICULTY_SERVICE)

    # ------------------------------------------------------------- parameters
    def screen_phase(self):
        """Map internal phase state to ROS parameter value ('phase1'/'phase2'/'phase3')."""
        if self.phase in (self.PHASE_SETUP, self.PHASE_WELCOME):
            return "phase1"
        if self.phase == self.PHASE_GAME:
            return "phase2"
        return "phase3"

    def set_screen_param(self, phase_value):
        rospy.set_param(self.PARAM_SCREEN, phase_value)
        rospy.loginfo("Parameter %s set to '%s'.", self.PARAM_SCREEN, phase_value)

    def set_user_name_param(self, name, username=""):
        value = (name or username or "").strip()
        rospy.set_param(self.PARAM_USER_NAME, value)

    def _parse_color_code(self, raw_value):
        try:
            code = int(raw_value)
        except (TypeError, ValueError):
            return None
        return code if code in self.VALID_COLORS else None

    def poll_parameters(self, _event):
        raw_color = rospy.get_param(self.PARAM_PLAYER_COLOR,
                                    self.player_color_code)
        code = self._parse_color_code(raw_color)
        if code is None:
            rospy.logwarn_throttle(
                5.0,
                "Invalid %s=%r (valid: 1=Red, 2=Purple, 3=Blue).",
                self.PARAM_PLAYER_COLOR,
                raw_color,
            )
            return
        if code != self.player_color_code:
            with self.lock:
                self.player_color_code = code
                color_name = self.game.set_player_color(code)
            rospy.loginfo("Player color updated via %s=%d (%s).",
                          self.PARAM_PLAYER_COLOR, code, color_name)

    # --------------------------------------------------------------- services
    def handle_user_score(self, request):
        username = request.username.strip()
        with self.lock:
            if (username and username == self.game.player_username
                    and self.phase == self.PHASE_GAME):
                score_pct = self.game.score_percentage()
            elif username in self.user_scores:
                score_pct = self.user_scores[username]
            elif username and self.storage.count_results(username) > 0:
                best = self.storage.best_score(username)
                top = self.storage.ranking(limit=1)
                if top and top[0]["best"] > 0:
                    score_pct = int(round(100.0 * best / float(top[0]["best"])))
                else:
                    score_pct = 0
            else:
                rospy.logwarn("Service %s: no score recorded yet for '%s'.",
                              self.USER_SCORE_SERVICE, username)
                score_pct = 0
        rospy.loginfo("Service %s called for username='%s' -> %d%%.",
                      self.USER_SCORE_SERVICE, username, score_pct)
        return GetUserScoreResponse(score=int(score_pct))

    def handle_difficulty(self, request):
        requested = request.change_difficulty.strip().lower()
        with self.lock:
            current_phase = self.screen_phase()
            if current_phase != "phase1":
                rospy.logwarn("Service %s rejected '%s': game is in %s (only allowed in phase1).",
                              self.DIFFICULTY_SERVICE, requested, current_phase)
                return SetGameDifficultyResponse(success=False)
            if requested not in self.VALID_DIFFICULTIES:
                rospy.logwarn("Service %s rejected '%s': expected one of %s.",
                              self.DIFFICULTY_SERVICE, requested,
                              ", ".join(self.VALID_DIFFICULTIES))
                return SetGameDifficultyResponse(success=False)
            self.game.set_difficulty(requested)
        rospy.loginfo("Game difficulty changed to '%s' during %s.",
                      requested, current_phase)
        return SetGameDifficultyResponse(success=True)

    # ------------------------------------------------------------ player list
    def reload_players(self):
        self.players = self.storage.list_players()
        self.game.set_players(self.players)
        rospy.loginfo("Player list refreshed: %d player(s).", len(self.players))

    # -------------------------------------------------------------- callbacks
    def user_information_callback(self, msg):
        rospy.loginfo("Received player information from %s: name='%s', "
                      "username='%s', age=%d",
                      self.USER_TOPIC, msg.name, msg.username, msg.age)
        with self.lock:
            if self.phase != self.PHASE_SETUP:
                # published by our own submit_profile(): the welcome phase is
                # already started (or the game is running), nothing to do
                return
            if self.game.ui == RosDdrGame.UI_FORM:
                return        # the player is typing a profile: do not steal the screen
            # profile coming from outside (terminal / command line): store it and
            # skip the window input, as the assignment's welcome_phase() requires
            self.game.set_profile(msg.name, msg.username, msg.age)
            self.set_user_name_param(msg.name, msg.username)
            self.reload_players()
            self.external_profile = True
            if not self.language_menu:
                self.external_profile = False
                self.start_welcome_phase()
            else:
                rospy.loginfo("Profile stored; the welcome phase starts after "
                              "the language is chosen.")

    def keyboard_callback(self, msg):
        command = msg.data.strip() if msg.data else ""
        if command not in COMMAND_TO_LANE:
            rospy.logwarn("Ignoring invalid movement command %r on %s.",
                          msg.data, self.CONTROL_TOPIC)
            return
        with self.lock:
            self.handle_action(self.game.apply_ros_command(command))

    def handle_action(self, action):
        """React to one action returned by the game (window or control_node)."""
        if action is None:
            return
        if action.startswith("lane_"):
            lane = int(action.split("_")[1])
            rospy.logdebug("Command -> lane %d (%s) sent to the game.",
                           lane, LANE_TO_COMMAND[lane])
        elif action == "language_confirmed":
            rospy.loginfo("Language set to '%s'.", self.game.lang)
            if self.external_profile:
                self.external_profile = False
                self.start_welcome_phase()
        elif action == "select_confirm":
            self.choose_player()
        elif action in ("menu_select", "select_move"):
            rospy.logdebug("Menu selection moved.")

    # ----------------------------------------------------------- player setup
    def choose_player(self):
        player = self.game.selected_player()
        if player is None:
            rospy.loginfo("NEW PLAYER selected: type the profile in the game window.")
            self.game.open_form()
            return
        rospy.loginfo("Existing player selected: #%d %s", player["id"], player["name"])
        if self.submit_profile(player_id=player["id"]):
            self.game.set_profile(player["name"], player["username"], player["age"])
            self.set_user_name_param(player["name"], player["username"])
            self.start_welcome_phase()

    def submit_profile(self, player_id=None):
        if player_id is None:
            code = self.game.validate_form()
            if code:
                self.game.form_error = code
                self.game.form_note = ""
                rospy.logwarn("Form not sent: %s", code)
                return False
            name, username, age_text = self.game.form_values
            params = {"player_id": -1, "name": name, "username": username,
                      "age": age_text}
        else:
            params = {"player_id": player_id}

        self.game.form_note = "sending"
        rospy.loginfo("Sending the profile to %s ...", self.PROFILE_SERVICE)
        try:
            for key, value in params.items():
                rospy.set_param(self.PROFILE_PARAMS + "/" + key, value)
            rospy.wait_for_service(self.PROFILE_SERVICE, timeout=5.0)
            response = rospy.ServiceProxy(self.PROFILE_SERVICE, Trigger)()
        except (rospy.ROSException, rospy.ServiceException) as error:
            rospy.logerr("Cannot reach %s: %s", self.PROFILE_SERVICE, error)
            self.game.form_error = "err_service"
            self.game.form_note = ""
            return False

        if not response.success:
            rospy.logwarn("info_user_node rejected the profile: %s", response.message)
            self.game.form_error = response.message or "err_name"
            self.game.form_note = ""
            return False

        self.game.form_error = ""
        self.game.form_note = ""
        self.reload_players()
        return True

    # ---------------------------------------------------------------- phases
    def start_welcome_phase(self):
        self.phase = self.PHASE_WELCOME
        self.set_screen_param("phase1")
        self.set_user_name_param(self.game.player_name, self.game.player_username)
        self.score_published = False
        self.game.show_welcome()
        self.welcome_deadline = rospy.Time.now() + rospy.Duration(self.welcome_seconds)
        rospy.loginfo("Welcome phase started.")
        rospy.loginfo("Hello, %s! Player '%s' (age %s) stored in game_node.",
                      self.game.player_name, self.game.player_username,
                      self.game.player_age)

    def game_phase(self):
        self.phase = self.PHASE_GAME
        self.set_screen_param("phase2")
        self.welcome_deadline = None
        self.game.start_game()
        self.game.ros_input_active = self.control_subscriber.get_num_connections() > 0
        if not self.game.ros_input_active:
            rospy.logwarn("control_node is not connected: the game window reads "
                          "the arrow keys itself.")
        rospy.loginfo("Game phase started.")
        rospy.loginfo("Lanes: LEFT=0, DOWN=1, UP=2, RIGHT=3 (original DDR Bomb layout).")

    def final_phase(self):
        if self.phase == self.PHASE_FINAL:
            return
        self.phase = self.PHASE_FINAL
        self.set_screen_param("phase3")
        rospy.loginfo("Final phase reached, calculating score.")
        self.final_score = int(self.game.score)
        self.final_score_pct = int(self.game.score_percentage())
        username = self.game.player_username or "unknown"
        self.user_scores[username] = self.final_score_pct
        try:
            # store the finished game first (full stats), then publish: this way
            # result_game_node sees the updated totals when it receives the score
            self.storage.add_result(username, self.final_score,
                                    level=self.game.level,
                                    max_combo=self.game.max_combo,
                                    reason=self.game.death_reason_key)
            best = self.storage.best_score(username)
            total = self.storage.total_score(username)
            rank, players = self.storage.rank_of(username)
        except Exception as error:                 # never break the final screen
            rospy.logwarn("Could not store the result in SQLite: %s", error)
            best, total, rank, players = self.final_score, self.final_score, 1, 1
        self.final_stats = {"best": best, "total": total,
                            "rank": rank, "players": players}
        rospy.loginfo("Final score: %d (best=%d, total=%d, rank=%d/%d, "
                      "level=%d, max combo=%d, reason=%s)",
                      self.final_score, best, total, rank, players,
                      self.game.level, self.game.max_combo,
                      self.game.death_reason_key)
        if not self.score_published:
            self.result_publisher.publish(Int64(data=self.final_score))
            self.score_published = True
            rospy.loginfo("Published final score %d on %s (std_msgs/Int64) for "
                          "result_game_node.", self.final_score, self.RESULT_TOPIC)
        self.display.grab_focus()      # make sure ENTER reaches the window
        rospy.loginfo("Press ENTER in the game window for another round, ESC to quit.")

    def play_again(self):
        self.rounds += 1
        self.phase = self.PHASE_SETUP
        self.set_screen_param("phase1")
        self.final_score = 0
        self.final_score_pct = 0
        self.final_stats = None
        self.score_published = False
        self.external_profile = False
        self.screenshots_taken.clear()
        self.reload_players()
        self.game.back_to_selection()
        self.display.grab_focus()
        rospy.loginfo("Round %d finished; choose a player for the next round.",
                      self.rounds)

    # ------------------------------------------------------------------- loop
    def loop(self, _event):
        try:
            with self.lock:
                self.tick()
        except Exception:                       # a bad frame must not freeze the game
            rospy.logerr_throttle(5.0, "game_node loop error:\n%s",
                                  traceback.format_exc())

    def tick(self):
        quit_requested, key_events = self.display.poll_events()
        if quit_requested:
            rospy.loginfo("Game window closed; shutting down game_node.")
            rospy.signal_shutdown("window closed")
            return

        action = self.game.handle_keys(key_events)
        if action == "quit":
            rospy.loginfo("ESC pressed: quitting game_node.")
            rospy.signal_shutdown("ESC pressed")
            return
        if action == "form_submit":
            if self.submit_profile(None):
                self.game.set_profile(self.game.form_values[0].strip(),
                                      self.game.form_values[1].strip(),
                                      int(self.game.form_values[2]))
                self.set_user_name_param(self.game.player_name,
                                         self.game.player_username)
                self.start_welcome_phase()
                self.game.clear_form()
        elif action == "play_again":
            self.play_again()
        elif action and action.startswith("fallback_"):
            rospy.logdebug("Window arrow used (control_node silent): %s",
                           action.split("_", 1)[1])
        else:
            self.handle_action(action)

        now = rospy.Time.now()
        dt = min(max((now - self.last_tick).to_sec(), 0.0), 0.05)
        self.last_tick = now

        if self.phase == self.PHASE_GAME:
            # refresh: control_node may start late or crash mid-game
            self.game.ros_input_active = \
                self.control_subscriber.get_num_connections() > 0
        self.game.update(dt)        # keeps every animation alive in all phases
        if (self.phase == self.PHASE_WELCOME and self.welcome_deadline is not None
                and now >= self.welcome_deadline):
            self.game_phase()
        if self.phase == self.PHASE_GAME and self.game.is_game_over():
            self.final_phase()

        self.renderer.render(self.game, self.players, stats=self.final_stats)
        self.save_screenshot()

    def save_screenshot(self):
        if not self.screenshot_dir or self.phase in self.screenshots_taken:
            return
        if self.phase == self.PHASE_GAME and len(self.game.notes) < 3:
            return
        path = "{}/phase_{}.png".format(self.screenshot_dir, self.phase.lower())
        pygame.image.save(self.game.screen, path)
        self.screenshots_taken.add(self.phase)
        rospy.loginfo("Screenshot saved: %s", path)

    def stop(self):
        if getattr(self, "param_timer", None) is not None:
            self.param_timer.shutdown()
        if self.timer is not None:
            self.timer.shutdown()
        self.display.close()
        self.storage.close()
        rospy.loginfo("game_node stopped.")


def main():
    rospy.init_node("game_node")
    node = GameNode()
    rospy.on_shutdown(node.stop)
    rospy.spin()


if __name__ == "__main__":
    main()
