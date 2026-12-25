"""Entrypoint shim for Streamlit Community Cloud (delegates to app.py)."""

import pathlib
import runpy

runpy.run_path(str(pathlib.Path(__file__).resolve().parent / "app.py"), run_name="__main__")
