import tkinter as tk

from .app import TmusicApp


def main() -> None:
    root = tk.Tk()
    TmusicApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
