"""便捷入口脚本"""
import sys
import os
from pathlib import Path

# Get the project root (parent of src/)
project_root = Path(__file__).parent
src_path = project_root / 'src'

# Add project root to path (for package resolution)
sys.path.insert(0, str(project_root))

# Change to project directory so data paths work
os.chdir(project_root)

# Run as module so relative imports work in src/
from src.main import main

if __name__ == '__main__':
    sys.exit(main())