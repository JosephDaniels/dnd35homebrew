import tkinter as tk
from tkinter import messagebox, ttk

from models.character.dnd35homebrew.character import describe_appearance
from utils.dnd35_homebrew_character_creator import character_form as form
from utils.dnd35_homebrew_character_creator.ui.character_options import JOBS

MULTILINE = {"long", "lines", "skills", "skill_abilities", "mapping", "reputation", "rivals"}


class CharacterEditorWindow(tk.Toplevel):
    """The full character sheet. Every field can be filled in here."""

    def __init__(self, master, character):
        super().__init__(master)
        self.character = character
        self.widgets = {}   # path -> (kind, widget or variable)

        self.title(f"Editing {character.name or 'Character'}")
        self.geometry("850x700")
        self.minsize(700, 550)

        # Buttons are packed first so they stay visible at any window size.
        buttons = ttk.Frame(self)
        buttons.pack(side=tk.BOTTOM, pady=10)
        ttk.Button(buttons, text="Save", command=self.save_character).pack(side=tk.LEFT, padx=5)
        ttk.Button(buttons, text="Exit Without Saving", command=self.destroy).pack(side=tk.LEFT, padx=5)

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(expand=True, fill="both", padx=10, pady=10)
        for title, fields in form.tabs_for(character).items():
            self.build_tab(title, fields)

        for event in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.bind(event, self.scroll)

    def build_tab(self, title, fields):
        outer = ttk.Frame(self.notebook)
        self.notebook.add(outer, text=title)
        canvas = tk.Canvas(outer, highlightthickness=0)
        bar = ttk.Scrollbar(outer, orient=tk.VERTICAL, command=canvas.yview)
        inner = ttk.Frame(canvas)
        inner.bind("<Configure>", lambda e, c=canvas: c.configure(scrollregion=c.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=bar.set)
        canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        bar.pack(side=tk.RIGHT, fill=tk.Y)
        outer.canvas = canvas

        row = 0
        for label, path, kind in fields:
            self.add_field(inner, row, label, path, kind)
            row += 1
        if title == "Game":
            for name in form.AUTOMATIC:
                ttk.Label(inner, text=name.replace("_", " ").title()).grid(row=row, column=0, sticky="e", padx=8, pady=3)
                ttk.Label(inner, text=str(getattr(self.character, name))).grid(row=row, column=1, sticky="w", padx=8)
                row += 1

    def add_field(self, parent, row, label, path, kind):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="ne", padx=8, pady=4)
        value = form.to_text(self.character, path, kind)
        locked = path in form.ADULT_ONLY and self.character.is_minor()

        if kind in MULTILINE:
            widget = tk.Text(parent, width=45, height=4, wrap="word", undo=True)
            widget.insert("1.0", value)
            holder = widget
        elif kind == "bool":
            holder = tk.BooleanVar(value=value)
            widget = ttk.Checkbutton(parent, variable=holder)
        elif kind == "yes/no/unset":
            holder = tk.StringVar(value=value)
            widget = ttk.Combobox(parent, textvariable=holder, values=["Unset", "Yes", "No"], state="readonly")
        elif path == "occupation":
            holder = tk.StringVar(value=value)
            widget = ttk.Combobox(parent, textvariable=holder, values=JOBS, width=43)
        elif path == "ruleset":
            holder = tk.StringVar(value=value)
            choices = list(dict.fromkeys([value, "3.5e Homebrew"]))
            widget = ttk.Combobox(parent, textvariable=holder, values=choices, state="readonly")
        else:
            holder = tk.StringVar(value=value)
            widget = ttk.Entry(parent, textvariable=holder, width=45)

        if locked:
            widget.configure(state="disabled")
        widget.grid(row=row, column=1, sticky="w", padx=8, pady=4)
        self.widgets[path] = (kind, holder)
        if path == "description":
            ttk.Button(parent, text="Auto Describe", command=self.auto_describe).grid(
                row=row, column=2, sticky="n", padx=4, pady=4)

    def auto_describe(self):
        values = self.values()
        text = describe_appearance(**{name: values[name] for name in (
            "race", "gender", "age", "height", "weight", "build",
            "skin_colour", "hair_colour", "eye_colour", "notable_marks")})
        box = self.widgets["description"][1]
        box.delete("1.0", tk.END)
        box.insert("1.0", text)

    def scroll(self, event):
        if isinstance(event.widget, tk.Text):
            return
        tab = self.nametowidget(self.notebook.select())
        up = event.num == 4 or getattr(event, "delta", 0) > 0
        tab.canvas.yview_scroll(-3 if up else 3, "units")

    def values(self):
        return {
            path: holder.get("1.0", "end-1c") if kind in MULTILINE else holder.get()
            for path, (kind, holder) in self.widgets.items()
        }

    def save_character(self):
        try:
            form.apply_form(self.character, self.values())
            self.character.save_to_json()
        except Exception as error:
            messagebox.showerror("Save Error", f"Failed to save character:\n\n{error}", parent=self)
            return
        messagebox.showinfo("Success", f"{self.character.name} saved successfully.", parent=self)
        self.destroy()
