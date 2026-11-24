"""PulseClick application entry point."""
import customtkinter as ctk

from pulseclick.native import enable_dpi_awareness
from pulseclick.ui import PulseClickApp


if __name__ == "__main__":
    enable_dpi_awareness()
    # A fixed layout coordinate system keeps one-file and source builds identical.
    # Native input still uses physical pixels and supports scaled/multi-monitor setups.
    ctk.set_window_scaling(1.0)
    ctk.set_widget_scaling(1.0)
    app = PulseClickApp()
    app.mainloop()
