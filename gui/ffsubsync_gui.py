#!/usr/bin/env python3
"""A small window for ffsubsync (unofficial Windows build).

Choose (or drop) a video or audio file and the subtitle file that is out of sync,
press "Sync subtitles", and a corrected copy is saved next to the subtitle file.

Safety rules built into this program:
  * Your files are only ever READ. The result is a NEW file called NAME.synced.EXT
    (or NAME.synced (2).EXT ...). The name is reserved with O_EXCL, so an existing
    file can never be replaced.
  * ffsubsync runs as a separate program (ffsubsync.exe next to this one); closing
    or cancelling stops it.
  * Nothing is sent over the network and no log file is written.
"""
import codecs
import os
import queue
import re
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

FROZEN = getattr(sys, "frozen", False)
APP_DIR = os.path.dirname(os.path.abspath(sys.executable if FROZEN else __file__))
SUBTITLE_EXT = (".srt", ".ass", ".ssa", ".vtt", ".sub")
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
OFFSET = re.compile(r"offset seconds:\s*(-?\d+(?:\.\d+)?)")


# --------------------------------------------------------------------------
# core (no window code in here)
# --------------------------------------------------------------------------
def cli_command():
    """the command that starts ffsubsync"""
    if FROZEN:
        return [os.path.join(APP_DIR, "ffsubsync.exe" if os.name == "nt" else "ffsubsync")]
    return [sys.executable, os.path.join(APP_DIR, "..", "packaging", "ffsubsync_cli.py")]


def reserve_output(subtitle_path):
    """create an empty, brand-new file NAME.synced.EXT (or ' (2)', ...) next to the
    subtitle file. O_EXCL makes this fail instead of ever touching an existing file."""
    folder, name = os.path.split(os.path.abspath(subtitle_path))
    stem, ext = os.path.splitext(name)
    n = 1
    while True:
        tag = ".synced" if n == 1 else ".synced (%d)" % n
        path = os.path.join(folder, stem + tag + ext)
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o666)
        except FileExistsError:
            n += 1
            continue
        os.close(fd)
        return path


def run_sync(reference, subtitles, output, events, handle):
    """Run ffsubsync; send ("log", text) events and finally ("done", exit_code).
    `handle` is a dict; handle["proc"] lets the window cancel the process."""
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    kwargs = {}
    if os.name == "nt":
        kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW: no black box
    command = cli_command() + [reference, "-i", subtitles, "-o", output]
    try:
        proc = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, env=env, **kwargs)
    except OSError as exc:
        events.put(("log", "Could not start ffsubsync: %s\n" % exc))
        events.put(("done", 127))
        return
    handle["proc"] = proc
    decoder = codecs.getincrementaldecoder("utf-8")("replace")
    while True:
        chunk = proc.stdout.read1(4096)
        if not chunk:
            break
        events.put(("log", decoder.decode(chunk)))
    events.put(("done", proc.wait()))


# --------------------------------------------------------------------------
# file drop on Windows (Tk has no built-in support for dropping files)
# --------------------------------------------------------------------------
def enable_file_drop(root, sink):
    """Let Explorer drop files on the window. Returns True if hooked.
    Windows only; any failure just returns False (the Choose buttons still work).

    The Windows message handler runs while Tk's main loop has Python's lock
    released, so it must NOT call any Tk function (that aborts Python).
    It only puts the dropped paths into `sink`, a queue.Queue; the window's
    timer reads that queue."""
    if os.name != "nt":
        return False
    try:
        import ctypes
        from ctypes import wintypes
        root.update_idletasks()
        user32, shell32 = ctypes.windll.user32, ctypes.windll.shell32
        LRESULT = ctypes.c_ssize_t
        WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT,
                                     wintypes.WPARAM, wintypes.LPARAM)
        user32.SetWindowLongPtrW.restype = ctypes.c_void_p
        user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
        user32.CallWindowProcW.restype = LRESULT
        user32.CallWindowProcW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT,
                                           wintypes.WPARAM, wintypes.LPARAM]
        shell32.DragQueryFileW.restype = wintypes.UINT
        shell32.DragQueryFileW.argtypes = [ctypes.c_void_p, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT]
        shell32.DragFinish.argtypes = [ctypes.c_void_p]
        shell32.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]
        keep = []

        def hook(hwnd):
            previous = [None]

            def proc(h, msg, wparam, lparam):
                if msg == 0x0233:  # WM_DROPFILES
                    paths = []
                    try:
                        n = shell32.DragQueryFileW(wparam, 0xFFFFFFFF, None, 0)
                        for i in range(n):
                            size = shell32.DragQueryFileW(wparam, i, None, 0)
                            buf = ctypes.create_unicode_buffer(size + 1)
                            shell32.DragQueryFileW(wparam, i, buf, size + 1)
                            paths.append(buf.value)
                    except Exception:
                        pass
                    finally:
                        shell32.DragFinish(wparam)
                    sink.put(paths)
                    return 0
                return user32.CallWindowProcW(previous[0], h, msg, wparam, lparam)

            callback_ref = WNDPROC(proc)
            old = user32.SetWindowLongPtrW(hwnd, -4, ctypes.cast(callback_ref, ctypes.c_void_p))
            if not old:
                return False
            previous[0] = old
            keep.append((callback_ref, previous))
            shell32.DragAcceptFiles(hwnd, True)
            return True

        hooked = False
        for text in (root.wm_frame(), hex(root.winfo_id())):
            try:
                hooked = hook(int(text, 16)) or hooked
            except Exception:
                pass
        root._drop_keepalive = keep  # stop Python from freeing the callbacks
        return hooked
    except Exception:
        return False


