#!/usr/bin/env python3

import argparse
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path

OOB_HEADER = b"\xff\xff\xff\xff"
TEST_PASSWORD = "test-password"


class FakeRconServer:
    def __init__(self):
        self.password = TEST_PASSWORD.encode()
        self.address = ""
        self.commands = []
        self.errors = []
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._socket.bind(("127.0.0.1", 0))
        self._socket.settimeout(0.2)
        self.address = f"127.0.0.1:{self._socket.getsockname()[1]}"
        self._thread = threading.Thread(target=self._serve, daemon=True)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.close()

    def _parse(self, packet):
        prefix = OOB_HEADER + b"rcon "
        if not packet.startswith(prefix):
            raise ValueError("unexpected packet header or command")
        payload = packet[len(prefix):].rstrip(b"\x00")
        password_prefix = self.password + b" "
        if not payload.startswith(password_prefix):
            raise ValueError("password mismatch")
        command = payload[len(password_prefix):]
        if not command:
            raise ValueError("empty command")
        return command.decode("utf-8")

    def _serve(self):
        while not self._stop.is_set():
            try:
                packet, peer = self._socket.recvfrom(65535)
            except socket.timeout:
                continue
            except OSError:
                break
            try:
                command = self._parse(packet)
            except (ValueError, UnicodeDecodeError) as error:
                with self._lock:
                    self.errors.append(str(error))
                response = b"fake-rcon-error: " + str(error).encode()
            else:
                with self._lock:
                    self.commands.append(command)
                response = b"fake-rcon: " + command.encode()
            try:
                self._socket.sendto(OOB_HEADER + b"print " + response + b"\x00", peer)
            except OSError:
                break

    def wait_for_commands(self, expected, timeout=15):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self._lock:
                commands = list(self.commands)
                errors = list(self.errors)
            if errors:
                raise AssertionError(f"fake RCON server errors: {errors}; commands: {commands}")
            if commands == expected:
                return
            time.sleep(0.05)
        with self._lock:
            commands = list(self.commands)
            errors = list(self.errors)
        raise AssertionError(f"expected commands {expected}, got {commands}; errors: {errors}")

    def assert_commands(self, expected):
        with self._lock:
            commands = list(self.commands)
            errors = list(self.errors)
        if errors or commands != expected:
            raise AssertionError(f"expected commands {expected}, got {commands}; errors: {errors}")

    def close(self):
        self._stop.set()
        self._socket.close()
        self._thread.join(timeout=2)


