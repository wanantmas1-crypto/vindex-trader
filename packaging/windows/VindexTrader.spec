# PyInstaller spec for Vindex Trader (WIN-1A foundation)
# Build: pyinstaller packaging/windows/VindexTrader.spec --noconfirm
from pathlib import Path
block_cipher = None
root = Path(SPECPATH).resolve().parents[1]

a = Analysis(
    [str(root / 'desktop_app.py')],
    pathex=[str(root)],
    binaries=[],
    datas=[
        (str(root / 'web'), 'web'),
        (str(root / 'vindex_settings.json'), '.'),
        (str(root / 'pyproject.toml'), '.'),
    ],
    hiddenimports=[
        'vindex.monitoring.ws_server_standalone',
        'vindex.visual_backtest.server',
        'vindex.monitoring.mt5_data_engine',
        'MetaTrader5',
        'webview',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['tests'],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)
pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='VINDEX-AI-TRADER',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='VINDEX-AI-TRADER',
)
