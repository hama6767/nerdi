#!/usr/bin/python3
import datetime
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import GLib, Gtk


class Recorder(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="local.nerdi.ScreenRecorder")
        self.process = None
        self.closing = False

    def do_activate(self):
        if self.get_active_window():
            self.get_active_window().present()
            return
        self.window = Gtk.ApplicationWindow(application=self, title="画面録画")
        self.window.set_default_size(360, -1)
        self.window.connect("delete-event", self.on_close)
        panel = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, margin=18)
        self.window.add(panel)
        panel.add(Gtk.Label(label="録画するモニター", xalign=0))
        self.output = Gtk.ComboBoxText()
        panel.add(self.output)
        self.sound = Gtk.CheckButton(label="PCの再生音を含める")
        panel.add(self.sound)
        self.button = Gtk.Button(label="録画開始")
        self.button.connect("clicked", self.toggle)
        panel.add(self.button)
        self.status = Gtk.Label(xalign=0, wrap=True, selectable=True)
        self.status.set_max_width_chars(52)
        panel.add(self.status)
        self.refresh_outputs()
        self.window.show_all()

    def refresh_outputs(self):
        selected = self.output.get_active_id()
        self.output.remove_all()
        try:
            raw = subprocess.check_output(["niri", "msg", "--json", "outputs"],
                                          text=True, timeout=5, stderr=subprocess.PIPE)
            for name, info in sorted(json.loads(raw).items()):
                if info["logical"]:
                    self.output.append(name, f"{info.get('model') or 'モニター'}  ({name})")
            if not selected or not self.output.set_active_id(selected):
                self.output.set_active(0)
            if not self.output.get_active_id():
                self.status.set_text("録画できるモニターが見つかりません。")
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            self.status.set_text(f"モニターを取得できませんでした。{error}")
        self.button.set_sensitive(bool(self.output.get_active_id()))

    def toggle(self, _button):
        if self.process is not None:
            self.stop()
            return
        try:
            directory = Path(GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_VIDEOS) or Path.home() / "Videos")
            directory.mkdir(parents=True, exist_ok=True)
            stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S-%f")
            self.path = directory / f"録画_{stamp}.mp4"
            cmd = ["wf-recorder", "--no-dmabuf", "-o", self.output.get_active_id(), "-D", "-r", "30",
                   "-c", "libx264", "-p", "preset=veryfast", "-x", "yuv420p"]
            if self.sound.get_active():
                sink = subprocess.check_output(["pactl", "get-default-sink"], text=True, timeout=5).strip()
                # Ubuntu 24.04's wf-recorder uses PulseAudio without a backend option.
                help_text = subprocess.check_output(["wf-recorder", "--help"], text=True, timeout=5)
                if "--audio-backend" in help_text:
                    cmd.append("--audio-backend=pulse")
                cmd += ["--audio=" + sink + ".monitor", "-C", "aac"]
            cmd += ["-f", str(self.path)]
            self.log = tempfile.TemporaryFile(mode="w+b")
            try:
                self.process = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=self.log, stderr=self.log)
            except OSError:
                self.log.close()
                raise
        except (OSError, subprocess.SubprocessError) as error:
            self.status.set_text(f"録画を開始できませんでした。{error}")
            return
        self.output.set_sensitive(False)
        self.sound.set_sensitive(False)
        self.button.set_label("録画停止")
        self.status.set_text("録画中")
        GLib.timeout_add(200, self.check_recording)

    def stop(self):
        self.button.set_sensitive(False)
        self.status.set_text("保存中…")
        self.process.send_signal(signal.SIGINT)

    def on_close(self, *_):
        if self.process is None:
            return False
        self.closing = True
        self.stop()
        return True

    def check_recording(self):
        code = self.process.poll()
        if code is None:
            return True
        self.process = None
        self.log.seek(max(0, self.log.seek(0, os.SEEK_END) - 1800))
        detail = self.log.read().decode(errors="replace").strip()
        self.log.close()
        self.output.set_sensitive(True)
        self.sound.set_sensitive(True)
        self.button.set_label("録画開始")
        self.refresh_outputs()
        if code == 0 and self.path.is_file() and self.path.stat().st_size:
            self.status.set_text(f"保存しました\n{self.path}")
            if self.closing:
                self.window.destroy()
        else:
            self.status.set_text(f"録画に失敗しました。\n{detail[-450:] or str(code)}")
        self.closing = False
        return False


if __name__ == "__main__":
    os.umask(0o077)
    os.environ["PATH"] = str(Path.home() / ".local/bin") + ":" + os.environ.get("PATH", os.defpath)
    sys.exit(Recorder().run(sys.argv))
