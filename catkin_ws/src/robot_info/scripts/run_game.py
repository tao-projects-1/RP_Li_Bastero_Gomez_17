#!/usr/bin/env python3
"""Start DDR BOMB: roscore (if needed) + the four ROS1 nodes.

    rosrun robot_info run_game.py                          # language menu + player selection
    rosrun robot_info run_game.py --name "Ana" --username an --age 21
    rosrun robot_info run_game.py --keep-data              # keep the SQLite content on exit
    rosrun robot_info run_game.py --keys none --language es

The SQLite file is refreshed at start-up and wiped when the program is closed on
purpose (window closed, ESC or Ctrl-C), unless ``--keep-data`` is given.
"""

import argparse
import os
import subprocess
import sys
import time

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(SCRIPTS_DIR), "src"))

from robot_info.storage import Storage  # noqa: E402

NODES = ("info_user_node", "game_node", "control_node", "result_game_node")

#: node name -> python file inside scripts/
SCRIPTS = {
    "info_user_node": "info_user_node.py",
    "game_node": "game_node.py",
    "control_node": "control_node.py",
    "result_game_node": "result_node.py",
}


def master_available():
    try:
        result = subprocess.run(["rostopic", "list"], stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, timeout=4)
        return result.returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def kill_stale_nodes():
    try:
        listing = subprocess.run(["rosnode", "list"], capture_output=True,
                                 text=True, timeout=6).stdout
    except (OSError, subprocess.SubprocessError):
        return
    running = set(listing.split())
    stale = [name for name in NODES if "/" + name in running]
    for name in stale:
        print("      stopping /{} from a previous run".format(name))
        subprocess.run(["rosnode", "kill", "/" + name],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if stale:
        time.sleep(2.0)


def main():
    parser = argparse.ArgumentParser(description="DDR BOMB + ROS1 nodes")
    parser.add_argument("--name", default="")
    parser.add_argument("--username", default="")
    parser.add_argument("--age", default="")
    parser.add_argument("--language", default="en", choices=["en", "es"])
    parser.add_argument("--no-language-menu", action="store_true")
    parser.add_argument("--terminal-input", action="store_true",
                        help="ask the profile in the terminal instead of the window")
    parser.add_argument("--keys", default="auto",
                        choices=["auto", "x11", "pynput", "termios", "none"])
    parser.add_argument("--fps", type=int, default=60)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--welcome", type=float, default=3.0)
    parser.add_argument("--shots", default="", help="folder for phase screenshots")
    parser.add_argument("--db", default="", help="SQLite file (default ~/.ros/ddr_bomb.sqlite3)")
    parser.add_argument("--keep-data", action="store_true",
                        help="do not wipe the database when the program closes")
    args = parser.parse_args()

    storage = Storage(args.db or None)
    players, results = storage.refresh()
    print("=" * 74)
    print(" DDR BOMB - original game + ROS1 nodes")
    print("=" * 74)
    print("database : {} ({} players, {} results)".format(storage.path, players, results))
    db_path = storage.path
    storage.close()

    children = []
    master = None
    if not master_available():
        print("[1/6] starting roscore ...")
        master = subprocess.Popen(["roscore"], stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL)
        for _ in range(40):
            if master_available():
                break
            time.sleep(0.5)
        if not master_available():
            raise SystemExit("roscore did not start")
        children.append(("roscore", master))
    else:
        print("[1/6] roscore already running")

    kill_stale_nodes()

    command_line_profile = bool(args.name and args.username and args.age)
    terminal_mode = bool(args.terminal_input) or command_line_profile

    def spawn(node, extra=()):
        command = [sys.executable, os.path.join(SCRIPTS_DIR, SCRIPTS[node])]
        command.extend(extra)
        command.append("_db_path:={}".format(db_path))
        if node == "game_node":
            command.extend([
                "_language:={}".format(args.language),
                "_language_menu:={}".format("false" if args.no_language_menu else "true"),
                "_welcome_seconds:={}".format(args.welcome),
                "_fps:={}".format(args.fps),
                "_seed:={}".format(args.seed),
                "_screenshot_dir:={}".format(args.shots),
            ])
        if node == "info_user_node":
            command.extend([
                "_terminal_mode:={}".format("true" if args.terminal_input else "false"),
                "_name:={}".format(args.name),
                "_username:={}".format(args.username),
                "_age:={}".format(args.age),
            ])
        if node == "control_node" and args.keys not in ("auto", "none"):
            command.append("_backend:={}".format(args.keys))
        process = subprocess.Popen(command)
        children.append((node, process))
        return process

    print("[2/6] starting info_user_node ...")
    info_process = spawn("info_user_node")

    if args.terminal_input and not command_line_profile:
        print("      type the player profile HERE (terminal mode)")
        watcher = subprocess.Popen(["rostopic", "echo", "-n1", "/user_information"],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        deadline = time.time() + 300
        try:
            while watcher.poll() is None:
                if info_process.poll() is not None or time.time() > deadline:
                    watcher.kill()
                    break
                time.sleep(0.3)
        finally:
            if watcher.poll() is None:
                watcher.kill()

    print("[3/6] starting game_node (game window) ...")
    robot_infoocess = spawn("game_node")
    print("[4/6] starting result_game_node ...")
    spawn("result_game_node")
    if args.keys != "none":
        print("[5/6] starting control_node (arrow keys) ...")
        spawn("control_node")
    else:
        print("[5/6] keyboard disabled (--keys none): the window reads the arrows")

    print("[6/6] ready")
    print("-" * 74)
    if terminal_mode:
        print(" profile: terminal / command line")
    else:
        print(" IN THE GAME WINDOW:")
        print("   1) choose the language (UP/DOWN + ENTER)")
        print("   2) choose an existing player or NEW PLAYER (UP/DOWN + ENTER)")
        print("   3) new player: type Name / Username / Age, ENTER to send")
    print(" play with the arrows; after GAME OVER press ENTER for another round,")
    print(" ESC or closing the window quits and clears the database.")
    print("-" * 74)

    try:
        while True:
            time.sleep(0.5)
            if robot_infoocess.poll() is not None:
                print("game_node exited: shutting everything down")
                break
            if info_process.poll() is not None and not terminal_mode:
                print("info_user_node exited: shutting everything down")
                break
    except KeyboardInterrupt:
        print("\nCtrl-C: stopping all nodes ...")
    finally:
        for _node, process in children:
            if process.poll() is None:
                process.terminate()
        for _node, process in children:
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
        if args.keep_data:
            print("database kept: {}".format(db_path))
        else:
            storage = Storage(db_path)
            players, results = storage.wipe()
            storage.close()
            print("database wiped ({} players, {} results left): {}".format(
                players, results, db_path))
        print("all nodes stopped.")


if __name__ == "__main__":
    main()
