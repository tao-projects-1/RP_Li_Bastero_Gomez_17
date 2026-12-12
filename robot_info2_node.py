# Copyright 2026 Li Bastero Gomez
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL
# THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.

"""ROS2 listener node subscribing to /keyboard_control via ros1_bridge."""

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class RobotInfo2Node(Node):
    """Subscribe to /keyboard_control and log every received movement command."""

    CONTROL_TOPIC = '/keyboard_control'

    def __init__(self):
        """Initialize the node and subscribe to /keyboard_control."""
        super().__init__('robot_info2_node')
        self.received_count = 0
        self.subscription = self.create_subscription(
            String,
            self.CONTROL_TOPIC,
            self.keyboard_callback,
            10,
        )
        self.get_logger().info(
            'robot_info2_node started; listening to %s (std_msgs/String).'
            % self.CONTROL_TOPIC
        )

    def keyboard_callback(self, msg):
        """Log each movement command received from /keyboard_control."""
        self.received_count += 1
        self.get_logger().info(
            'Received %s command #%d: "%s"'
            % (self.CONTROL_TOPIC, self.received_count, msg.data)
        )


def main(args=None):
    """Run the robot_info2_node ROS2 subscriber."""
    rclpy.init(args=args)
    node = RobotInfo2Node()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
