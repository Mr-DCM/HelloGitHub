from pathlib import Path
import subprocess
import sys
import webbrowser

root = Path(__file__).resolve().parent
try:
    branch = subprocess.check_output(['git', 'branch', '--show-current'], cwd=root, text=True).strip()
    if branch != 'master':
        raise SystemExit('请将此脚本放在早报仓库根目录，并切换到 master 分支。')
    subprocess.run(['git', 'pull', '--ff-only', 'origin', 'master'], cwd=root, check=True)
except (OSError, subprocess.CalledProcessError):
    print('同步失败，以下只预览本地已有早报。', file=sys.stderr)
subprocess.run([sys.executable, 'scripts/build_site.py'], cwd=root, check=True)
webbrowser.open((root / 'FinancialEarlyNews/_site/index.html').as_uri())
