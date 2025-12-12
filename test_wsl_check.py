import sys
sys.path.insert(0, 'src')
from bioforge.pipeline.wsl_tools import is_wsl_available, check_wsl_tool

print('WSL available:', is_wsl_available())
print('samtools available:', check_wsl_tool('samtools'))
