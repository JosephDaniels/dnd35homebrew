import os
import tkinter as tk
from tkinter import ttk, messagebox

from models.character.races import ALL_CHARACTER_RACES
from utils.dnd35_homebrew_character_creator.ui.character_options import JOBS
from models.character.dnd35homebrew.character import Dnd35HomebrewCharacter
from utils.dnd35_homebrew_character_creator.ui.roll_or_pointbuy import Roll_or_Point_Buy_Prompt

project_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))

class ClassRaceGenderWindow(tk.Toplevel):
    def __init__(self, master, full_name):
        super().__init__(master)
        self.master = master
        self.full_name = full_name
        self.title("Class, Race, Gender, Age and Job")
        self.minsize(450, 300)
        self.configure(bg="#1e1e1e")

        self.class_var = tk.StringVar()
        self.race_var = tk.StringVar()
        self.gender_var = tk.StringVar()

        tk.Label(self, text="Choose your class:", bg="#1e1e1e", fg="white").pack(pady=(10, 0))
        self.class_combo = ttk.Combobox(self, textvariable=self.class_var, values=self.get_class_names(), state="readonly")
        if not self.class_combo["values"]:
            messagebox.showerror("Error", "No class files found in data/dnd_classes.")
        else:
            self.class_combo.current(0)
        self.class_combo.pack()

        tk.Label(self, text="Choose your race:", bg="#1e1e1e", fg="white").pack(pady=(10, 0))
        race_display = sorted(r.title() for r in ALL_CHARACTER_RACES)
        self.race_combo = ttk.Combobox(
            self,
            textvariable=self.race_var,
            values=race_display,
            state="readonly",
            width=30)
        self.race_combo.current(0)
        self.race_combo.pack()

        tk.Label(self, text="Choose your gender:", bg="#1e1e1e", fg="white").pack(pady=(10, 0))
        self.gender_combo = ttk.Combobox(self, textvariable=self.gender_var, values=["Male", "Female", "Nonbinary", "Agender", "Transgender Female", "Transgender Male"], state="readonly")
        self.gender_combo.current(0)
        self.gender_combo.pack()

        self.age_var = tk.StringVar()
        tk.Label(self, text="Enter your age:", bg="#1e1e1e", fg="white").pack(pady=(10, 0))
        tk.Entry(self, textvariable=self.age_var, width=10, justify="center").pack()

        self.job_var = tk.StringVar()
        tk.Label(self, text="Choose your job (or type your own):", bg="#1e1e1e", fg="white").pack(pady=(10, 0))
        ttk.Combobox(self, textvariable=self.job_var, values=JOBS, width=30).pack()

        tk.Button(self, text="Continue", command=self.finish).pack(pady=20)

    def get_class_names(self):
        class_dir = os.path.join(project_root, "data", "dnd_classes")
        classes = []
        if os.path.exists(class_dir):
            for file in os.listdir(class_dir):
                if file.endswith(".csv") and "progression" in file:
                    name = file.replace("dnd35srd_character_class_progression_", "").replace(".csv", "").title()
                    classes.append(name)
        return sorted(classes)

    def finish(self):
        class_name = self.class_var.get()
        race = self.race_var.get()
        gender = self.gender_var.get()

        if not class_name:
            messagebox.showerror("Error", "Please choose a class.")
            return

        age = self.age_var.get().strip()
        if not age.isdecimal() or int(age) < 1:
            messagebox.showerror("Error", "Please enter your age as a whole number.", parent=self)
            return
        job = self.job_var.get().strip()
        if not job:
            messagebox.showerror("Error", "Please choose a job.", parent=self)
            return

        char = Dnd35HomebrewCharacter(self.full_name)
        char.age = int(age)
        char.occupation = job
        parts = self.full_name.replace(",", " ").split()
        char.first_name = parts[0]
        char.last_name = parts[-1] if len(parts) > 1 else ""
        char.middle_name = " ".join(parts[1:-1])
        char.race = race
        char.gender = gender

        class_key = class_name.lower()
        try:
            filepath = os.path.join(project_root, "data", "dnd_classes", f"dnd35srd_character_class_progression_{class_key}.csv")
            # Progression is loaded from the CSV on demand — not stored on the character
            char.add_class_level(class_name, filepath)
        except Exception as e:
            messagebox.showerror("Error", f"Could not load class progression: {e}")
            return

        self.destroy()
        Roll_or_Point_Buy_Prompt(self.master, char) ## Finish Line Pass the baton
