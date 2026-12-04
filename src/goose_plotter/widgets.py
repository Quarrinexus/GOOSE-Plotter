"""Tk widgets used by the main window: the line editor with its colour picker,
the axes editor, the layout grid and the overwrite question."""

import tkinter as tk
from tkinter import ttk
from typing import ClassVar

import numpy as np
from matplotlib.colors import hsv_to_rgb, rgb_to_hsv, to_hex, to_rgb
from PIL import Image, ImageDraw, ImageTk

from goose_plotter import colourmaps, theme
from goose_plotter.model import (
    AUTO_MARKER_SIZE,
    GRID_AXES,
    GRID_STYLES,
    GRIDS,
    LEGENDS,
    MARKERS,
    MAX_GRID,
    PALETTE,
    RANGES,
    STYLES,
)

SELECTED = "#e8a33d"  # frame around the selected panel


def key_of(mapping, text):
    """The key of a {key: text} menu dict whose text is `text`, as a Combobox gives it back."""
    return next(k for k, v in mapping.items() if v == text)


class Tooltip:
    """A note under `widget` while the mouse rests on it, for buttons that are
    only a picture."""

    DELAY = 500  # ms

    def __init__(self, widget, text):
        self.widget, self.text = widget, text
        self.pending = self.tip = None
        widget.bind("<Enter>", self._schedule, add="+")
        for event in ("<Leave>", "<ButtonPress>"):
            widget.bind(event, self._hide, add="+")

    def _schedule(self, _event=None):
        self._hide()
        self.pending = self.widget.after(self.DELAY, self._show)

    def _show(self):
        self.pending = None
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        tk.Label(
            self.tip,
            text=self.text,
            background=theme.SURFACE,
            foreground=theme.TEXT,
            relief=tk.SOLID,
            borderwidth=1,
            padx=6,
            pady=2,
        ).pack()
        self.tip.update_idletasks()
        x = (
            self.widget.winfo_rootx()
            + self.widget.winfo_width()
            - self.tip.winfo_reqwidth()
        )
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 2
        self.tip.wm_geometry(f"+{max(x, 0)}+{y}")

    def _hide(self, _event=None):
        if self.pending:
            self.widget.after_cancel(self.pending)
            self.pending = None
        if self.tip:
            self.tip.destroy()
            self.tip = None


class ColourPicker(ttk.Frame):
    """Hue/saturation field plus a brightness strip; calls `on_change('#rrggbb')`."""

    FIELD_BRIGHTNESS = 200 / 255  # the field is drawn at this brightness

    def __init__(self, parent, on_change, width=230, height=160, strip=20):
        super().__init__(parent)
        self.on_change = on_change
        self.w, self.h, self.strip_w = width, height, strip
        self.hsv = np.array([0.0, 0.0, 1.0])

        self.field = tk.Canvas(
            self, width=width, height=height, highlightthickness=0, cursor="crosshair"
        )
        self.field.pack(side=tk.LEFT)
        self.strip = tk.Canvas(
            self,
            width=strip,
            height=height,
            highlightthickness=0,
            cursor="sb_v_double_arrow",
        )
        self.strip.pack(side=tk.LEFT, padx=(4, 0))

        # Hue runs right to left (red, magenta, blue, ... red), saturation
        # from full at the top to grey at the bottom.
        hue = 1 - np.arange(width) / width
        sat = 1 - np.arange(height) / (height - 1)
        hsv = np.stack(
            np.broadcast_arrays(hue[None, :], sat[:, None], self.FIELD_BRIGHTNESS),
            axis=-1,
        )
        self.field_image = self._photo(hsv)
        self.field.create_image(0, 0, anchor=tk.NW, image=self.field_image)
        self.strip_item = self.strip.create_image(0, 0, anchor=tk.NW)
        self.field_mark = self.field.create_oval(0, 0, 0, 0, outline="white", width=2)
        self.strip_mark = self.strip.create_rectangle(
            0, 0, 0, 0, outline="white", width=2
        )

        for event in ("<Button-1>", "<B1-Motion>"):
            self.field.bind(event, self._on_field)
            self.strip.bind(event, self._on_strip)

    @staticmethod
    def _photo(hsv):
        return ImageTk.PhotoImage(
            Image.fromarray((hsv_to_rgb(hsv) * 255).astype(np.uint8))
        )

    def colour(self):
        r, g, b = hsv_to_rgb(self.hsv)
        return to_hex((r, g, b))

    def set(self, colour):
        """Show `colour` without calling on_change."""
        hsv = rgb_to_hsv(to_rgb(colour))
        if hsv[1] == 0:  # grey has no hue; keep the marker's current one
            hsv[0] = self.hsv[0]
        self.hsv = hsv
        self._draw()

    def _draw(self):
        h, s, v = self.hsv
        x, y = (1 - h) * (self.w - 1), (1 - s) * (self.h - 1)
        self.field.coords(self.field_mark, x - 5, y - 5, x + 5, y + 5)
        # Brightness strip for the current hue and saturation, bright at the top.
        values = 1 - np.arange(self.h) / (self.h - 1)
        hsv = np.stack(
            np.broadcast_arrays(h, s, values[:, None] * np.ones(self.strip_w)), axis=-1
        )
        self.strip_image = self._photo(hsv)
        self.strip.itemconfigure(self.strip_item, image=self.strip_image)
        y = (1 - v) * (self.h - 1)
        self.strip.coords(self.strip_mark, 1, y - 2, self.strip_w - 1, y + 2)

    def _on_field(self, event):
        self.hsv[0] = 1 - min(max(event.x / (self.w - 1), 0), 1)
        self.hsv[1] = 1 - min(max(event.y / (self.h - 1), 0), 1)
        self._draw()
        self.on_change(self.colour())

    def _on_strip(self, event):
        self.hsv[2] = 1 - min(max(event.y / (self.h - 1), 0), 1)
        self._draw()
        self.on_change(self.colour())


