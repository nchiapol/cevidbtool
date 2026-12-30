import os

DATA_DIR = os.path.dirname(os.path.abspath(__file__))


def data_path(name):
    """ absolute path of a test data file """
    return os.path.join(DATA_DIR, name)
