"""Same program as app.py, kept so this file name still works."""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from utils.dnd35_homebrew_character_editor.app import Dnd35CharacterCreatorApp

if __name__ == "__main__":
    Dnd35CharacterCreatorApp().mainloop()
