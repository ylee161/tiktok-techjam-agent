import os
import sys

import pytest

KIT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if KIT_ROOT not in sys.path:
    sys.path.insert(0, KIT_ROOT)

DATA_DIR = os.path.join(KIT_ROOT, 'KuaiRand-Pure', 'data')


@pytest.fixture(scope='session')
def data_dir():
    if not os.path.isdir(DATA_DIR):
        pytest.skip(f"KuaiRand-Pure data not found at {DATA_DIR}")
    return DATA_DIR
