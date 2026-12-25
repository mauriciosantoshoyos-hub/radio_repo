"""A reader for lessons: a list on the left, the page on the right, Back and Next.

Used by the Learn tab (`uv9g.tutorial`) and the GMRS Rules tab
(`uv9g.rules`). Also draws the clickable radio diagram. See spec: Learn,
GMRS Rules.
"""

from __future__ import annotations

import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk
from typing import Callable, Sequence

from .. import hardware
from ..tutorial import (GLOSSARY, Block, Bullets, Head, Lesson, Link, Para, Rule, Show,
                        Steps, Tip, Try, step)
from .theme import Palette

# Where each view sits on the diagram canvas, as (x0, y0, x1, y1) in base units.
_REGIONS: dict[str, tuple[float, float, float, float]] = {
    "left": (20, 110, 80, 430),
    "top": (130, 20, 370, 105),
    "front": (130, 110, 370, 430),
    "right": (420, 110, 480, 430),
}
_REGION_TITLES = {"left": "Left side", "top": "Top", "front": "Front", "right": "Right side"}


def scaled_box(view: str, box: tuple[float, float, float, float], unit: float) -> tuple[float, float, float, float]:
    """Return a part's canvas rectangle.

    Args:
        view: Which region the part is drawn in.
        box: The part's (x, y, width, height), each 0 to 1 of the region.
        unit: Pixels per base unit (follows the font size).
    """
    x0, y0, x1, y1 = _REGIONS[view]
    w, h = x1 - x0, y1 - y0
    bx, by, bw, bh = box
    return ((x0 + bx * w) * unit, (y0 + by * h) * unit,
            (x0 + (bx + bw) * w) * unit, (y0 + (by + bh) * h) * unit)


#: The repeater picture: boxes as (label, second line, x0, y0, x1, y1) in base units,
#: and arrows as (from box, to box, label). Example pair: channel 20.
REPEATER_BOXES: tuple[tuple[str, str, float, float, float, float], ...] = (
    ("Your radio", "TX tone 141.3", 10, 50, 150, 110),
    ("Repeater", "on a tall tower", 300, 50, 440, 110),
    ("Other radios", "anyone in range", 590, 50, 730, 110),
)
REPEATER_ARROWS: tuple[tuple[int, int, str], ...] = (
    (0, 1, "sends on 467.6750\n(the input)"),
    (1, 2, "repeats on 462.6750\n(the output)"),
)


class RepeaterDiagram(ttk.Frame):
    """A picture of how a repeater passes your signal on (no clicks)."""

    def __init__(self, parent: tk.Misc, pal: Palette) -> None:
        """Draw it.

        Args:
            parent: Where it goes (the lesson text).
            pal: Colors.
        """
        super().__init__(parent, style="Card.TFrame", padding=8)
        line = tkfont.nametofont("TkDefaultFont").metrics("linespace")
        u = max(1.0, line / 17)
        c = tk.Canvas(self, width=int(740 * u), height=int(125 * u), background=pal.surface,
                      highlightthickness=0)
        c.pack()
        for label, detail, x0, y0, x1, y1 in REPEATER_BOXES:
            c.create_rectangle(x0 * u, y0 * u, x1 * u, y1 * u, outline=pal.accent, width=2,
                               fill=pal.surface2)
            c.create_text((x0 + x1) / 2 * u, (y0 + y1) / 2 * u - line / 2, text=label,
                          fill=pal.text, font="UV9gHeading")
            c.create_text((x0 + x1) / 2 * u, (y0 + y1) / 2 * u + line / 2, text=detail,
                          fill=pal.muted, font="UV9gSmall")
        for first, second, label in REPEATER_ARROWS:
            # From the right edge of one box to the left edge of the next, mid-height.
            a, b = REPEATER_BOXES[first], REPEATER_BOXES[second]
            ax, ay = a[4], (a[3] + a[5]) / 2
            bx, by = b[2], (b[3] + b[5]) / 2
            c.create_line(ax * u, ay * u, bx * u, by * u, fill=pal.text, width=2, arrow="last",
                          arrowshape=(10 * u, 12 * u, 4 * u))
            c.create_text((ax + bx) / 2 * u, ay * u - line * 0.4, text=label, anchor="s",
                          justify="center", fill=pal.text, font="UV9gSmall")


