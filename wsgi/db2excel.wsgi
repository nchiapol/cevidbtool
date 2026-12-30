import os
import sys

# project root = parent of the directory containing this file
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if root not in sys.path:
    sys.path.insert(0, root)

from dbtool import create_app
application = create_app()