# --------------------------------------------------------------------------
# the window
# --------------------------------------------------------------------------
class App:
    def __init__(self, root):
        self.root = root
        root.title("ffsubsync window (unofficial Windows build)")
        root.geometry("820x600")
        root.minsize(680, 480)
        self.reference = tk.StringVar()
        self.subtitles = tk.StringVar()
        self.events = queue.Queue()      # from the ffsubsync thread
        self.drop_queue = queue.Queue()  # filled by the Windows drop handler
        self.handle = {}
        self.running = False
        self.cancelled = False
        self.output = None
        self.partial = ""
        self.all_text = []
        self._build()
        root.after(100, self._poll)
        if not enable_file_drop(root, self.drop_queue):
            self._say("Drag and drop is not available here. Use the Choose buttons.")

    # ---- layout
    def _build(self):
        pad = {"padx": 10, "pady": 4}
        ttk.Label(self.root, anchor="center", relief="groove", padding=14,
                  text="Drag a video (or audio) file and a subtitle file here, or use the buttons.\n"
                       "Your files are never changed. A corrected copy is saved next to the subtitles."
                  ).pack(fill="x", **pad)

        form = ttk.Frame(self.root)
        form.pack(fill="x", **pad)
        form.columnconfigure(1, weight=1)
        ttk.Label(form, text="1. Video or audio\n    (the correct timing)").grid(row=0, column=0, sticky="w", pady=4)
        ttk.Entry(form, textvariable=self.reference).grid(row=0, column=1, sticky="we", padx=6)
        ttk.Button(form, text="Choose\u2026", command=self.pick_reference).grid(row=0, column=2)
        ttk.Label(form, text="2. Subtitles to fix\n    (.srt, .ass \u2026)").grid(row=1, column=0, sticky="w", pady=4)
        ttk.Entry(form, textvariable=self.subtitles).grid(row=1, column=1, sticky="we", padx=6)
        ttk.Button(form, text="Choose\u2026", command=self.pick_subtitles).grid(row=1, column=2)

        bar = ttk.Frame(self.root)
        bar.pack(fill="x", **pad)
        self.sync_btn = ttk.Button(bar, text="Sync subtitles", command=self.start)
        self.sync_btn.pack(side="left")
        self.cancel_btn = ttk.Button(bar, text="Cancel", command=self.cancel, state="disabled")
        self.cancel_btn.pack(side="left", padx=6)
        self.open_btn = ttk.Button(bar, text="Open folder of result", command=self.open_folder, state="disabled")
        self.open_btn.pack(side="right")

        self.progress = ttk.Progressbar(self.root, mode="indeterminate")
        self.progress.pack(fill="x", **pad)
        self.status = ttk.Label(self.root, anchor="w", wraplength=780, justify="left", text="")
        self.status.pack(fill="x", padx=10)

        frame = ttk.LabelFrame(self.root, text="Details")
        frame.pack(fill="both", expand=True, **pad)
        self.log = tk.Text(frame, wrap="word", height=10, state="disabled", font="TkFixedFont")
        ys = ttk.Scrollbar(frame, orient="vertical", command=self.log.yview)
        self.log.configure(yscrollcommand=ys.set)
        ys.pack(side="right", fill="y")
        self.log.pack(fill="both", expand=True)
        ttk.Label(self.root, anchor="w", wraplength=780, justify="left", foreground="#555555",
                  text="Check the result in your video player before relying on it. Subtitles that need "
                       "stretching to another frame rate may not be fixed by a simple shift."
                  ).pack(fill="x", padx=10, pady=(0, 8))

    # ---- helpers
    def _say(self, message):
        self.status.config(text=message)

    def _append(self, text):
        self.log.config(state="normal")
        self.log.insert("end", text)
        self.log.see("end")
        self.log.config(state="disabled")

    def pick_reference(self):
        path = filedialog.askopenfilename(
            title="Choose the video or audio file",
            filetypes=[("Video and audio", "*.mkv *.mp4 *.avi *.mov *.ts *.m2ts *.webm *.wmv *.flv *.mpg *.mpeg "
                                           "*.mp3 *.m4a *.aac *.ac3 *.flac *.wav *.ogg *.opus"),
                       ("All files", "*.*")])
        if path:
            self.reference.set(os.path.normpath(path))

    def pick_subtitles(self):
        path = filedialog.askopenfilename(
            title="Choose the subtitle file",
            filetypes=[("Subtitles", "*.srt *.ass *.ssa *.vtt *.sub"), ("All files", "*.*")])
        if path:
            self.subtitles.set(os.path.normpath(path))

    def add_paths(self, paths):
        """sort dropped files: subtitle files go to slot 2, everything else to slot 1"""
        used = 0
        for p in paths:
            p = os.path.abspath(p)
            if not os.path.isfile(p):
                continue
            used += 1
            if p.lower().endswith(SUBTITLE_EXT):
                self.subtitles.set(p)
            else:
                self.reference.set(p)
        if paths and not used:
            self._say("Drop files, not folders.")

    # ---- running ffsubsync
    def start(self):
        if self.running:
            return
        ref, sub = self.reference.get().strip(), self.subtitles.get().strip()
        if not os.path.isfile(ref):
            messagebox.showwarning("ffsubsync", "Choose the video or audio file first.")
            return
        if not os.path.isfile(sub):
            messagebox.showwarning("ffsubsync", "Choose the subtitle file first.")
            return
        if os.path.normcase(os.path.abspath(ref)) == os.path.normcase(os.path.abspath(sub)):
            messagebox.showwarning("ffsubsync", "The two files are the same file.")
            return
        try:
            self.output = reserve_output(sub)
        except OSError as exc:
            messagebox.showerror("ffsubsync", "Cannot create the result file next to the subtitles:\n%s" % exc)
            return
        self.running, self.cancelled = True, False
        self.partial, self.all_text = "", []
        self.handle = {}
        self.log.config(state="normal")
        self.log.delete("1.0", "end")
        self.log.config(state="disabled")
        self.sync_btn.state(["disabled"])
        self.cancel_btn.state(["!disabled"])
        self.open_btn.state(["disabled"])
        self.progress.start(12)
        self._say("Working\u2026 this can take a few minutes for a long video.")
        threading.Thread(target=run_sync, args=(ref, sub, self.output, self.events, self.handle),
                         daemon=True).start()

    def cancel(self):
        proc = self.handle.get("proc")
        if self.running and proc is not None:
            self.cancelled = True
            try:
                proc.terminate()
            except OSError:
                pass

    def open_folder(self):
        if self.output and os.path.exists(self.output):
            folder = os.path.dirname(self.output)
            if os.name == "nt":
                os.startfile(folder)  # noqa: S606  (Windows only)
            else:
                subprocess.Popen(["xdg-open", folder])

    def _feed(self, text):
        """handle program output: lines go to the log, progress bars (\\r) to the status line"""
        text = ANSI.sub("", text)
        self.all_text.append(text)
        for ch in text:
            if ch == "\n":
                self._append(self.partial + "\n")
                self.partial = ""
            elif ch == "\r":
                if self.partial.strip():
                    self._say(self.partial.strip()[:110])
                self.partial = ""
            else:
                self.partial += ch

    def _finish(self, code):
        if self.partial.strip():
            self._append(self.partial + "\n")
        self.partial = ""
        self.progress.stop()
        self.running = False
        self.sync_btn.state(["!disabled"])
        self.cancel_btn.state(["disabled"])
        size = os.path.getsize(self.output) if self.output and os.path.exists(self.output) else 0
        if code == 0 and size > 0 and not self.cancelled:
            found = OFFSET.findall("".join(self.all_text))
            shift = ("Subtitles were shifted by %s seconds. " % found[-1]) if found else ""
            self._say("Done. %sSaved as: %s" % (shift, self.output))
            self.open_btn.state(["!disabled"])
            return
        if self.output and os.path.exists(self.output) and size == 0:
            try:
                os.remove(self.output)  # only our own empty placeholder, never one of your files
            except OSError:
                pass
        if self.cancelled:
            self._say("Cancelled. No result file was kept.")
            return
        lines = [x.strip() for x in "".join(self.all_text).splitlines() if x.strip()]
        self._say("It did not work: %s  (see Details)" % (lines[-1][:160] if lines else "no message"))

    def _poll(self):
        try:
            while True:
                self.add_paths(self.drop_queue.get_nowait())
        except queue.Empty:
            pass
        try:
            while True:
                kind, data = self.events.get_nowait()
                if kind == "log":
                    self._feed(data)
                else:
                    self._finish(data)
        except queue.Empty:
            pass
        self.root.after(100, self._poll)


def main():
    if "--check" in sys.argv:  # used by the build: shows no window; the exit code is the result
        # importing tkinter above already proved that _tkinter and its DLLs load;
        # a bare Tcl interpreter proves that the Tcl script library is found
        tk.Tcl().eval("info patchlevel")
        try:
            root = tk.Tk()
        except tk.TclError:
            return 0  # no desktop on this machine (e.g. a build server): cannot test further
        root.withdraw()
        root.update()
        root.destroy()
        return 0
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)  # sharp text
        except Exception:
            pass
    root = tk.Tk()
    try:
        ttk.Style().theme_use("vista" if os.name == "nt" else "clam")
    except tk.TclError:
        pass
    app = App(root)
    app.add_paths([a for a in sys.argv[1:] if not a.startswith("--")])
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
