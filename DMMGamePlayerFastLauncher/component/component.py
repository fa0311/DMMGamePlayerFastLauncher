import time
import tkinter as tk
from collections import deque
from collections.abc import Callable
from pathlib import Path
from tkinter import Frame, Misc, StringVar, filedialog
from typing import Any

import customtkinter as ctk
import i18n
from component.var import PathVar
from customtkinter import CTkBaseClass, CTkButton, CTkCheckBox, CTkEntry, CTkFrame, CTkLabel, CTkOptionMenu, CTkProgressBar, CTkToplevel, Variable
from customtkinter import ThemeManager as CTkm
from dmmgameplayer.game_files import UpdatePhase, UpdateProgress


class LabelComponent(CTkFrame):
    text: str
    frame: CTkFrame
    tooltip: str | None
    required: bool

    def __init__(self, master: Misc, text: str, tooltip: str | None = None, required: bool = False) -> None:
        super().__init__(master, fg_color="transparent")
        self.pack(fill=ctk.X, expand=True)
        self.text = text
        self.tooltip = tooltip
        self.frame = CTkFrame(self.winfo_toplevel(), fg_color=CTkm.theme["LabelComponent"]["fg_color"])
        self.required = required
        if self.required:
            if self.tooltip:
                self.tooltip = i18n.t("app.component.required") + "\n" + self.tooltip
            else:
                self.tooltip = i18n.t("app.component.required")

    def create(self):
        label = CTkLabel(self, text=self.text)
        label.pack(side=ctk.LEFT)
        if self.tooltip is not None:
            label.bind("<Enter>", self.enter_event)
            label.bind("<Leave>", self.leave_event)
            CTkLabel(self.frame, text=self.tooltip, fg_color=CTkm.theme["LabelComponent"]["fg_color"], justify=ctk.LEFT).pack(padx=5, pady=0)

        if self.required:
            CTkLabel(self, text=i18n.t("app.component.required_symbol"), text_color=CTkm.theme["LabelComponent"]["required_color"], justify=ctk.LEFT).pack(side=ctk.LEFT)

        return self

    def enter_event(self, event):
        assert self.tooltip is not None
        self.frame.place(x=self.winfo_rootx() - self.frame.master.winfo_rootx(), y=self.winfo_rooty() - self.frame.master.winfo_rooty() + 28)

    def leave_event(self, event):
        assert self.tooltip is not None
        self.frame.place_forget()

    def destroy(self):
        self.frame.destroy()
        return super().destroy()


class CheckBoxComponent(CTkFrame):
    variable: Variable
    text: str

    def __init__(self, master: Frame, text: str, variable: Variable):
        super().__init__(master, fg_color="transparent")
        self.pack(fill=ctk.X, expand=True)
        self.text = text
        self.variable = variable

    def create(self):
        CTkCheckBox(
            self,
            height=40,
            checkbox_width=CTkm.theme["CheckBoxComponent"]["checkbox_width"],
            checkbox_height=CTkm.theme["CheckBoxComponent"]["checkbox_height"],
            border_width=CTkm.theme["CheckBoxComponent"]["border_width"],
            text=self.text,
            variable=self.variable,
        ).pack(fill=ctk.X)
        return self


class EntryComponent(CTkFrame):
    variable: Variable
    text: str
    required: bool
    tooltip: str | None
    required: bool
    command: list[tuple[str, Callable[[Variable], None]]]
    submit: Callable[[Variable], None] | None
    state: str
    alnum_only: bool

    def __init__(
        self,
        master: Frame,
        text: str,
        variable: Variable,
        tooltip: str | None = None,
        required: bool = False,
        command: list[tuple[str, Callable[[Variable], None]]] | None = None,
        submit: Callable[[Variable], None] | None = None,
        state: str | None = None,
        alnum_only: bool = False,
    ) -> None:
        super().__init__(master, fg_color="transparent")
        self.pack(fill=ctk.X, expand=True)
        self.text = text
        self.variable = variable
        self.tooltip = tooltip
        self.required = required
        self.command = command or []
        self.submit = submit
        self.state = state or tk.NORMAL
        self.alnum_only = alnum_only

    def create(self):
        LabelComponent(self, text=self.text, required=self.required, tooltip=self.tooltip).create()
        entry = CTkEntry(self, textvariable=self.variable, state=self.state)
        entry.pack(side=ctk.LEFT, fill=ctk.BOTH, expand=True)

        if self.alnum_only:
            entry.bind("<Key>", self.alnum_only_callback)
        if self.submit is not None:
            # The Enter key
            entry.bind("<Return>", lambda event: self.call(self.submit)())

        for cmd in self.command:
            CTkButton(self, text=cmd[0], command=self.call(cmd[1]), width=0).pack(side=ctk.LEFT, padx=2)
        return self

    def call(self, cmd):
        return lambda: cmd(self.variable)

    def alnum_only_callback(self, event):
        char = event.char.encode("utf-8")
        if event.keysym in ["backslash", "colon", "slash", "asterisk", "question", "quote", "less", "greater", "pipe"]:
            return "break"
        if char.isascii():
            return
        return "break"


