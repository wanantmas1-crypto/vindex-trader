import sys
import subprocess

result = subprocess.run([
    sys.executable, "-m", "pytest",
    "vindex/tests/test_tick_reconstruction.py",
    "vindex/tests/test_data_quality.py",
    "-v"
], capture_output=True, text=True, cwd=r"C:\Users\user\VINDEX_AI_TRADER")

print("STDOUT:")
print(result.stdout)
print("\nSTDERR:")
print(result.stderr)
print(f"\nReturn code: {result.returncode}")