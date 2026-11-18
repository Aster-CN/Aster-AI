# 注意：mods/ 不打进 exe。打包后 mods/ 目录跟 AsterAI.exe 放在一起（见 agent_gui._app_root），
# 这样用户能自己增删 MOD，也不用重新打包。
a = Analysis(
    ['agent_gui.py'],
    pathex=[],
    binaries=[],
    datas=[
        ('train_aster.py', '.'),
        ('requirements-train.txt', '.'),
        ('README.md', '.'),
        ('NOTICE.md', '.'),
    ],
    hiddenimports=['ntplib'],
    hookspath=[],
    runtime_hooks=[],
    excludes=['unsloth', 'torch', 'transformers', 'datasets', 'trl', 'peft'],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, [],
    name='AsterAI', debug=False, strip=False, upx=True,
    console=False, icon=None)