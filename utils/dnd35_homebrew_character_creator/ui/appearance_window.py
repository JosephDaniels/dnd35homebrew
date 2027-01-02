import tkinter as tk
from tkinter import messagebox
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
            "Notable Marks": tk.StringVar(value=self.character.notable_marks),
            "Description": tk.StringVar(value=self.character.description)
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

        tk.Button(self, text="Continue to Ideals", command=self.finish).pack(pady=20)

    def finish(self):
        self.character.eye_colour = self.fields["Eye Colour"].get()
        self.character.hair_colour = self.fields["Hair Colour"].get()
        self.character.skin_colour = self.fields["Skin Colour"].get()
        self.character.height = self.fields["Height"].get()
        self.character.weight = self.fields["Weight"].get()
        self.character.build = self.fields["Build"].get()
        self.character.notable_marks = self.fields["Notable Marks"].get()
        self.character.description = self.fields["Description"].get()

        self.destroy()
        IdealsWindow(self.master, self.character)