class ButtonComponent(CTkFrame):
    frame: CTkFrame
    text: str
    tooltip: str | None
    command: Callable[[], None]
    state: str

    def __init__(
        self,
        master: Frame,
        text: str,
        command: Callable[[], None],
        tooltip: str | None = None,
    ) -> None:
        super().__init__(master, fg_color="transparent")
        self.frame = CTkFrame(self.winfo_toplevel(), fg_color=CTkm.theme["LabelComponent"]["fg_color"])
        self.pack(fill=ctk.X, expand=True)
        self.text = text
        self.tooltip = tooltip
        self.command = command

    def create(self):
        button = CTkButton(self, text=self.text, command=self.command)
        button.pack(fill=ctk.X, pady=5)
        if self.tooltip is not None:
            button.bind("<Enter>", self.enter_event)
            button.bind("<Leave>", self.leave_event)
            CTkLabel(self.frame, text=self.tooltip, fg_color=CTkm.theme["LabelComponent"]["fg_color"], justify=ctk.LEFT).pack(padx=5, pady=0)

        return self

    def enter_event(self, event):
        assert self.tooltip is not None
        self.frame.place(x=self.winfo_rootx() - self.frame.master.winfo_rootx(), y=self.winfo_rooty() - self.frame.master.winfo_rooty() + 35)

    def leave_event(self, event):
        assert self.tooltip is not None
        self.frame.place_forget()

    def destroy(self):
        self.frame.destroy()
        return super().destroy()


class FilePathComponent(EntryComponent):
    variable: PathVar

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.command.append((i18n.t("app.component.reference"), self.reference_callback))

    def reference_callback(self, variable: PathVar):
        path = filedialog.askopenfilename(title=self.text, initialdir=variable.get())
        if path != "":
            variable.set_path(Path(path))


class DirectoryPathComponent(EntryComponent):
    variable: PathVar

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.command.append((i18n.t("app.component.reference"), self.reference_callback))

    def reference_callback(self, variable: PathVar):
        path = filedialog.askdirectory(title=self.text, initialdir=variable.get())
        if path != "":
            variable.set_path(Path(path))


class OptionMenuComponent(CTkFrame):
    variable: StringVar
    text: str
    values: list[str]
    command: Callable[[str], None] | None
    tooltip: str | None

    def __init__(self, master: Frame, text: str, variable: StringVar, values: list[str], command: Callable[[str], None] | None = None, tooltip: str | None = None):
        super().__init__(master, fg_color="transparent")
        self.pack(fill=ctk.X, expand=True)
        self.text = text
        self.variable = variable
        self.values = values
        self.command = command
        self.tooltip = tooltip

    def create(self):
        required = self.variable.get() not in self.values
        LabelComponent(self, text=self.text, tooltip=self.tooltip, required=required).create()
        CTkOptionMenu(self, values=self.values, variable=self.variable, command=self.command).pack(side=ctk.LEFT, fill=ctk.BOTH, expand=True)
        return self


class OptionMenuTupleComponent(CTkFrame):
    variable: StringVar
    shadow_variable: StringVar
    text: str
    values: list[tuple[Any, str]]
    command: Callable[[str], None] | None
    tooltip: str | None

    def __init__(self, master: Frame, text: str, variable: StringVar, values: list[tuple[Any, str]], command: Callable[[str], None] | None = None, tooltip: str | None = None):
        super().__init__(master, fg_color="transparent")
        self.pack(fill=ctk.X, expand=True)
        self.text = text
        self.variable = variable
        default = [x[1] for x in values if x[0] == variable.get()]
        self.shadow_variable = StringVar(value=default[0] if len(default) else None)
        self.values = values
        self.command = command
        self.tooltip = tooltip

    def create(self):
        required = self.shadow_variable.get() not in [x[1] for x in self.values]
        LabelComponent(self, text=self.text, tooltip=self.tooltip, required=required).create()
        values = [x[1] for x in self.values]

        CTkOptionMenu(self, values=values, variable=self.shadow_variable, command=self.callback).pack(side=ctk.LEFT, fill=ctk.BOTH, expand=True)
        return self

    def callback(self, text: str):
        var = [x[0] for x in self.values if x[1] == text][0]
        self.variable.set(var)
        if self.command is not None:
            self.command(var)


