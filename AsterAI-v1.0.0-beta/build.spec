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