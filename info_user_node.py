#!/usr/bin/env python3
"""INFO_USER_NODE - player profiles: storage + publication.

Responsibilities (assignment section "1. Node INFO_USER_NODE"):

* obtain the player information (name, username, age) - typed in the game
  window, or in this terminal with ``~terminal_mode:=true``;
* validate it and store it inside this node's class (no global variables);
* publish it on ``/user_information`` with the custom message
  ``robotinfo_msgs/GameUserMsg`` for **both** ``game_node`` and ``result_game_node``.

The profile also goes into the SQLite file (``robot_info.storage``) so the player
selection screen can offer previous players and so the results can be linked to
a player id.

Service used by ``game_node``:
    /info_user_node/submit_profile   (std_srvs/Trigger)
    parameters: /info_user_node/profile/{player_id,name,username,age}
"""

import rospy
from std_srvs.srv import Trigger, TriggerResponse

from robotinfo_msgs.msg import GameUserMsg

from robot_info.storage import Storage


class InfoUserNode:
    """Validates the profile, stores it and publishes it."""

    TOPIC = "/user_information"
    SERVICE = "/info_user_node/submit_profile"
    PARAM_ROOT = "/info_user_node/profile"

    def __init__(self):
        self.name = ""
        self.username = ""
        self.age = 0
        self.player_id = -1
        self.storage = Storage(rospy.get_param("~db_path", None))
        self.publisher = rospy.Publisher(self.TOPIC, GameUserMsg,
                                        queue_size=10, latch=True)
        self.service = rospy.Service(self.SERVICE, Trigger, self.handle_submit)
        players, results = self.storage.counts()
        rospy.loginfo("Database ready at %s (%d players, %d results).",
                      self.storage.path, players, results)

    # ------------------------------------------------------------ validation
    @staticmethod
    def name_error(value):
        return None if value.strip() and len(value) <= 60 else "err_name"

    @staticmethod
    def username_error(value):
        if not value.strip() or len(value) > 30:
            return "err_username"
        return "err_username" if (" " in value or "\t" in value) else None

    @staticmethod
    def age_error(value):
        try:
            age = int(value)
        except (TypeError, ValueError):
            return "err_age"
        return None if 1 <= age <= 120 else "err_age"

    def profile_error(self, name, username, age_text):
        return (self.name_error(name) or self.username_error(username)
                or self.age_error(age_text))

    # ------------------------------------------------------------- publishing
    def publish_profile(self):
        message = GameUserMsg()
        message.name = self.name
        message.username = self.username
        message.age = int(self.age)
        self.publisher.publish(message)
        rospy.loginfo("Published GameUserMsg(name='%s', username='%s', age=%d, "
                      "player_id=%d) on %s for game_node and result_game_node.",
                      message.name, message.username, message.age,
                      self.player_id, self.TOPIC)

    def store(self, name, username, age_text):
        self.name = name.strip()
        self.username = username.strip()
        self.age = int(age_text)
        rospy.loginfo("Player information received -> name='%s' username='%s' age=%d",
                      self.name, self.username, self.age)

    # -------------------------------------------------- service (game window)
    def handle_submit(self, _request):
        player_id = int(rospy.get_param(self.PARAM_ROOT + "/player_id", -1))
        if player_id >= 0:
            player = self.storage.get_player(player_id)
            if player is None:
                rospy.logwarn("Player id %d is not in the database.", player_id)
                return TriggerResponse(success=False, message="err_player")
            self.store(player["name"], player["username"], player["age"])
            self.player_id = player["id"]
            rospy.loginfo("Existing player #%d selected from the database.",
                          self.player_id)
            self.publish_profile()
            return TriggerResponse(success=True, message=player["username"])

        name = str(rospy.get_param(self.PARAM_ROOT + "/name", ""))
        username = str(rospy.get_param(self.PARAM_ROOT + "/username", ""))
        age_text = str(rospy.get_param(self.PARAM_ROOT + "/age", "")).strip()
        rospy.loginfo("New profile from the game window: name='%s', username='%s', "
                      "age='%s'", name, username, age_text)
        code = self.profile_error(name, username, age_text)
        if code:
            rospy.logwarn("Profile rejected (%s).", code)
            return TriggerResponse(success=False, message=code)

        self.store(name, username, age_text)
        player = self.storage.add_player(self.name, self.username, self.age)
        self.player_id = player["id"] if player else -1
        rospy.loginfo("Player stored as #%s in %s.", self.player_id, self.storage.path)
        self.publish_profile()
        return TriggerResponse(success=True, message=self.username)

    # ------------------------------------------------------- terminal fallback
    def run_terminal_mode(self):
        rospy.loginfo("Requesting the player information in this terminal.")
        self.name = self._ask("Player full name : ", self.name_error)
        self.username = self._ask("Username         : ", self.username_error)
        age_text = self._ask("Age              : ", self.age_error)
        if self.profile_error(self.name, self.username, age_text):
            rospy.logerr("Invalid profile: nothing was published.")
            rospy.signal_shutdown("invalid profile")
            return
        self.age = int(age_text)
        player = self.storage.add_player(self.name.strip(), self.username.strip(),
                                         self.age)
        self.player_id = player["id"] if player else -1
        rospy.loginfo("Player information received -> name='%s' username='%s' age=%d",
                      self.name, self.username, self.age)
        self.publish_profile()
        # stay alive so the latched message can reach game_node when it starts
        rospy.spin()

    def _ask(self, prompt, validator):
        while not rospy.is_shutdown():
            try:
                value = input(prompt).strip()
            except EOFError:
                rospy.signal_shutdown("stdin closed")
                return ""
            code = validator(value)
            if code is None:
                return value
            rospy.logwarn("Invalid input (%s).", code)
        return ""

    # -------------------------------------------------------- command line use
    def publish_from_parameters(self):
        name = str(rospy.get_param("~name", "")).strip()
        username = str(rospy.get_param("~username", "")).strip()
        age_text = str(rospy.get_param("~age", "")).strip()
        if self.profile_error(name, username, age_text):
            return False
        self.store(name, username, age_text)
        player = self.storage.add_player(self.name, self.username, self.age)
        self.player_id = player["id"] if player else -1
        rospy.loginfo("Using the profile given on the command line (player #%s).",
                      self.player_id)
        self.publish_profile()
        return True

    def run(self):
        rospy.loginfo("info_user_node ready: waiting for the player chosen or typed "
                      "in the game window (service %s).", self.SERVICE)
        rospy.spin()


def main():
    rospy.init_node("info_user_node")
    node = InfoUserNode()
    if rospy.get_param("~terminal_mode", False):
        node.run_terminal_mode()
        return
    node.publish_from_parameters()
    node.run()


if __name__ == "__main__":
    main()