class RadioDiagram(ttk.Frame):
    """A drawing of the UV-9G with numbered parts; click one to read about it."""

    def __init__(self, parent: tk.Misc, pal: Palette) -> None:
        """Draw the radio.

        Args:
            parent: Where it goes (the lesson text).
            pal: Colors.
        """
        super().__init__(parent, style="Card.TFrame", padding=8)
        line = tkfont.nametofont("TkDefaultFont").metrics("linespace")
        self.unit = max(1.0, line / 17)
        self.pal = pal
        self.canvas = tk.Canvas(self, width=int(500 * self.unit), height=int(460 * self.unit),
                                background=pal.surface, highlightthickness=0)
        self.canvas.pack()
        self.caption = ttk.Label(self, text="Click a numbered part.", style="Card.TLabel",
                                 wraplength=int(500 * self.unit), justify="left")
        self.caption.pack(anchor="w", pady=(6, 0))
        self._selected = 0
        self._draw()
        self.canvas.bind("<Button-1>", self._click)

    def _draw(self) -> None:
        c, u, pal = self.canvas, self.unit, self.pal
        c.delete("all")
        for view, (x0, y0, x1, y1) in _REGIONS.items():
            if view != "top":
                c.create_rectangle(x0 * u, y0 * u, x1 * u, y1 * u, outline=pal.border,
                                   fill=pal.surface2, width=2)
            c.create_text((x0 + x1) / 2 * u, (y1 + 8) * u if view != "top" else y0 * u + 2,
                          text=_REGION_TITLES[view], fill=pal.muted, font="UV9gSmall",
                          anchor="n" if view != "top" else "n")
        # The radio's top edge, and the number keys (drawn only, not numbered parts).
        tx0, ty0, tx1, ty1 = _REGIONS["top"]
        c.create_rectangle(tx0 * u, (ty1 - 12) * u, tx1 * u, ty1 * u, outline=pal.border,
                           fill=pal.surface2, width=2)
        for n, label in enumerate(("1", "2", "3", "4", "5", "6", "7", "8", "9")):
            box = (0.14 + (n % 3) * 0.26, 0.57 + (n // 3) * 0.09, 0.20, 0.07)
            self._key(box, label)
        self._key((0.40, 0.84, 0.20, 0.07), "0")
        for part in hardware.PARTS:
            self._draw_part(part)

    def _key(self, box: tuple[float, float, float, float], label: str) -> None:
        c, pal = self.canvas, self.pal
        x0, y0, x1, y1 = scaled_box("front", box, self.unit)
        c.create_rectangle(x0, y0, x1, y1, fill=pal.surface, outline=pal.border)
        c.create_text((x0 + x1) / 2, (y0 + y1) / 2, text=label, fill=pal.muted, font="UV9gSmall")

    def _draw_part(self, part: hardware.Part) -> None:
        c, u, pal = self.canvas, self.unit, self.pal
        x0, y0, x1, y1 = scaled_box(part.view, part.box, u)
        chosen = part.number == self._selected
        fill = pal.accent if chosen else (pal.select if part.view == "front" else pal.surface)
        if part.number == 5:
            c.create_oval(x0, y0, x1, y1, fill=fill, outline=pal.border, width=2, tags=(f"p{part.number}",))
        else:
            c.create_rectangle(x0, y0, x1, y1, fill=fill, outline=pal.border, width=2,
                               tags=(f"p{part.number}",))
        r = 9 * u
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        c.create_oval(cx - r, cy - r, cx + r, cy + r, fill=pal.bg, outline=pal.accent,
                      tags=(f"p{part.number}",))
        c.create_text(cx, cy, text=str(part.number), fill=pal.text, font="UV9gSmall",
                      tags=(f"p{part.number}",))

    def _click(self, event: "tk.Event[tk.Canvas]") -> None:
        u = self.unit
        for view, (x0, y0, x1, y1) in _REGIONS.items():
            if x0 * u <= event.x <= x1 * u and y0 * u <= event.y <= y1 * u:
                fx = (event.x / u - x0) / (x1 - x0)
                fy = (event.y / u - y0) / (y1 - y0)
                number = hardware.part_at(view, fx, fy)
                if number:
                    self.select(number)
                return

    def select(self, number: int) -> None:
        """Highlight a part and show what it does.

        Args:
            number: The part's manual number.
        """
        self._selected = number
        part = hardware.part_by_number(number)
        self._draw()
        self.caption.configure(text=f"{part.number}. {part.name}: {part.what}")


class LessonView(ttk.Frame):
    """Lesson list, page and Back/Next buttons."""

    def __init__(self, parent: tk.Misc, pages: Sequence[Lesson], sections: Sequence[str],
                 run_action: Callable[[str], None], open_url: Callable[[str], None],
                 pal: Palette) -> None:
        """Build the reader.

        Args:
            parent: The notebook.
            pages: The lessons, in reading order.
            sections: Section names, in list order.
            run_action: Called with a Try block's action.
            open_url: Called with a Link's address.
            pal: Colors.
        """
        super().__init__(parent, padding=10)
        self.pages = tuple(pages)
        self._run = run_action
        self._open = open_url
        self.pal = pal
        self.index = 0
        self._links: dict[str, str] = {}
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)
        side = ttk.Frame(self, style="Card.TFrame", padding=6)
        side.grid(row=0, column=0, sticky="ns", padx=(0, 10))
        self.toc = ttk.Treeview(side, show="tree", selectmode="browse")
        self.toc.column("#0", width=tkfont.nametofont("TkDefaultFont").measure("0") * 30)
        for section in sections:
            members = [i for i, p in enumerate(self.pages) if p.section == section]
            if not members:
                continue
            parent_id = self.toc.insert("", "end", text=section, open=True)
            for i in members:
                self.toc.insert(parent_id, "end", iid=f"L{i}", text=self.pages[i].title)
        self.toc.pack(fill="both", expand=True)
        self.toc.bind("<<TreeviewSelect>>", lambda e: self._picked())
        page = ttk.Frame(self, style="Card.TFrame", padding=(18, 14))
        page.grid(row=0, column=1, sticky="nsew")
        page.columnconfigure(0, weight=1)
        page.rowconfigure(1, weight=1)
        self.title = ttk.Label(page, text="", style="Heading.TLabel")
        self.title.grid(row=0, column=0, sticky="w", pady=(0, 8))
        self.text = tk.Text(page, wrap="word", borderwidth=0, highlightthickness=0,
                            padx=4, pady=4, cursor="arrow", font="TkDefaultFont")
        ys = ttk.Scrollbar(page, orient="vertical", command=self.text.yview)
        self.text.configure(yscrollcommand=ys.set)
        self.text.grid(row=1, column=0, sticky="nsew")
        ys.grid(row=1, column=1, sticky="ns")
        nav = ttk.Frame(page, style="Card.TFrame")
        nav.configure(borderwidth=0)
        nav.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        self.back = ttk.Button(nav, text="◀ Back", command=lambda: self.show(step(self.index, -1)))
        self.back.pack(side="left")
        self.count = ttk.Label(nav, text="", style="CardMuted.TLabel")
        self.count.pack(side="left", padx=12)
        self.next = ttk.Button(nav, text="Next ▶", style="Accent.TButton",
                               command=lambda: self.show(min(len(self.pages) - 1, self.index + 1)))
        self.next.pack(side="right")
        self.recolor(pal)
        self.show(0)

    def recolor(self, pal: Palette) -> None:
        """Apply a Palette to the page text (a classic Tk widget) and redraw.

        Args:
            pal: Colors.
        """
        self.pal = pal
        t = self.text
        t.configure(background=pal.surface, foreground=pal.text, insertbackground=pal.text,
                    selectbackground=pal.select)
        digit = tkfont.nametofont("TkDefaultFont").measure("0")
        t.tag_configure("head", font="UV9gHeading", spacing1=10, spacing3=4)
        t.tag_configure("para", spacing3=8, lmargin1=0, lmargin2=0)
        t.tag_configure("item", lmargin1=digit * 2, lmargin2=digit * 4, spacing3=3)
        t.tag_configure("tip", background=pal.surface2, foreground=pal.text, lmargin1=digit,
                        lmargin2=digit, rmargin=digit, spacing1=6, spacing3=8)
        t.tag_configure("rule", lmargin1=digit, lmargin2=digit, spacing3=2)
        t.tag_configure("source", foreground=pal.muted, font="UV9gSmall", lmargin1=digit,
                        spacing3=8)
        t.tag_configure("link", foreground=pal.accent, underline=True)
        t.tag_configure("muted", foreground=pal.muted, font="UV9gSmall")
        t.tag_configure("table", tabs=(digit * 22, digit * 44), lmargin1=digit, lmargin2=digit * 23,
                        spacing3=3)
        t.tag_configure("tablehead", font="UV9gHeading", tabs=(digit * 22, digit * 44),
                        lmargin1=digit, spacing3=4)
        self.show(self.index)

    def _picked(self) -> None:
        chosen = self.toc.selection()
        if chosen and chosen[0].startswith("L"):
            index = int(chosen[0][1:])
            if index != self.index:
                self.show(index)

    def show(self, index: int) -> None:
        """Show a lesson.

        Args:
            index: Its position in the list.
        """
        self.index = index
        lesson = self.pages[index]
        self.title.configure(text=lesson.title)
        self.count.configure(text=f"{index + 1} of {len(self.pages)}")
        self.back.state(["!disabled"] if index > 0 else ["disabled"])
        self.next.state(["!disabled"] if index < len(self.pages) - 1 else ["disabled"])
        iid = f"L{index}"
        if self.toc.exists(iid) and self.toc.selection() != (iid,):
            self.toc.selection_set(iid)
            self.toc.see(iid)
        t = self.text
        t.configure(state="normal")
        for child in t.winfo_children():
            child.destroy()
        t.delete("1.0", "end")
        self._links = {}
        for block in lesson.blocks:
            self._block(block)
        t.configure(state="disabled")
        t.yview_moveto(0)

    def _block(self, block: Block) -> None:
        t = self.text
        if isinstance(block, Para):
            t.insert("end", block.text + "\n", "para")
        elif isinstance(block, Head):
            t.insert("end", block.text + "\n", "head")
        elif isinstance(block, Bullets):
            for item in block.items:
                t.insert("end", f"•  {item}\n", "item")
            t.insert("end", "\n", "item")
        elif isinstance(block, Steps):
            for n, item in enumerate(block.items, start=1):
                t.insert("end", f"{n}.  {item}\n", "item")
            t.insert("end", "\n", "item")
        elif isinstance(block, Tip):
            t.insert("end", f"  {block.text}\n", "tip")
        elif isinstance(block, Rule):
            t.insert("end", block.text + "\n", "rule")
            t.insert("end", f"Source: {block.source}\n", "source")
        elif isinstance(block, Try):
            button = ttk.Button(t, text=block.label, command=self._action_command(block.action))
            t.window_create("end", window=button, padx=2, pady=4)
            t.insert("end", "\n\n")
        elif isinstance(block, Link):
            self._link(block)
        else:
            self._show(block)

    def _action_command(self, action: str) -> Callable[[], None]:
        return lambda: self._run(action)

    def _link_command(self, url: str) -> Callable[["tk.Event[tk.Text]"], None]:
        return lambda event: self._open(url)

    def _link(self, link: Link) -> None:
        t = self.text
        tag = f"link{len(self._links)}"
        self._links[tag] = link.url
        t.insert("end", "•  ", "item")
        t.insert("end", link.label, ("item", "link", tag))
        t.tag_bind(tag, "<Button-1>", self._link_command(link.url))
        t.tag_bind(tag, "<Enter>", lambda e: t.configure(cursor="hand2"))
        t.tag_bind(tag, "<Leave>", lambda e: t.configure(cursor="arrow"))
        note = f"  {link.note}" if link.note else ""
        t.insert("end", f"{note}\n", ("item", "muted"))
        t.insert("end", f"{link.url}\n", ("item", "muted"))

    def _show(self, block: Show) -> None:
        t = self.text
        if block.what == "diagram":
            t.window_create("end", window=RadioDiagram(t, self.pal))
            t.insert("end", "\n\n")
            for part in hardware.PARTS:
                t.insert("end", f"{part.number}.  {part.name}: {part.what}\n", "item")
        elif block.what == "repeater":
            t.window_create("end", window=RepeaterDiagram(t, self.pal))
            t.insert("end", "\n\n")
        elif block.what == "keys":
            t.insert("end", "Key\tPress\tHold\n", "tablehead")
            for key in hardware.KEYS:
                t.insert("end", f"{key.name}\t{key.short or '—'}\t{key.long or '—'}\n", "table")
        elif block.what == "icons":
            for icon, meaning in hardware.ICONS:
                t.insert("end", f"{icon}\t{meaning}\n", "table")
        elif block.what == "menu":
            t.insert("end", "\nThe radio's menu (from the manual)\n", "head")
            for number, name, meaning in hardware.MENU:
                t.insert("end", f"{number:>2}  {name}\t{meaning}\n", "table")
        elif block.what == "glossary":
            for term, meaning in GLOSSARY:
                t.insert("end", f"{term}\t{meaning}\n", "table")

    def show_key(self, key: str) -> None:
        """Show the lesson with a given key, if there is one.

        Args:
            key: The lesson key.
        """
        for i, page in enumerate(self.pages):
            if page.key == key:
                self.show(i)
                return
