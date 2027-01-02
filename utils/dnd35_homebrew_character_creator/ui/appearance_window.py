import tkinter as tk
from tkinter import messagebox
from models.character.dnd35homebrew.character import describe_appearance
from utils.dnd35_homebrew_character_creator.ui.ideals_window import IdealsWindow

class AppearanceWindow(tk.Toplevel):
    def __init__(self, master, character):
        super().__init__(master)
        self.master = master
        self.character = character
        character.set_starting_hp()
        self.title("Appearance")
        self.minsize(500, 600)
        self.configure(bg="#1e1e1e")

        self.fields = {
            "Eye Colour": tk.StringVar(value=self.character.eye_colour),
            "Hair Colour": tk.StringVar(value=self.character.hair_colour),
            "Skin Colour": tk.StringVar(value=self.character.skin_colour),
            "Height": tk.StringVar(value=self.character.height or ""),
            "Weight": tk.StringVar(value=self.character.weight or ""),
            "Build": tk.StringVar(value=self.character.build),
            "Notable Marks": tk.StringVar(value=self.character.notable_marks)
        }

        for label_text, var in self.fields.items():
            frame = tk.Frame(self, bg="#1e1e1e")
            frame.pack(pady=4, padx=10, fill=tk.X)
            tk.Label(frame, text=label_text, width=18, anchor="w", bg="#1e1e1e", fg="white").pack(side=tk.LEFT)

            if label_text in ["Eye Colour", "Hair Colour", "Skin Colour", "Build"]:
                options = []
                if label_text == "Eye Colour":
                    options = [
                        "Blue", "Green", "Hazel", "Brown", "Black", "Gray", "Amber",
                        "Red", "Violet", "Yellow", "Gold", "Silver", "White", "Pink",
                        "Heterochromia", "Glowing", "Multicolour"
                    ]
                elif label_text == "Hair Colour":
                    options = [
                        "Black", "Brown", "Blonde", "Red", "Gray", "White", "Bald",
                        "Auburn", "Silver", "Blue", "Green", "Pink", "Purple", "Orange",
                        "Streaked", "Glowing", "Multicolour"
                    ]
                elif label_text == "Skin Colour":
                    options = [
                        "Pale", "Fair", "Tan", "Olive", "Brown", "Dark", "Ebony",
                        "Albino", "Gray", "Green", "Blue", "Purple", "Red", "Scaled",
                        "Furred", "Metallic", "Translucent"
                    ]
                elif label_text == "Build":
                    options = [
                        "Slim", "Average", "Muscular", "Stocky", "Curvy", "Lean",
                        "Petite", "Lanky", "Heavyset", "Broad", "Athletic", "Gaunt",
                        "Bulky", "Amorphous", "Otherworldly"
                    ]

                dropdown = tk.OptionMenu(frame, var, *options)
                dropdown.config(width=37)
                dropdown.pack(side=tk.LEFT)
            else:
                tk.Entry(frame, textvariable=var, width=40).pack(side=tk.LEFT)

        frame = tk.Frame(self, bg="#1e1e1e")
        frame.pack(pady=4, padx=10, fill=tk.X)
        tk.Label(frame, text="Description", width=18, anchor="w", bg="#1e1e1e", fg="white").pack(side=tk.LEFT, anchor="n")
        self.description_box = tk.Text(frame, width=45, height=6, wrap="word", undo=True)
        self.description_box.insert("1.0", self.character.description)
        self.description_box.pack(side=tk.LEFT)

        tk.Button(self, text="Auto Describe", command=self.auto_describe).pack(pady=(8, 0))
        tk.Button(self, text="Continue to Ideals", command=self.finish).pack(pady=20)

    def auto_describe(self):
        value = {label: var.get() for label, var in self.fields.items()}
        text = describe_appearance(
            self.character.race, self.character.gender, self.character.age,
            value["Height"], value["Weight"], value["Build"], value["Skin Colour"],
            value["Hair Colour"], value["Eye Colour"], value["Notable Marks"])
        self.description_box.delete("1.0", tk.END)
        self.description_box.insert("1.0", text)

    def finish(self):
        self.character.eye_colour = self.fields["Eye Colour"].get()
        self.character.hair_colour = self.fields["Hair Colour"].get()
        self.character.skin_colour = self.fields["Skin Colour"].get()
        self.character.height = self.fields["Height"].get()
        self.character.weight = self.fields["Weight"].get()
        self.character.build = self.fields["Build"].get()
        self.character.notable_marks = self.fields["Notable Marks"].get()
        if not self.description_box.get("1.0", "end-1c").strip():
            self.auto_describe()
        self.character.description = self.description_box.get("1.0", "end-1c").strip()

        self.destroy()
        IdealsWindow(self.master, self.character)