class LayoutPicker(tk.Toplevel):
    """The plot's layout. Hover the Word-style grid and click for an even grid
    of rows x columns; below it, set each row's number of panels with - and +,
    or add and remove rows. Changes apply as they're made, `on_counts(counts)`;
    Even sizes, `on_even()`, undoes divider drags. `show(layout)` follows
    changes made elsewhere (undo)."""

    CELL, GAP = 26, 3

    def __init__(self, parent, layout, on_counts, on_even):
        super().__init__(parent)
        self.title("Layout")
        self.resizable(False, False)
        self.transient(parent)
        self.on_counts, self.counts = on_counts, layout.counts
        body = ttk.Frame(self, padding=10)
        body.pack(fill=tk.BOTH, expand=True)
        size = MAX_GRID * (self.CELL + self.GAP) + self.GAP
        self.grid_canvas = tk.Canvas(
            body,
            width=size,
            height=size,
            highlightthickness=0,
            background=theme.SURFACE,
            cursor="hand2",
        )
        self.grid_canvas.pack()
        self.label = ttk.Label(body, anchor=tk.CENTER)
        self.label.pack(fill=tk.X, pady=(4, 8))
        self.cells = {}
        for r in range(MAX_GRID):
            for c in range(MAX_GRID):
                x0 = self.GAP + c * (self.CELL + self.GAP)
                y0 = self.GAP + r * (self.CELL + self.GAP)
                self.cells[r, c] = self.grid_canvas.create_rectangle(
                    x0, y0, x0 + self.CELL, y0 + self.CELL, width=1
                )
        self.grid_canvas.bind("<Motion>", self._hover)
        self.grid_canvas.bind("<Leave>", lambda _: self._show(self.counts))
        self.grid_canvas.bind("<Button-1>", self._click)
        ttk.Label(body, text="Panels in each row", foreground=theme.MUTED).pack(
            anchor=tk.W
        )
        self.rows_frame = ttk.Frame(body)
        self.rows_frame.pack(fill=tk.X, pady=(2, 6))
        self.row_counts = []  # each row's number label
        buttons = ttk.Frame(body)
        buttons.pack(fill=tk.X)
        buttons.columnconfigure((0, 1, 2), weight=1)
        self.add_row = ttk.Button(
            buttons,
            text="Add row",
            command=lambda: self._change(self.counts + self.counts[-1:]),
        )
        self.add_row.grid(row=0, column=0, sticky="ew")
        self.remove_row = ttk.Button(
            buttons, text="Remove row", command=lambda: self._change(self.counts[:-1])
        )
        self.remove_row.grid(row=0, column=1, sticky="ew", padx=6)
        ttk.Button(buttons, text="Even sizes", command=on_even).grid(
            row=0, column=2, sticky="ew"
        )
        self.bind("<Escape>", lambda _: self.destroy())
        self.show(layout)
        self.focus_set()

    def show(self, layout):
        """Show `layout`'s rows; the row controls are made again only when the
        number of rows changes, so a click never destroys its own button."""
        self.counts = layout.counts
        if len(self.row_counts) != layout.rows:
            for child in self.rows_frame.winfo_children():
                child.destroy()
            self.row_counts = []
            for r in range(layout.rows):
                ttk.Label(self.rows_frame, text=f"Row {r + 1}").grid(
                    row=r, column=0, sticky="w"
                )
                ttk.Button(
                    self.rows_frame,
                    text="-",
                    width=2,
                    style="Box.TButton",
                    command=lambda r=r: self._step(r, -1),
                ).grid(row=r, column=1, padx=(10, 4), pady=1)
                count = ttk.Label(self.rows_frame, width=2, anchor=tk.CENTER)
                count.grid(row=r, column=2)
                ttk.Button(
                    self.rows_frame,
                    text="+",
                    width=2,
                    style="Box.TButton",
                    command=lambda r=r: self._step(r, 1),
                ).grid(row=r, column=3, padx=(4, 0), pady=1)
                self.row_counts.append(count)
        for label, n in zip(self.row_counts, self.counts):
            label["text"] = str(n)
        self.add_row.state(["!disabled" if layout.rows < MAX_GRID else "disabled"])
        self.remove_row.state(["!disabled" if layout.rows > 1 else "disabled"])
        self._show(self.counts)

    def _change(self, counts):
        if counts and counts != self.counts:
            self.on_counts(tuple(counts))

    def _step(self, row, by):
        n = min(max(self.counts[row] + by, 1), MAX_GRID)
        self._change(self.counts[:row] + (n,) + self.counts[row + 1 :])

    def _cell_at(self, event):
        step = self.CELL + self.GAP
        r = min(max(int((event.y - self.GAP) // step), 0), MAX_GRID - 1)
        c = min(max(int((event.x - self.GAP) // step), 0), MAX_GRID - 1)
        return r + 1, c + 1

    def _show(self, counts):
        """Light the cells of `counts`, a panel count per row."""
        for (r, c), item in self.cells.items():
            on = r < len(counts) and c < counts[r]
            self.grid_canvas.itemconfigure(
                item,
                fill=SELECTED if on else theme.BACKGROUND,
                outline="#b5781c" if on else theme.BORDER,
            )
        even = len(set(counts)) == 1
        self.label["text"] = (
            f"{len(counts)} × {counts[0]}"
            if even
            else " + ".join(str(n) for n in counts) + " panels"
        )

    def _hover(self, event):
        rows, cols = self._cell_at(event)
        self._show((cols,) * rows)

    def _click(self, event):
        rows, cols = self._cell_at(event)
        self._change((cols,) * rows)


class OverwriteDialog(tk.Toplevel):
    """Modal. `replace` says whether to write over the file, and `dont_ask`
    whether the box to stop asking was ticked (it's off to start with)."""

    def __init__(self, parent, name, folder):
        super().__init__(parent)
        self.title("Replace file?")
        self.resizable(False, False)
        self.transient(parent)
        self.replace = False
        self.dont_ask = tk.BooleanVar(value=False)
        body = ttk.Frame(self, padding=14)
        body.pack(fill=tk.BOTH, expand=True)
        ttk.Label(
            body, text=f"{name} already exists in {folder}.", wraplength=360
        ).pack(anchor=tk.W)
        ttk.Label(
            body, text="Replace it with this figure?", foreground=theme.MUTED
        ).pack(anchor=tk.W, pady=(4, 0))
        ttk.Checkbutton(body, text="Don't ask me again", variable=self.dont_ask).pack(
            anchor=tk.W, pady=(12, 0)
        )
        buttons = ttk.Frame(body)
        buttons.pack(anchor=tk.E, pady=(14, 0))
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side=tk.RIGHT)
        # Not the default: Enter shouldn't write over data by accident.
        ttk.Button(buttons, text="Replace", command=self._replace).pack(
            side=tk.RIGHT, padx=(0, 6)
        )
        self.bind("<Escape>", lambda _: self.destroy())
        self.grab_set()
        self.focus_set()

    def _replace(self):
        self.replace = True
        self.destroy()


class FitResultsPopup(tk.Toplevel):
    """The details of a fit as selectable text, and Export (`export(report, popup)` writes the numbers to a file)."""

    def __init__(self, parent, text, report, export):
        super().__init__(parent)
        self.title("Fit Results")
        self.transient(parent)
        body = ttk.Frame(self, padding=14)
        body.pack(fill=tk.BOTH, expand=True)
        box = tk.Text(
            body,
            width=44,
            height=min(24, text.count("\n") + 1),
            wrap=tk.NONE,
            relief=tk.FLAT,
            font="TkFixedFont",
        )
        box.insert("1.0", text)
        box["state"] = "disabled"
        box.pack(fill=tk.BOTH, expand=True)
        buttons = ttk.Frame(body)
        buttons.pack(anchor=tk.E, pady=(10, 0))
        ttk.Button(buttons, text="Close", command=self.destroy).pack(side=tk.RIGHT)
        ttk.Button(buttons, text="Export", command=lambda: export(report, self)).pack(
            side=tk.RIGHT, padx=(0, 6)
        )
        ttk.Button(buttons, text="Copy", command=lambda: self._copy(text)).pack(
            side=tk.RIGHT, padx=(0, 6)
        )
        self.bind("<Escape>", lambda _: self.destroy())
        self.focus_set()

    def _copy(self, text):
        self.clipboard_clear()
        self.clipboard_append(text)


class SaveOptionsPopup(tk.Toplevel):
    """How Save figure writes the figure: its size (as on screen, or typed in
    inches or cm), dpi and background. Changes apply as they're made, through
    `on_change(options)`, which returns why they can't be used, or ""."""

    DEFAULTS: ClassVar = {
        "size": "screen",
        "width": 6.0,
        "height": 4.0,
        "unit": "in",
        "dpi": 200,
        "transparent": False,
    }
    CM = 2.54  # per inch

    def __init__(self, parent, options, screen_inches, on_change):
        super().__init__(parent)
        self.title("Save options")
        self.resizable(False, False)
        self.transient(parent)
        self.on_change, self.screen = on_change, screen_inches
        self.size_choice = tk.StringVar(value=options["size"])
        self.unit = tk.StringVar(value=options["unit"])
        scale = self.CM if options["unit"] == "cm" else 1
        self.width = tk.StringVar(value=f"{options['width'] * scale:.3g}")
        self.height = tk.StringVar(value=f"{options['height'] * scale:.3g}")
        self.dpi = tk.StringVar(value=str(options["dpi"]))
        self.transparent = tk.BooleanVar(value=options["transparent"])
        body = ttk.Frame(self, padding=12)
        body.pack(fill=tk.BOTH, expand=True)

        ttk.Label(body, text="Size", foreground=theme.MUTED).pack(anchor=tk.W)
        row = ttk.Frame(body)
        row.pack(anchor=tk.W, pady=(2, 0))
        for key, text in (("screen", "As on screen"), ("custom", "Custom")):
            ttk.Radiobutton(
                row,
                text=text,
                variable=self.size_choice,
                value=key,
                style="Toolbutton",
                command=self._apply,
            ).pack(side=tk.LEFT, padx=(0, 4))
        row = ttk.Frame(body)
        row.pack(anchor=tk.W, pady=(6, 0))
        ttk.Label(row, text="Width").pack(side=tk.LEFT)
        self.boxes = [ttk.Entry(row, textvariable=self.width, width=7)]
        self.boxes[0].pack(side=tk.LEFT, padx=(4, 8))
        ttk.Label(row, text="Height").pack(side=tk.LEFT)
        self.boxes.append(ttk.Entry(row, textvariable=self.height, width=7))
        self.boxes[1].pack(side=tk.LEFT, padx=(4, 8))
        self.units = []
        for key in ("in", "cm"):
            button = ttk.Radiobutton(
                row,
                text=key,
                variable=self.unit,
                value=key,
                style="Toolbutton",
                command=self._change_unit,
            )
            button.pack(side=tk.LEFT, padx=(0, 4))
            self.units.append(button)

        ttk.Label(body, text="Resolution", foreground=theme.MUTED).pack(
            anchor=tk.W, pady=(10, 0)
        )
        row = ttk.Frame(body)
        row.pack(anchor=tk.W, pady=(2, 0))
        ttk.Label(row, text="DPI").pack(side=tk.LEFT)
        dpi = ttk.Entry(row, textvariable=self.dpi, width=7)
        dpi.pack(side=tk.LEFT, padx=(4, 8))
        self.pixels = ttk.Label(row, foreground=theme.HINT)
        self.pixels.pack(side=tk.LEFT)

        ttk.Label(body, text="Background", foreground=theme.MUTED).pack(
            anchor=tk.W, pady=(10, 0)
        )
        ttk.Checkbutton(
            body, text="Transparent", variable=self.transparent, command=self._apply
        ).pack(anchor=tk.W, pady=(2, 0))

        self.problem = ttk.Label(body, foreground=theme.ERROR, wraplength=300)
        self.problem.pack(anchor=tk.W, pady=(10, 0))
        ttk.Label(
            body,
            text="Enter in a box applies; kept for every figure",
            foreground=theme.HINT,
        ).pack(anchor=tk.W)
        ttk.Button(body, text="Close", command=self.destroy).pack(
            anchor=tk.E, pady=(6, 0)
        )
        for box in (*self.boxes, dpi):
            for key in ("<Return>", "<KP_Enter>"):
                box.bind(key, lambda _: self._apply())
            box.bind("<FocusOut>", lambda _: self._apply())
        self.bind("<Escape>", lambda _: self.destroy())
        self._show()

    def _change_unit(self):
        """Show the typed size in the other unit (it's kept in inches)."""
        factor = self.CM if self.unit.get() == "cm" else 1 / self.CM
        for var in (self.width, self.height):
            try:
                var.set(f"{float(var.get()) * factor:.3g}")
            except ValueError:
                pass
        self._apply()

    def options(self):
        """The boxes as options, or raises ValueError saying what's wrong."""
        scale = self.CM if self.unit.get() == "cm" else 1
        try:
            width, height = (
                float(self.width.get()) / scale,
                float(self.height.get()) / scale,
            )
        except ValueError:
            raise ValueError("Width and height need to be numbers.") from None
        try:
            dpi = int(float(self.dpi.get()))
        except ValueError:
            raise ValueError("DPI needs to be a number.") from None
        if not (width > 0 and height > 0):
            raise ValueError("Width and height need to be more than 0.")
        if not 10 <= dpi <= 2400:
            raise ValueError("DPI needs to be from 10 to 2400.")
        return {
            "size": self.size_choice.get(),
            "width": width,
            "height": height,
            "unit": self.unit.get(),
            "dpi": dpi,
            "transparent": self.transparent.get(),
        }

    def _apply(self):
        try:
            options = self.options()
        except ValueError as err:
            self.problem["text"] = str(err)
            return
        self.problem["text"] = self.on_change(options)
        self._show()

    def _show(self):
        """Grey out the size boxes when it's as on screen, and give the size in pixels."""
        custom = self.size_choice.get() == "custom"
        for widget in (*self.boxes, *self.units):
            widget.state(["!disabled" if custom else "disabled"])
        try:
            options = self.options()
        except ValueError:
            self.pixels["text"] = ""
            return
        inches = (options["width"], options["height"]) if custom else self.screen
        self.pixels["text"] = (
            f"{round(inches[0] * options['dpi'])} x {round(inches[1] * options['dpi'])} pixels"
        )


# Dash patterns for the previews, in multiples of the line width (as matplotlib's).
DASHES = {"-": None, "--": (3.7, 1.6), ":": (1, 1.65), "-.": (6.4, 1.6, 1, 1.6)}


def line_sample(style, marker, colour, width=1.0, size=(44, 16)):
    """A small picture of a line: its style (a key of STYLES), marker (a key
    of MARKERS) and colour. Drawn 4x and shrunk, for
    smooth edges."""
    k = 4
    w, h = size[0] * k, size[1] * k
    image = Image.new("RGBA", (w, h))
    draw = ImageDraw.Draw(image)
    lw = (
        max(1.0, width * 1.6) * k
    )  # a little heavier than on the plot, to read at this size
    y = h / 2
    pattern = DASHES.get(style)
    if style != "none":
        if pattern is None:
            draw.line((0, y, w, y), fill=colour, width=round(lw))
        else:
            x, i = 0.0, 0
            while x < w:
                length = pattern[i % len(pattern)] * lw
                if i % 2 == 0:
                    draw.line(
                        (x, y, min(x + length, w), y), fill=colour, width=round(lw)
                    )
                x, i = x + length, i + 1
    r = 2.6 * k
    for cx in (w * 0.2, w * 0.5, w * 0.8) if marker else ():
        box = (cx - r, y - r, cx + r, y + r)
        if marker == ".":
            draw.ellipse((cx - r / 2, y - r / 2, cx + r / 2, y + r / 2), fill=colour)
        elif marker == "o":
            draw.ellipse(box, fill=colour)
        elif marker == "s":
            draw.rectangle(box, fill=colour)
        elif marker == "^":
            draw.polygon(((cx - r, y + r), (cx + r, y + r), (cx, y - r)), fill=colour)
        elif marker == "x":
            draw.line(box, fill=colour, width=k * 2)
            draw.line((cx - r, y + r, cx + r, y - r), fill=colour, width=k * 2)
    return ImageTk.PhotoImage(image.resize(size, Image.Resampling.LANCZOS))


def map_sample(name, ticked=False, size=(64, 12), tick=16):
    """A small picture of colour map `name`: a strip from end to end, or for
    a stepped map (and Classic's palette) its colours side by side, with room
    before it for a tick. Tk menus draw no indicator beside an image, so the
    chosen map's picture has the tick drawn in."""
    colours = list(PALETTE) if name == "classic" else colourmaps.strip(name)
    image = Image.new("RGBA", (tick + size[0], size[1]))
    draw = ImageDraw.Draw(image)
    if ticked:
        draw.line(((2, 6), (5, 10), (11, 2)), fill=theme.TEXT, width=2)
    step = size[0] / len(colours)
    for i, colour in enumerate(colours):
        draw.rectangle(
            (tick + round(i * step), 0, tick + round((i + 1) * step), size[1]),
            fill=colour,
        )
    return ImageTk.PhotoImage(image)


class LineStylePopup(tk.Toplevel):
    """Colour, line style, width, marker and its size, and legend name for the selected line,
    in its own window. Changes apply as they're made: `on_colour('#rrggbb')`,
    `on_reset()` for the automatic colour, `on_map(name)` for the colour map
    automatic colours come from (every panel's), and `on_change(merge,
    **settings)` for the rest, with `merge` true while a slider is being dragged."""

    WIDTHS = (0.2, 5.0)
    SIZES = (1.0, 12.0)

    def __init__(self, parent, on_change, on_colour, on_reset, on_map):
        super().__init__(parent)
        self.title("Line")
        self.resizable(False, False)
        self.transient(parent)
        self.on_change = on_change
        self.loading = False  # while show() fills the controls
        self.images = {}
        self.style, self.marker = tk.StringVar(), tk.StringVar()
        self.width, self.name = tk.DoubleVar(), tk.StringVar()
        self.marker_size = tk.DoubleVar()
        body = ttk.Frame(self, padding=12)
        body.pack(fill=tk.BOTH, expand=True)

        ttk.Label(body, text="Colour", foreground=theme.MUTED).pack(anchor=tk.W)
        row = ttk.Frame(body)
        row.pack(anchor=tk.W, pady=(2, 10))
        self.picker = ColourPicker(row, on_colour)
        self.picker.pack(side=tk.LEFT)
        side = ttk.Frame(row)
        side.pack(side=tk.LEFT, anchor=tk.N, padx=(12, 0))
        self.swatch = tk.Label(side, width=6, height=2, relief=tk.SOLID, borderwidth=1)
        self.swatch.pack(anchor=tk.W)
        self.hex = ttk.Label(side, font="TkFixedFont")
        self.hex.pack(anchor=tk.W, pady=(4, 0))
        ttk.Button(side, text="Automatic", command=on_reset).pack(
            anchor=tk.W, pady=(8, 0)
        )
        # Where Automatic's colours come from: a menu of maps, each with its picture.
        self.colour_map = tk.StringVar()
        self.map_menu = tk.Menu(self, tearoff=0)
        for key, name in colourmaps.MAPS.items():
            self.images["map", key] = map_sample(key)
            self.images["map ticked", key] = map_sample(key, ticked=True)
            self.map_menu.add_radiobutton(
                label=" " + name,
                value=key,
                variable=self.colour_map,
                image=self.images["map", key],
                selectimage=self.images["map ticked", key],
                compound=tk.LEFT,
                indicatoron=False,
                command=lambda key=key: on_map(key),
            )
        maps = ttk.Button(side, text="Colour Maps")
        maps.configure(
            command=lambda: self.map_menu.tk_popup(
                maps.winfo_rootx(), maps.winfo_rooty() + maps.winfo_height()
            )
        )
        maps.pack(anchor=tk.W, pady=(4, 0))

        ttk.Label(body, text="Line", foreground=theme.MUTED).pack(anchor=tk.W)
        row = ttk.Frame(body)
        row.pack(anchor=tk.W, pady=(2, 10))
        self.style_buttons = {}
        for key in STYLES:
            button = ttk.Radiobutton(
                row,
                variable=self.style,
                value=key,
                style="Toolbutton",
                compound=tk.TOP,
                text=STYLES[key],
                command=lambda: self._changed(style=self.style.get()),
            )
            button.pack(side=tk.LEFT, padx=(0, 4))
            self.style_buttons[key] = button

        ttk.Label(body, text="Width", foreground=theme.MUTED).pack(anchor=tk.W)
        row = ttk.Frame(body)
        row.pack(anchor=tk.W, fill=tk.X, pady=(2, 10))
        self.scale = ttk.Scale(
            row,
            from_=self.WIDTHS[0],
            to=self.WIDTHS[1],
            length=220,
            variable=self.width,
            command=lambda _: self._slide("width"),
        )
        self.scale.pack(side=tk.LEFT)
        self.scale.bind("<ButtonRelease-1>", lambda _: self._changed())  # the drag ends
        self.width_label = ttk.Label(row, width=9)
        self.width_label.pack(side=tk.LEFT, padx=(8, 0))
        ttk.Button(row, text="Auto", command=lambda: self._changed(width=None)).pack(
            side=tk.LEFT
        )

        ttk.Label(body, text="Marker", foreground=theme.MUTED).pack(anchor=tk.W)
        row = ttk.Frame(body)
        row.pack(anchor=tk.W, pady=(2, 4))
        self.marker_buttons = {}
        for key in MARKERS:
            button = ttk.Radiobutton(
                row,
                variable=self.marker,
                value=key,
                style="Toolbutton",
                compound=tk.TOP,
                text=MARKERS[key],
                command=lambda: self._changed(marker=self.marker.get()),
            )
            button.pack(side=tk.LEFT, padx=(0, 4))
            self.marker_buttons[key] = button
        # Its size, like Width: the slider's text says when it's the automatic one.
        row = ttk.Frame(body)
        row.pack(anchor=tk.W, fill=tk.X, pady=(0, 10))
        ttk.Label(row, text="Size", width=5).pack(side=tk.LEFT)
        self.size_scale = ttk.Scale(
            row,
            from_=self.SIZES[0],
            to=self.SIZES[1],
            length=180,
            variable=self.marker_size,
            command=lambda _: self._slide("size"),
        )
        self.size_scale.pack(side=tk.LEFT)
        self.size_scale.bind("<ButtonRelease-1>", lambda _: self._changed())
        self.size_label = ttk.Label(row, width=9)
        self.size_label.pack(side=tk.LEFT, padx=(8, 0))
        self.size_auto = ttk.Button(
            row, text="Auto", command=lambda: self._changed(marker_size=None)
        )
        self.size_auto.pack(side=tk.LEFT)

        ttk.Label(body, text="Name in the legend", foreground=theme.MUTED).pack(
            anchor=tk.W
        )
        row = ttk.Frame(body)
        row.pack(anchor=tk.W, pady=(2, 0))
        entry = ttk.Entry(row, textvariable=self.name, width=40)
        entry.pack(side=tk.LEFT)
        ttk.Button(row, text="Auto", command=lambda: self._changed(label=None)).pack(
            side=tk.LEFT, padx=(6, 0)
        )
        ttk.Label(
            body,
            text="Enter applies; clear it for none, Auto for the automatic one",
            foreground=theme.HINT,
        ).pack(anchor=tk.W)
        for key in ("<Return>", "<KP_Enter>"):
            entry.bind(key, lambda _: self._changed(label=self.name.get().strip()))
        ttk.Button(body, text="Close", command=self.destroy).pack(
            anchor=tk.E, pady=(10, 0)
        )
        self.bind("<Escape>", lambda _: self.destroy())

    def _slide(self, which):
        """A drag of the width or size slider; one undo step until it ends."""
        if self.loading:
            return
        value = round((self.width if which == "width" else self.marker_size).get(), 1)
        (self.width_label if which == "width" else self.size_label)["text"] = (
            f"{value:g}"
        )
        self._changed(
            merge=True, **{"width" if which == "width" else "marker_size": value}
        )

    def _changed(self, merge=False, **settings):
        if not self.loading:
            self.on_change(merge, **settings)

    def show(
        self,
        line,
        colour,
        move_picker=True,
        auto_name="",
        colour_map=colourmaps.DEFAULT,
    ):
        """Show `line`'s settings, its previews in `colour`, without calling back;
        `auto_name` is its automatic legend name, shown when it has no name of its
        own, and `colour_map` the map ticked in Colour Maps.

        `move_picker` false: the colour came from the picker, which already shows
        it; moving it would round-trip through hex."""
        self.loading = True
        try:
            self.swatch["background"] = colour
            self.hex["text"] = colour
            if move_picker:
                self.picker.set(colour)
            self.style.set(line.style)
            self.colour_map.set(colour_map)
            self.marker.set(line.marker)
            width = line.auto_width if line.width is None else line.width
            self.width.set(width)
            self.width_label["text"] = f"{width:g}" + (
                " (auto)" if line.width is None else ""
            )
            size = AUTO_MARKER_SIZE if line.marker_size is None else line.marker_size
            self.marker_size.set(size)
            self.size_label["text"] = f"{size:g}" + (
                " (auto)" if line.marker_size is None else ""
            )
            # Only a line with markers has a size to set.
            for widget in (self.size_scale, self.size_auto):
                widget.state(["!disabled" if line.marker else "disabled"])
            self.name.set(auto_name if line.label is None else line.label)
            # The lines alone and the markers alone, heavy enough to tell apart.
            for key, button in self.style_buttons.items():
                self.images["style", key] = line_sample(key, "", colour, 1.6)
                button["image"] = self.images["style", key]
            for key, button in self.marker_buttons.items():
                self.images["marker", key] = line_sample("none", key, colour)
                button["image"] = self.images["marker", key]
        finally:
            self.loading = False


class AxesPopup(tk.Toplevel):
    """The selected panel's ranges, title, axis labels, legend and grid, in their
    own window. Enter in a box, or a legend or grid button, calls `on_apply()`,
    which reads `values()`; Use current view calls `on_use_view()`, and a
    text's Auto `on_auto(name)`. The Ticks box is for every panel, not just
    this one: it calls `on_ticks(inward)`."""

    # Panel field -> its buttons' texts, for the Grid rows.
    GRID_ROWS = (
        ("grid", "show", GRIDS),
        ("grid_axis", "axis", GRID_AXES),
        ("grid_style", "style", GRID_STYLES),
    )

    TEXTS = (("title", "Title"), ("x_label", "x label"), ("y_label", "y label"))

    def __init__(self, parent, on_apply, on_use_view, ticks_in, on_ticks, on_auto):
        super().__init__(parent)
        self.resizable(False, False)
        self.transient(parent)
        self.ranges = {name: tk.StringVar() for name in RANGES}
        self.texts = {name: tk.StringVar() for name, _ in self.TEXTS}
        self.legend = tk.StringVar()
        self.choices = {name: tk.StringVar() for name, _, _ in self.GRID_ROWS}
        body = ttk.Frame(self, padding=12)
        body.pack(fill=tk.BOTH, expand=True)

        ttk.Label(body, text="Range", foreground=theme.MUTED).pack(anchor=tk.W)
        boxes = []
        for axis in "xy":
            row = ttk.Frame(body)
            row.pack(anchor=tk.W, pady=(2, 0))
            ttk.Label(row, text=f"{axis} from", width=7).pack(side=tk.LEFT)
            for end, name in (("from", f"{axis}_min"), ("to", f"{axis}_max")):
                if end == "to":
                    ttk.Label(row, text="to").pack(side=tk.LEFT, padx=(6, 6))
                box = ttk.Entry(row, textvariable=self.ranges[name], width=12)
                box.pack(side=tk.LEFT)
                boxes.append(box)
        row = ttk.Frame(body)
        row.pack(anchor=tk.W, pady=(6, 10))
        ttk.Button(row, text="Use current view", command=on_use_view).pack(side=tk.LEFT)
        ttk.Label(row, text="blank: automatic", foreground=theme.HINT).pack(
            side=tk.LEFT, padx=(8, 0)
        )

        ttk.Label(body, text="Text", foreground=theme.MUTED).pack(anchor=tk.W)
        for name, label in self.TEXTS:
            row = ttk.Frame(body)
            row.pack(anchor=tk.W, pady=(2, 0))
            ttk.Label(row, text=label, width=7).pack(side=tk.LEFT)
            box = ttk.Entry(row, textvariable=self.texts[name], width=30)
            box.pack(side=tk.LEFT)
            boxes.append(box)
            ttk.Button(
                row, text="Auto", width=5, command=lambda name=name: on_auto(name)
            ).pack(side=tk.LEFT, padx=(6, 0))
        ttk.Label(
            body,
            text="clear for none, Auto for the automatic text; $B$ for maths",
            foreground=theme.HINT,
        ).pack(anchor=tk.W, pady=(0, 10))

        ttk.Label(body, text="Legend", foreground=theme.MUTED).pack(anchor=tk.W)
        keys = list(LEGENDS)
        for chunk in (keys[:3], keys[3:]):  # two rows, to keep the window narrow
            row = ttk.Frame(body)
            row.pack(anchor=tk.W, pady=(2, 0))
            for key in chunk:
                ttk.Radiobutton(
                    row,
                    text=LEGENDS[key],
                    variable=self.legend,
                    value=key,
                    style="Toolbutton",
                    command=on_apply,
                ).pack(side=tk.LEFT, padx=(0, 4))

        ttk.Label(body, text="Grid", foreground=theme.MUTED).pack(
            anchor=tk.W, pady=(10, 0)
        )
        for name, label, texts in self.GRID_ROWS:
            row = ttk.Frame(body)
            row.pack(anchor=tk.W, pady=(2, 0))
            ttk.Label(row, text=label, width=7).pack(side=tk.LEFT)
            for key, text in texts.items():
                ttk.Radiobutton(
                    row,
                    text=text,
                    variable=self.choices[name],
                    value=key,
                    style="Toolbutton",
                    command=on_apply,
                ).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Label(body, text="Ticks", foreground=theme.MUTED).pack(
            anchor=tk.W, pady=(10, 0)
        )
        self.ticks_in = tk.BooleanVar(value=ticks_in)
        ttk.Checkbutton(
            body,
            text="Point inward (all panels)",
            variable=self.ticks_in,
            command=lambda: on_ticks(self.ticks_in.get()),
        ).pack(anchor=tk.W, pady=(2, 0))
        ttk.Label(body, text="Enter in a box applies", foreground=theme.HINT).pack(
            anchor=tk.W, pady=(10, 0)
        )
        ttk.Button(body, text="Close", command=self.destroy).pack(
            anchor=tk.E, pady=(6, 0)
        )
        for box in boxes:
            for key in ("<Return>", "<KP_Enter>"):
                box.bind(key, lambda _: on_apply())
        self.bind("<Escape>", lambda _: self.destroy())

    def values(self):
        """The boxes as typed ({name: text}), and the buttons' keys ({name: key}
        for the legend and grid)."""
        typed = {name: var.get() for name, var in (self.ranges | self.texts).items()}
        chosen = {name: var.get() for name, var in self.choices.items()}
        return typed, {"legend": self.legend.get()} | chosen

    def set_view(self, xlim, ylim):
        for axis, (low, high) in (("x", xlim), ("y", ylim)):
            self.ranges[f"{axis}_min"].set(f"{low:.6g}")
            self.ranges[f"{axis}_max"].set(f"{high:.6g}")

    def show(self, panel, number, auto):
        """Fill the boxes from `panel`, number `number` in the grid; a text left
        automatic shows the one drawn, from `auto` ({name: text})."""
        self.title(f"Axes of panel {number}")
        for name, var in self.ranges.items():
            value = getattr(panel, name)
            var.set("" if value is None else f"{value:.6g}")
        for name, var in self.texts.items():
            text = getattr(panel, name)
            var.set(auto.get(name, "") if text is None else text)
        self.legend.set(panel.legend)
        for name, var in self.choices.items():
            var.set(getattr(panel, name))


class StepList(ttk.Frame):
    """A line's steps, a row each: a click chooses one, `on_choose(index, how)`
    with `how` "" (that one), "toggle" (Ctrl-click: pick it too, or unpick
    it), "range" (Shift-click: every row from the chosen one) or "all"
    (Ctrl+A, index None); a drag moves one, `on_move(old, new)` when the
    button is let go. It grows with its rows from `height` up to `most`,
    then scrolls. Width 1: it takes the column's width."""

    def __init__(self, parent, on_choose, on_move, height=4, most=8):
        super().__init__(parent)
        self.on_choose, self.on_move = on_choose, on_move
        self.least, self.most = height, most
        self.list = tk.Listbox(
            self,
            height=height,
            width=1,
            exportselection=False,
            activestyle="none",
            foreground=theme.TEXT,
            selectbackground=theme.ACCENT_SOFT,
            selectforeground=theme.TEXT,
        )
        scroll = ttk.Scrollbar(self, orient=tk.VERTICAL, command=self.list.yview)
        scroll.pack(side=tk.RIGHT, fill=tk.Y)
        self.list.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.list["yscrollcommand"] = scroll.set
        self.drag = self.target = (
            None  # the row picked up, and where it's been moved to
        )
        self.list.bind("<Button-1>", self._press)
        self.list.bind("<B1-Motion>", self._motion)
        self.list.bind("<ButtonRelease-1>", self._release)
        for key in ("<Control-a>", "<Control-A>"):
            self.list.bind(key, lambda _: self.on_choose(None, "all") or "break")

    def show(self, rows, chosen, off=(), picked=()):
        """`rows`' texts, `chosen` and those in `picked` selected, those in `off` greyed."""
        self.list["height"] = min(max(len(rows), self.least), self.most)
        self.list.delete(0, tk.END)
        for i, text in enumerate(rows):
            self.list.insert(tk.END, text)
            if i in off:
                self.list.itemconfigure(
                    i, foreground=theme.HINT, selectforeground=theme.HINT
                )
        if rows:
            for i in {chosen, *picked}:
                self.list.selection_set(i)
            self.list.see(chosen)

    def _row(self, event):
        """The row under the pointer, or None below the last."""
        i = self.list.nearest(event.y)
        box = self.list.bbox(i)
        return i if box and event.y <= box[1] + box[3] + 2 else None

    def _press(self, event):
        self.list.focus_set()  # so Delete removes the chosen step
        i = self._row(event)
        if i is None:
            return "break"  # a click below the rows chooses nothing
        how = "toggle" if event.state & 0x4 else "range" if event.state & 0x1 else ""
        self.drag = self.target = None if how else i
        self.on_choose(i, how)
        return "break"  # on_choose shows the rows again, choice included

    def _motion(self, event):
        if self.drag is None or self.target is None:
            return
        i = min(max(self.list.nearest(event.y), 0), self.list.size() - 1)
        if i != self.target:  # move the row on screen; the steps move when it's let go
            text = self.list.get(self.target)
            colour = self.list.itemcget(self.target, "foreground")
            self.list.delete(self.target)
            self.list.insert(i, text)
            if colour:
                self.list.itemconfigure(i, foreground=colour, selectforeground=colour)
            self.list.selection_clear(0, tk.END)
            self.list.selection_set(i)
            self.target = i

    def _release(self, _):
        drag, target, self.drag = self.drag, self.target, None
        if drag is not None and target != drag:
            self.on_move(drag, target)


class TabStrip(tk.Canvas):
    """Tabs drawn as in a notebook: each as wide as its text, with slanted sides,
    the chosen one in front and open at the bottom onto what's below it (drawn
    in `open_colour`), a line under the rest. With `on_close`, each tab has a ×
    that closes it (but the last); with `on_add`, a + after the last makes another.

    Width 1, so it takes the room it's given and never widens its parent.
    `spans` holds each tab's (left, right), by key."""

    SLANT = 5  # the sides' slant

    def __init__(
        self,
        parent,
        font,
        on_select,
        open_colour=theme.BACKGROUND,
        on_close=None,
        on_add=None,
        pad=2,
        above=6,
    ):
        """`pad`: room beside each tab's text; `above`: room above and below it."""
        self.font, self.on_select, self.open_colour = font, on_select, open_colour
        self.on_close, self.on_add, self.PAD = on_close, on_add, pad
        self.CLOSE = font.measure("×") + 8  # the ×'s room, and the +'s
        self.tab_height = max(24, font.metrics("linespace") + above)
        super().__init__(
            parent,
            width=1,
            height=self.tab_height + 1,
            highlightthickness=0,
            borderwidth=0,
            background=theme.BACKGROUND,
            cursor="hand2",
        )
        self.tabs, self.chosen, self.hovered = [], None, None
        self.spans, self.close_spans, self.add_span = {}, {}, None
        self.bind("<Configure>", lambda _: self.draw())
        self.bind("<Button-1>", self._click)
        self.bind("<Motion>", self._hover)
        self.bind("<Leave>", self._hover)

    def set_tabs(self, tabs, chosen):
        """Show `tabs`, (key, text) pairs in order, with `chosen` in front."""
        self.tabs, self.chosen = list(tabs), chosen
        slant, pad = self.SLANT, self.PAD
        close = (
            self.CLOSE if self.on_close and len(self.tabs) > 1 else 0
        )  # not the last
        self.spans, self.close_spans, x = {}, {}, 0
        for key, text in self.tabs:  # each overlapping the one before by a slant
            width = self.font.measure(text) + 2 * (slant + pad) + close
            self.spans[key] = (x, x + width)
            if close:
                self.close_spans[key] = (x + width - slant - close, x + width - slant)
            x += width - slant
        self.add_span = (
            (x + slant + 2, x + slant + 2 + self.CLOSE + 4) if self.on_add else None
        )
        self.draw()

    def choose(self, key):
        self.chosen = key
        self.draw()

    def draw(self):
        self.delete("all")
        slant, bottom = self.SLANT, self.tab_height
        self.create_line(0, bottom, self.winfo_width(), bottom, fill=theme.BORDER)
        texts = dict(self.tabs)
        # Back to front: the others from the outside in, then the chosen one.
        order = [k for k, _ in reversed(self.tabs) if k != self.chosen]
        order += [self.chosen] if self.chosen in texts else []
        for key in order:
            left, right = self.spans[key]
            chosen = key == self.chosen
            top = 1 if chosen else 3
            fill = (
                self.open_colour
                if chosen
                else theme.HOVER
                if key == self.hovered
                else theme.PRESSED
            )
            shape = (left, bottom, left + slant, top, right - slant, top, right, bottom)
            self.create_polygon(shape, fill=fill, outline="")
            self.create_line(list(shape), fill=theme.BORDER)
            if chosen:  # open onto what's below
                self.create_line(left + 1, bottom, right, bottom, fill=self.open_colour)
            end = self.close_spans[key][0] if key in self.close_spans else right
            self.create_text(
                (left + end) / 2,
                (top + bottom) / 2 - 1,
                text=texts[key],
                font=self.font,
                fill=theme.TEXT if chosen else theme.MUTED,
            )
            if key in self.close_spans:  # × is fine in Tk's fonts, unlike arrows
                a, b = self.close_spans[key]
                self.create_text(
                    (a + b) / 2,
                    (top + bottom) / 2 - 1,
                    text="×",
                    font=self.font,
                    fill=theme.TEXT if key == self.hovered else theme.HINT,
                )
        if self.add_span:
            a, b = self.add_span
            self.create_text(
                (a + b) / 2,
                bottom / 2 + 1,
                text="+",
                font=self.font,
                fill=theme.TEXT if self.hovered == "+" else theme.MUTED,
            )

    def at(self, x):
        """The tab under x (the chosen one where two overlap, as it's in front),
        "+" over the add button, or None."""
        under = [k for k, (left, right) in self.spans.items() if left <= x <= right]
        if under:
            return self.chosen if self.chosen in under else under[0]
        if self.add_span and self.add_span[0] <= x <= self.add_span[1]:
            return "+"
        return None

    def _click(self, event):
        key = self.at(event.x)
        if key == "+" and self.on_add:
            self.on_add()
        elif (
            self.on_close
            and key in self.close_spans
            and (self.close_spans[key][0] <= event.x <= self.close_spans[key][1])
        ):
            self.on_close(key)
        elif key is not None:
            self.on_select(key)

    def _hover(self, event):
        key = self.at(event.x) if event.type != tk.EventType.Leave else None
        if key != self.hovered:
            self.hovered = key
            self.draw()
