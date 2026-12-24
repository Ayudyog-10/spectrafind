import os
import sys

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
    root.state('zoomed')
    root.mainloop()
