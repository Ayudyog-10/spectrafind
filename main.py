import os
import sys

# MCP server mode (Claude Desktop and other MCP clients): no window, JSON-RPC on stdin/stdout.
if "--mcp" in sys.argv:
    os.environ["SPECTRAFIND_HEADLESS"] = "1"
    import matplotlib
    matplotlib.use("Agg")
    from core.mcp_server import main as _mcp_main
    _mcp_main(sys.argv[1:])
    sys.exit(0)

# Self-check (release workflow): load every library and run a tiny model with each, then exit.
if "--selfcheck" in sys.argv:
    os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
    import matplotlib
    matplotlib.use("Agg")
    from core.selfcheck import main as _selfcheck
    sys.exit(_selfcheck(sys.argv))

# 1. Suppress TensorFlow internal C++ logging
os.environ['TF_ENABLE_ONEDNN_OPTS'] = '0'
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3' 

# NEW: Force Keras to use TensorFlow and explicitly load the backend!
os.environ['KERAS_BACKEND'] = 'tensorflow'
import keras
import keras.src.backend

# 2. Prevent crashes in "Window Based" mode by creating a fake console
if sys.stdout is None:
    sys.stdout = open(os.devnull, "w")
if sys.stderr is None:
    sys.stderr = open(os.devnull, "w")

import multiprocessing
import tkinter as tk

from config.settings import make_dpi_unaware, set_appusermodel_id
from config.constants import APP_ID
from ui.app import CalibrationApp


if __name__ == '__main__':
    multiprocessing.freeze_support()
    make_dpi_unaware()
    set_appusermodel_id(APP_ID)
    root = tk.Tk()
    app = CalibrationApp(root)
    try:
        root.state('zoomed')
    except tk.TclError:
        root.geometry(f"{root.winfo_screenwidth()}x{root.winfo_screenheight() - 60}+0+0")
    root.mainloop()
