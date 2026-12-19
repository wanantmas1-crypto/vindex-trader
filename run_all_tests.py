import sys
import subprocess

result = subprocess.run([
    sys.executable, "-m", "pytest",
    "vindex/tests/",
    "-v",
    "--tb=short"
], capture_output=True, text=True, cwd=r"C:\Users\user\VINDEX_AI_TRADER", timeout=120)

print("STDOUT:")
print(result.stdout[-5000:] if len(result.stdout) > 5000 else result.stdout)
print("\nSTDERR:")
print(result.stderr[-3000:] if len(result.stderr) > 3000 else result.stderr)
print(f"\nReturn code: {result.returncode}")