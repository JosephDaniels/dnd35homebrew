import tkinter as tk
from tkinter import ttk
from utils.dnd35_homebrew_character_creator.ui import character_options
from utils.dnd35_homebrew_character_creator.ui.character_editor_window import CharacterEditorWindow

class IdealsWindow(tk.Toplevel):
    def __init__(self, master, character):
        super().__init__(master)
        self.master = master
        self.character = character
        self.title("Personality & Ideals")
        self.minsize(760, 600)
        self.configure(bg="#1e1e1e")

        self.fields = {
            "Personality Traits": [tk.StringVar() for _ in range(3)],
            "Ideals": tk.StringVar(value=self.character.ideals),
            "Bonds": tk.StringVar(value=self.character.bonds),
            "Flaws": tk.StringVar(value=self.character.flaws),
            "Background": tk.StringVar(value=self.character.background),
            "Alignment": tk.StringVar(value=self.character.alignment),
            "Faith": tk.StringVar(value=self.character.faith),
            "Homeland": tk.StringVar(value=self.character.homeland or "")
        }

        choices = {
            "Ideals": character_options.IDEALS,
            "Bonds": character_options.BONDS,
            "Flaws": character_options.FLAWS,
            "Background": character_options.BACKGROUNDS,
        }

        tk.Label(self, text="Pick from a list or type your own.",
                 bg="#1e1e1e", fg="#aaaaaa").pack(pady=(10, 4))

        for label_text, var in self.fields.items():
            frame = tk.Frame(self, bg="#1e1e1e")
            frame.pack(pady=4, padx=10, fill=tk.X)
            tk.Label(frame, text=label_text, width=20, anchor="w", bg="#1e1e1e", fg="white").pack(side=tk.LEFT)

            if label_text == "Personality Traits":
                for trait_var in var:
                    ttk.Combobox(frame, textvariable=trait_var, width=16,
                                 values=character_options.PERSONALITY_TRAITS).pack(side=tk.LEFT, padx=2)
            elif label_text in choices:
                ttk.Combobox(frame, textvariable=var, width=30,
                             values=choices[label_text]).pack(side=tk.LEFT)
            else:
                tk.Entry(frame, textvariable=var, width=45).pack(side=tk.LEFT)

        self.backstories = {}
        for attribute, label_text in (
            ("public_backstory", "Public Backstory\n(anyone can see)"),
            ("private_backstory", "Private Backstory\n(only you and the DM)"),
        ):
            frame = tk.Frame(self, bg="#1e1e1e")
            frame.pack(pady=6, padx=10, fill=tk.X)
            tk.Label(frame, text=label_text, width=20, anchor="w", justify="left",
                     bg="#1e1e1e", fg="white").pack(side=tk.LEFT, anchor="n")
            box = tk.Text(frame, width=60, height=6, wrap="word", undo=True)
            box.insert("1.0", getattr(self.character, attribute))
            box.pack(side=tk.LEFT)
            self.backstories[attribute] = box

        tk.Button(self, text="Finish Character", command=self.finish).pack(pady=20)

    def finish(self):
        self.character.personality_traits = ", ".join(var.get() for var in self.fields["Personality Traits"] if var.get())
        self.character.ideals = self.fields["Ideals"].get()
        self.character.bonds = self.fields["Bonds"].get()
        self.character.flaws = self.fields["Flaws"].get()
        self.character.background = self.fields["Background"].get()
        self.character.alignment = self.fields["Alignment"].get()
        self.character.faith = self.fields["Faith"].get()
        self.character.homeland = self.fields["Homeland"].get()

        for attribute, box in self.backstories.items():
            setattr(self.character, attribute, box.get("1.0", "end-1c").strip())

        self.destroy()
        CharacterEditorWindow(self.master, self.character)
