#!/usr/bin/env python3
"""RESULT_GAME_NODE - final result: storage + presentation.

Implements section "4. Node RESULT_GAME_NODE" of the assignment:

1. subscribe to ``/user_information`` (``robotinfo_msgs/GameUserMsg``) and receive the
   player information published by ``info_user_node``;
2. subscribe to ``/result_information`` (``std_msgs/Int64``) and receive the
   final score published by ``game_node``;
3. display a clear final message with the player's username and final score.

Every finished game is stored by ``game_node`` in the SQLite file (it knows the
full stats); this node reads the totals back so the report can show the total
score, the best single game and the player's ranking.
"""

import rospy
from std_msgs.msg import Int64

from robotinfo_msgs.msg import GameUserMsg
from robotinfo_msgs.srv import GetUserScore

from robot_info.storage import Storage


class ResultGameNode:
    """Collects the profile and the score, stores them and prints the result."""

    USER_TOPIC = "/user_information"
    RESULT_TOPIC = "/result_information"
    USER_SCORE_SERVICE = "/user_score"

    def __init__(self):
        self.user_msg = None
        self.final_score = None
        self.reported = False
        self.games = 0
        self.storage = Storage(rospy.get_param("~db_path", None))
        self.score_client = rospy.ServiceProxy(self.USER_SCORE_SERVICE,
                                               GetUserScore)
        self.user_subscriber = rospy.Subscriber(self.USER_TOPIC, GameUserMsg,
                                                self.user_information_callback,
                                                queue_size=10)
        self.result_subscriber = rospy.Subscriber(self.RESULT_TOPIC, Int64,
                                                  self.result_information_callback,
                                                  queue_size=1)
        rospy.loginfo("result_game_node started. Waiting for %s and %s. "
                      "Database: %s", self.USER_TOPIC, self.RESULT_TOPIC,
                      self.storage.path)

    # -------------------------------------------------------------- callbacks
    def user_information_callback(self, msg):
        if (self.user_msg is None
                or (self.user_msg.username, self.user_msg.name)
                != (msg.username, msg.name)):
            self.reported = False
        self.user_msg = msg
        rospy.loginfo("Player information received: name='%s', username='%s', age=%d",
                      msg.name, msg.username, msg.age)
        self.report_if_ready()

    def result_information_callback(self, msg):
        self.final_score = int(msg.data)
        self.reported = False       # every published score starts a new report
        rospy.loginfo("Final score received from %s: %d",
                      self.RESULT_TOPIC, self.final_score)
        self.report_if_ready()

    # ------------------------------------------------------------- reporting
    def request_user_score(self, username):
        """Call /user_score to fetch the player's percentage score."""
        try:
            rospy.wait_for_service(self.USER_SCORE_SERVICE, timeout=3.0)
            response = self.score_client(username=username)
            score_pct = int(response.score)
            rospy.loginfo("Service %s returned %d%% for '%s'.",
                          self.USER_SCORE_SERVICE, score_pct, username)
            return score_pct
        except (rospy.ROSException, rospy.ServiceException) as error:
            rospy.logwarn("Could not call %s for '%s': %s",
                          self.USER_SCORE_SERVICE, username, error)
            return None

    def report_if_ready(self):
        if self.reported or self.user_msg is None or self.final_score is None:
            if self.user_msg is None:
                rospy.loginfo("Still waiting for %s.", self.USER_TOPIC)
            elif self.final_score is None:
                rospy.loginfo("Still waiting for %s.", self.RESULT_TOPIC)
            return
        self.reported = True
        score = self.final_score
        self.final_score = None     # consumed: never report one score twice
        self.games += 1
        score_pct = self.request_user_score(self.user_msg.username)
        score_pct_text = "{}%".format(score_pct) if score_pct is not None else "N/A"
        try:
            best = self.storage.best_score(self.user_msg.username)
            total = self.storage.total_score(self.user_msg.username)
            played = self.storage.count_results(self.user_msg.username)
            rank, players = self.storage.rank_of(self.user_msg.username)
            top = self.storage.ranking(limit=5)
        except Exception as error:                      # never break the delivery
            rospy.logwarn("Could not read the totals from SQLite: %s", error)
            best, total, played = score, score, 1
            rank, players, top = 1, 1, []

        message = "\n".join([
            "=" * 60,
            " FINAL RESULT",
            " Player name : {}".format(self.user_msg.name),
            " Username    : {}".format(self.user_msg.username),
            " Age         : {}".format(self.user_msg.age),
            " Final score : {}".format(score),
            " Score (%)   : {}".format(score_pct_text),
            " Total score : {}".format(total),
            " Best score  : {}".format(best),
            " Ranking     : #{} / {} players".format(rank, max(1, players)),
            " Games played: {}".format(played),
            "=" * 60,
        ])
        if top:
            message += "\n TOP PLAYERS (best single game)"
            for position, row in enumerate(top, start=1):
                message += "\n   #{:<2} {:<12} best {:<6} total {:<6} games {}".format(
                    position, row["username"], row["best"], row["total"],
                    row["games"])
        rospy.loginfo("Final message:\n%s", message)
        print(message)


def main():
    rospy.init_node("result_game_node")
    ResultGameNode()
    rospy.spin()


if __name__ == "__main__":
    main()
