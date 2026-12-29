"""Share display-aware Tk setup between desktop editor widget suites."""

import tkinter as tk
import unittest
from collections.abc import Iterator
from contextlib import contextmanager
from typing import ClassVar


class TkTests(unittest.TestCase):
    """Provide a hidden Tk root or skip when no display is available."""

    root: ClassVar[tk.Tk]

    @classmethod
    def setUpClass(cls) -> None:
        """Create a shared Tk root or skip when no display is available."""
        try:
            cls.root = tk.Tk()
        except tk.TclError as error:
            raise unittest.SkipTest(
                f"Tk display unavailable: {error}"
            ) from error
        cls.root.withdraw()

    @classmethod
    def tearDownClass(cls) -> None:
        """Release the shared Tk root after the widget tests."""
        cls.root.destroy()

    @contextmanager
    def visible_canvas(self, canvas: tk.Canvas) -> Iterator[None]:
        """Map a canvas for event tests and restore the hidden root."""
        canvas.pack(fill=tk.BOTH, expand=True)
        self.root.deiconify()
        try:
            self.root.update()
            yield
        finally:
            canvas.pack_forget()
            self.root.withdraw()
