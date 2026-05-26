# -*- mode: python ; coding: utf-8 -*-
#
# PyInstaller spec for Project/Data Tracker.
#
# Build with:
#     python3 -m PyInstaller project_data_tracker.spec --noconfirm --clean
#
# On macOS this produces:  dist/Project-Data Tracker.app
#   (the on-disk filename uses a hyphen because '/' is a path separator;
#    Finder and the Dock show the display name "Project/Data Tracker" via
#    CFBundleDisplayName below.)
# On Windows / Linux it produces:
#     dist/Project-Data Tracker/Project-Data Tracker(.exe)

block_cipher = None

a = Analysis(
    ['launcher.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('templates', 'templates'),
        ('static', 'static'),
    ],
    hiddenimports=[
        'app',
        # Markdown's extensions are imported lazily; PyInstaller misses them.
        'markdown.extensions.fenced_code',
        'markdown.extensions.tables',
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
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
    name='Project-Data Tracker',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,           # windowed app on macOS / Windows
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name='Project-Data Tracker',
)

app = BUNDLE(
    coll,
    name='Project-Data Tracker.app',
    icon=None,
    bundle_identifier='com.projectdatatracker.app',
    info_plist={
        'NSHighResolutionCapable': True,
        'CFBundleShortVersionString': '1.0.0',
        'CFBundleVersion': '1',
        # CFBundleName is the short menu-bar name; CFBundleDisplayName is
        # what Finder and the Dock label the app. Putting the slash in the
        # display name keeps it visible while the on-disk filename stays
        # path-safe.
        'CFBundleName': 'Project Data Tracker',
        'CFBundleDisplayName': 'Project/Data Tracker',
        # LSUIElement = False keeps a Dock icon visible.
        'LSUIElement': False,
        # The app doesn't browse arbitrary user files itself; data is read
        # from ~/Documents/Project Data Tracker by default. No special
        # entitlements needed unless you later sign and notarize the bundle.
    },
)