def run_command(args, input_text=None, timeout=20):
    try:
        return subprocess.run(
            [str(arg) for arg in args],
            input=input_text,
            text=True,
            capture_output=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired as error:
        raise AssertionError(f"command timed out: {args}") from error


def require_success(result):
    if result.returncode != 0:
        raise AssertionError(
            f"command exited with {result.returncode}\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )


def require_output(result, expected):
    output = result.stdout + result.stderr
    if expected not in output:
        raise AssertionError(f"missing {expected!r} in output:\n{output}")


def terminal_tests(linux_binary):
    run_id = uuid.uuid4().hex[:8]
    one_off = f"one-off-{run_id}"
    with FakeRconServer() as server:
        result = run_command([linux_binary, "--command", one_off, server.address, TEST_PASSWORD])
        require_success(result)
        require_output(result, f"fake-rcon: {one_off}")
        server.wait_for_commands([one_off])
        server.assert_commands([one_off])

    first = f"console-{run_id}"
    second = f"say hello {run_id}"
    with FakeRconServer() as server:
        result = run_command(
            [linux_binary, server.address, TEST_PASSWORD],
            input_text=f"{first}\n{second}\nquit\n",
        )
        require_success(result)
        require_output(result, f"fake-rcon: {first}")
        require_output(result, f"fake-rcon: {second}")
        server.wait_for_commands([first, second])
        server.assert_commands([first, second])
    print("terminal RCON tests passed")


def xdotool(*args, check=True):
    try:
        result = subprocess.run(
            ["xdotool", *[str(arg) for arg in args]],
            text=True,
            capture_output=True,
            timeout=10,
        )
    except subprocess.TimeoutExpired as error:
        raise AssertionError(f"xdotool timed out: {args}") from error
    if check and result.returncode != 0:
        raise AssertionError(f"xdotool failed: {args}\n{result.stderr}")
    return result


def find_window(title):
    result = xdotool("search", "--name", "IceCon|Connect to|Error", check=False)
    if result.returncode not in (0, 1):
        raise AssertionError(f"xdotool search failed: {result.stderr}")
    for window in result.stdout.split():
        name = xdotool("getwindowname", window, check=False)
        if name.returncode == 0 and name.stdout.strip() == title:
            return window
    return None


def wait_for_window(title, process, timeout=60):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise AssertionError(f"Wine exited while waiting for {title!r}")
        window = find_window(title)
        if window is not None:
            return window
        time.sleep(0.2)
    raise AssertionError(f"timed out waiting for window {title!r}")


def wait_for_no_window(title, timeout=10):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if find_window(title) is None:
            return
        time.sleep(0.2)
    raise AssertionError(f"window {title!r} did not close")


def shell_values(result):
    values = {}
    for line in result.stdout.splitlines():
        key, separator, value = line.partition("=")
        if separator:
            values[key] = value
    return values


def window_geometry(window):
    values = shell_values(xdotool("getwindowgeometry", "--shell", window))
    return {key: int(values[key]) for key in ("X", "Y", "WIDTH", "HEIGHT")}


def pointer_location():
    values = shell_values(xdotool("getmouselocation", "--shell"))
    return int(values["X"]), int(values["Y"])


def click_relative(window, x, y):
    xdotool("mousemove", "--window", window, x, y)
    geometry = window_geometry(window)
    pointer_x, pointer_y = pointer_location()
    expected_x = geometry["X"] + x
    expected_y = geometry["Y"] + y
    if abs(pointer_x - expected_x) > 2 or abs(pointer_y - expected_y) > 2:
        raise AssertionError(
            f"pointer mismatch for window {window}: requested {expected_x},{expected_y}, got {pointer_x},{pointer_y}"
        )
    xdotool("click", "1")


def assert_no_panic(log_path):
    log = log_path.read_text(errors="replace")
    if "panic:" in log or "runtime error: invalid memory address" in log:
        raise AssertionError(f"Wine log contains a panic:\n{log}")


class WineProcess:
    def __init__(self, binary, args):
        self._temporary = tempfile.TemporaryDirectory(prefix="icecon-ui-test-")
        self.log_path = Path(self._temporary.name) / "wine.log"
        self.env = os.environ.copy()
        self.env.update(
            {
                "WINEPREFIX": str(Path(self._temporary.name) / "prefix"),
                "WINEARCH": "win64",
                "WINEDLLOVERRIDES": "winedbg.exe=d",
                "WINEDEBUG": "-all",
            }
        )
        self._log_file = self.log_path.open("w")
        self.process = subprocess.Popen(
            ["wine", str(binary), *args],
            stdout=self._log_file,
            stderr=subprocess.STDOUT,
            env=self.env,
            start_new_session=True,
        )
        self._stopped = False

    def log_text(self):
        self._log_file.flush()
        return self.log_path.read_text(errors="replace")

    def stop(self):
        if self._stopped:
            return
        self._stopped = True
        if self.process.poll() is None:
            try:
                os.killpg(self.process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                self.process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(self.process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                self.process.wait()
        if shutil.which("wineserver"):
            try:
                subprocess.run(
                    ["wineserver", "-k"],
                    env=self.env,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=5,
                    check=False,
                )
            except (OSError, subprocess.TimeoutExpired):
                pass
        self._log_file.close()
        self._temporary.cleanup()


def windows_connect_test(windows_binary):
    wine = WineProcess(windows_binary, [])
    try:
        main = wait_for_window("IceCon", wine.process)
        xdotool("key", "--window", main, "alt+c")
        dialog = wait_for_window("Connect to...", wine.process)
        assert_no_panic(wine.log_path)
        geometry = window_geometry(dialog)
        click_relative(dialog, geometry["WIDTH"] // 2, geometry["HEIGHT"] * 3 // 4)
        wait_for_no_window("Connect to...")
        if find_window("Error") is not None:
            raise AssertionError("Connect dialog produced an error instead of Cancel")
        if find_window("IceCon") is None or wine.process.poll() is not None:
            raise AssertionError("main window did not remain usable after Cancel")
        assert_no_panic(wine.log_path)
        print("Windows Connect dialog test passed")
    except Exception:
        print(wine.log_text(), file=sys.stderr)
        raise
    finally:
        wine.stop()


def read_clipboard():
    try:
        result = subprocess.run(
            ["xclip", "-selection", "clipboard", "-o"],
            text=True,
            capture_output=True,
            timeout=5,
        )
    except subprocess.TimeoutExpired:
        return ""
    return result.stdout if result.returncode == 0 else ""


def windows_console_test(windows_binary):
    command = f"gui say hello {uuid.uuid4().hex[:8]}"
    with FakeRconServer() as server:
        wine = WineProcess(windows_binary, ["--gui", server.address, TEST_PASSWORD])
        try:
            main = wait_for_window(f"IceCon - {server.address}", wine.process)
            for _ in range(3):
                xdotool("key", "--window", main, "Tab")
            xdotool("type", "--window", main, "--delay", "10", command)
            xdotool("key", "--window", main, "Return")
            server.wait_for_commands([command])
            xdotool("key", "--window", main, "shift+Tab")
            expected = f"fake-rcon: {command}"
            deadline = time.monotonic() + 15
            clipboard = ""
            while time.monotonic() < deadline:
                xdotool("key", "--window", main, "ctrl+a")
                xdotool("key", "--window", main, "ctrl+c")
                clipboard = read_clipboard()
                if expected in clipboard:
                    break
                time.sleep(0.2)
            if expected not in clipboard:
                raise AssertionError(f"missing {expected!r} in GUI output; clipboard: {clipboard!r}")
            server.assert_commands([command])
            assert_no_panic(wine.log_path)
            print("Windows GUI RCON test passed")
        except Exception:
            print(wine.log_text(), file=sys.stderr)
            raise
        finally:
            wine.stop()


def parse_args():
    parser = argparse.ArgumentParser(description="Test IceCon terminal and Windows GUI interactions")
    parser.add_argument("--linux-binary", type=Path, required=True)
    parser.add_argument("--windows-binary", type=Path, required=True)
    args = parser.parse_args()
    for name in ("linux_binary", "windows_binary"):
        binary = getattr(args, name)
        if not binary.is_file():
            parser.error(f"{name.replace('_', '-')} is not a file: {binary}")
        setattr(args, name, binary.resolve())
    return args


def main():
    args = parse_args()
    if not os.environ.get("DISPLAY"):
        xvfb_run = shutil.which("xvfb-run")
        if xvfb_run is None:
            raise AssertionError("xvfb-run is required when DISPLAY is unset")
        os.execvp(
            xvfb_run,
            [
                xvfb_run,
                "-a",
                "-s",
                "-screen 0 1280x1024x24",
                sys.executable,
                str(Path(__file__).resolve()),
                *sys.argv[1:],
            ],
        )
    for tool in ("wine", "xdotool", "xclip"):
        if shutil.which(tool) is None:
            raise AssertionError(f"required tool not found: {tool}")
    terminal_tests(args.linux_binary)
    windows_connect_test(args.windows_binary)
    windows_console_test(args.windows_binary)
    print("all UI and RCON tests passed")


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"UI test failed: {error}", file=sys.stderr)
        sys.exit(1)
