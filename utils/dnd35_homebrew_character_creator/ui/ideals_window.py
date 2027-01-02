import tkinter as tk
from utils.dnd35_homebrew_character_creator.ui import character_options
from utils.dnd35_homebrew_character_creator.ui.character_editor_window import CharacterEditorWindow

class IdealsWindow(tk.Toplevel):
    def __init__(self, master, character):
        super().__init__(master)
        self.master = master
        self.character = character
        self.title("Personality & Ideals")
        self.minsize(600, 700)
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

        for label_text, var in self.fields.items():
            frame = tk.Frame(self, bg="#1e1e1e")
            frame.pack(pady=4, padx=10, fill=tk.X)
            tk.Label(frame, text=label_text, width=20, anchor="w", bg="#1e1e1e", fg="white").pack(side=tk.LEFT)

            if label_text == "Personality Traits":
                for i, trait_var in enumerate(var):
                    dropdown = tk.OptionMenu(frame, trait_var, *character_options.PERSONALITY_TRAITS)
                    dropdown.config(width=15)
                    dropdown.pack(side=tk.LEFT, padx=2)
            elif label_text == "Ideals":
                tk.OptionMenu(frame, var, *character_options.IDEALS).pack(side=tk.LEFT)
            elif label_text == "Bonds":
                tk.OptionMenu(frame, var, *character_options.BONDS).pack(side=tk.LEFT)
            elif label_text == "Flaws":
                tk.OptionMenu(frame, var, *character_options.FLAWS).pack(side=tk.LEFT)
            elif label_text == "Background":
                tk.OptionMenu(frame, var, *character_options.BACKGROUNDS).pack(side=tk.LEFT)
            else:
                tk.Entry(frame, textvariable=var, width=45).pack(side=tk.LEFT)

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

        self.destroy()
        CharacterEditorWindow(self.master, self.character)