class PaddingComponent(CTkFrame):
    def __init__(self, master: Frame, width: int = 0, height: int = 0):
        super().__init__(master, fg_color="transparent")
        self.pack(fill=ctk.X, expand=True)
        self.width = width
        self.height = height

    def create(self):
        CTkBaseClass(self, width=self.width, height=self.height).pack(side=ctk.LEFT, fill=ctk.BOTH, expand=True)
        return self


class ConfirmWindow(CTkToplevel):
    command: Callable
    text: str

    def __init__(self, master: Frame, command: Callable, text: str):
        super().__init__(master)
        self.geometry("300x100")
        self.command = command
        self.text = text

    def create(self):
        CTkLabel(self, text=self.text).pack(side=ctk.TOP, fill=ctk.X)
        CTkButton(self, text=i18n.t("app.component.yes"), command=self.yes).pack(side=ctk.LEFT, fill=ctk.X, expand=True, padx=10)
        CTkButton(self, text=i18n.t("app.component.no"), command=self.no).pack(side=ctk.LEFT, fill=ctk.X, expand=True, padx=10)

    def yes(self):
        try:
            self.command()
        except Exception:
            self.destroy()
            raise
        self.destroy()

    def no(self):
        self.destroy()


class CTkProgressWindow(CTkToplevel):
    """Shows an UpdateProgress, which another thread advances, until the window is destroyed."""

    INTERVAL_MS = 100
    # The speed is the average of this many seconds, so that it does not jump around
    SPEED_SECONDS = 3

    progress: UpdateProgress
    phase: CTkLabel
    amount: CTkLabel
    bar: CTkProgressBar
    speed: CTkLabel
    samples: deque[tuple[float, UpdatePhase, int]]

    def __init__(self, master: Misc, progress: UpdateProgress):
        super().__init__(master)
        self.title(i18n.t("app.component.progress"))
        self.geometry("360x130")
        self.resizable(False, False)
        self.progress = progress
        self.phase = CTkLabel(self, justify=ctk.LEFT, anchor=ctk.W)
        self.amount = CTkLabel(self, justify=ctk.LEFT, anchor=ctk.W)
        self.bar = CTkProgressBar(self, width=360)
        self.speed = CTkLabel(self, justify=ctk.LEFT, anchor=ctk.W)
        self.samples = deque()

        self.deiconify()
        self.lift()
        self.focus_force()

    def create(self):
        self.phase.pack(fill=ctk.X, padx=10, pady=(10, 0))
        self.amount.pack(fill=ctk.X, padx=10)
        self.bar.pack(fill=ctk.X, padx=10)
        self.speed.pack(fill=ctk.X, padx=10, pady=(0, 10))
        self.refresh()
        return self

    def refresh(self):
        if not self.winfo_exists():
            return
        phase, done, total = self.progress.read()
        share = done / total if total > 0 else 1
        self.phase.configure(text=self.phase_text(phase))
        self.amount.configure(text=f"{share * 100:.1f}%    {self.size_text(done)} / {self.size_text(total)}")
        self.bar.set(share)
        self.speed.configure(text=self.speed_text(phase, done, total))
        self.after(self.INTERVAL_MS, self.refresh)

    @staticmethod
    def phase_text(phase: UpdatePhase) -> str:
        if phase == UpdatePhase.CHECK:
            return i18n.t("app.component.progress_check")
        return i18n.t("app.component.progress_download")

    def speed_text(self, phase: UpdatePhase, done: int, total: int) -> str:
        """The download speed and the time left. Empty while checking, which is over before a speed means anything."""
        now = time.monotonic()
        self.samples.append((now, phase, done))
        while self.samples[0][1] != phase or now - self.samples[0][0] > self.SPEED_SECONDS:
            self.samples.popleft()
        since, _, done_then = self.samples[0]
        if phase != UpdatePhase.DOWNLOAD or done == done_then:
            return ""
        speed = (done - done_then) / (now - since)
        left = i18n.t("app.component.progress_left", time=self.time_text((total - done) / speed))
        return f"{self.size_text(speed)}/s    {left}"

    @staticmethod
    def size_text(size: float) -> str:
        for unit in ("B", "KB", "MB"):
            if size < 1024:
                return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.2f} GB"

    @staticmethod
    def time_text(seconds: float) -> str:
        minutes, seconds = divmod(round(seconds), 60)
        hours, minutes = divmod(minutes, 60)
        return f"{hours}:{minutes:02}:{seconds:02}" if hours else f"{minutes}:{seconds:02}"
