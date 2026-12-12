"""Creates the "Stream Deck Controller" desktop shortcut. Run once by the .bat launcher."""
import os
import sys

from win32com.client import Dispatch

app_dir = os.path.dirname(os.path.abspath(__file__))
pythonw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")

shell = Dispatch("WScript.Shell")
shortcut = shell.CreateShortcut(
    os.path.join(shell.SpecialFolders("Desktop"), "Stream Deck Controller.lnk")
)
shortcut.TargetPath = pythonw
shortcut.Arguments = f'"{os.path.join(app_dir, "main.py")}"'
shortcut.WorkingDirectory = app_dir
shortcut.IconLocation = os.path.join(app_dir, "icon.ico")
shortcut.Save()
