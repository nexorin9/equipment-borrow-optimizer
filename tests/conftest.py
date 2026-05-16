"""Test configuration for equipment-borrow-optimizer"""
import sys
from pathlib import Path

# Ensure src is importable as a package
project_root = Path(__file__).parent
src_path = project_root / 'src'

# Add project root, then src to path
sys.path.insert(0, str(project_root))
sys.path.insert(0, str(src_path))