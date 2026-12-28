"""A permissive stand-in for pycairo, beside the stub gi, so the front-end's
modules import without it (pycairo comes with PyGObject in the GNOME runtime)."""

from gi import _stub_class


def __getattr__(name):
    if name.startswith("__"):
        raise AttributeError(name)
    return _stub_class(f"cairo.{name}")
