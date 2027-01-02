import os
import sys
import tkinter as tk

# Lets "python app.py" find the repo's packages
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from utils.dnd35_homebrew_character_creator.ui.new_character_window import NewCharacterWindow


def main():
    root = tk.Tk()
    root.withdraw()

    def quit_when_no_windows():
        if any(isinstance(w, tk.Toplevel) for w in root.winfo_children()):
            root.after(200, quit_when_no_windows)
        else:
            root.destroy()

    NewCharacterWindow(root)
    root.after(200, quit_when_no_windows)
    root.mainloop()


if __name__ == "__main__":
    main()
