# 注意：mods/ 不打进 exe。打包后 mods/ 目录跟 AsterAI.exe 放在一起（见 agent_gui._app_root），
# 这样用户能自己增删 MOD，也不用重新打包。
#
# 用 onedir（文件夹）而不是 onefile（单文件）：
#   * onefile 每次启动都要把 26MB 解包到 %TEMP%，启动慢，且临时目录不可写时直接起不来；
#   * onedir 启动时不写任何临时目录，引擎和 mods 本来就在 exe 旁边，形态更自然。
a = Analysis(
    ['agent_gui.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('train_aster.py', '.'),
        ('requirements-train.txt', '.'),
        ('README.md', '.'),
        ('NOTICE.md', '.'),
        # 窗口/任务栏图标：四芒星。透明版给 Tk 用，ico 给 exe 用。
        ('assets/AsterAI-transparent.png', 'assets'),
        ('assets/AsterAI.png', 'assets'),
        ('assets/AsterAI.ico', 'assets'),
    ],
    # mods/ 是运行时动态加载的，PyInstaller 静态分析看不到它们的依赖，必须显式列出，
    # 否则打包后会报 No module named 'html.parser' / 'xml.etree'。
    hiddenimports=[
        'ntplib',
        'html',
        'html.parser',
        'xml.etree',
        'xml.etree.ElementTree',
        'email.utils',
        'urllib.parse',
        'concurrent.futures',
        'gzip',
    ],
    hookspath=[],
    runtime_hooks=[],
    excludes=['unsloth', 'torch', 'transformers', 'datasets', 'trl', 'peft'],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='AsterAI',
    debug=False,
    strip=False,
    upx=True,
    console=False,
    icon='assets/AsterAI.ico',
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    name='AsterAI',
)
