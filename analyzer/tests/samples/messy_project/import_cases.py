"""Imports with known usage."""
import os
import sys
import json as j
import os.path
import collections.abc
from typing import List, Optional
from collections import OrderedDict as OD
from pathlib import Path as Path


def uses_some(items: List[int]) -> str:
    return sys.argv[0] + str(items) + OD.__name__
