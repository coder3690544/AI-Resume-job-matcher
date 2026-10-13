# conftest.py
# -----------
# This file is automatically read by pytest before running any tests.
#
# It adds the `backend/` directory to sys.path so that `from app.main import app`
# works correctly when you run `pytest` from inside the `backend/` folder.

import sys
import pathlib

# The directory that contains this file is `backend/`.
# Adding it to sys.path means Python can find the `app` package.
sys.path.insert(0, str(pathlib.Path(__file__).parent))
