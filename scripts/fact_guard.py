"""
fact_guard — 记忆 / 文档守护脚本

多文件备份、章节级完整性校验、桌面同步与滚动清理。
配置来自同目录的 config.json（可用环境变量 FACT_GUARD_CONFIG 指定其他路径）。

用法:
  python fact_guard.py check              # 检查所有受保护文件的健康状态
  python fact_guard.py backup             # 创建带大小校验的备份
  python fact_guard.py verify             # 对比当前 vs 最近备份，检测异常缩小
  python fact_guard.py recover FILE       # 从桌面副本恢复指定文件
  python fact_guard.py recover --all      # 从桌面副本恢复所有文件
  python fact_guard.py desktop-sync       # 同步所有文件到桌面备份
  python fact_guard.py prune [N]          # 每个文件只保留最近 N 份备份(默认5)
  python fact_guard.py prune [N] --dir D  # 清理指定备份目录

注: recover 需要第二个参数指定文件名（不含路径），如:
  python fact_guard.py recover FACT.md
"""
import os, sys, shutil, datetime, glob, re, json

try:
    sys.stdout.reconfigure(encoding='utf-8')
except Exception:
    pass

# ─── 配置（config.json；环境变量 FACT_GUARD_CONFIG 可覆盖路径） ─────────
CONFIG_PATH = os.environ.get(
    "FACT_GUARD_CONFIG",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json"),
)
with open(CONFIG_PATH, encoding="utf-8") as _f:
    CONFIG = json.load(_f)

AGENT_DIR = CONFIG["agent_dir"]
MEMORY_DIR = CONFIG.get("memory_dir", os.path.join(AGENT_DIR, "memory"))
BACKUP_DIR = CONFIG.get("backup_dir", os.path.join(MEMORY_DIR, "backups"))
DESKTOP_BACKUP_DIR = CONFIG.get("desktop_backup_dir", os.path.join(AGENT_DIR, "desktop-backup"))

# 在 agent 根目录下的文件（如身份文件）
ROOT_FILES = CONFIG.get("root_files", [])
# 在 memory/ 下的文件
MEM_FILES = CONFIG.get("mem_files", [])
ALL_FILES = ROOT_FILES + MEM_FILES

MIN_HEALTHY_LINES = CONFIG.get("min_healthy_lines", {})

def path_of(name):
    """根据文件名返回真实路径（区分代理根目录与 memory 目录）"""
    if name in ROOT_FILES:
        return os.path.join(AGENT_DIR, name)
    return os.path.join(MEMORY_DIR, name)

def get_lines(path):
    if not os.path.exists(path):
        return 0
    with open(path, 'r', encoding='utf-8') as f:
        return len(f.readlines())

def get_size(path):
    return os.path.getsize(path) if os.path.exists(path) else 0

def base_name(name):
    """FACT.md -> FACT ; JOURNAL.jsonl -> JOURNAL"""
    return os.path.splitext(name)[0]

def find_latest_backup(name):
    pattern = os.path.join(BACKUP_DIR, base_name(name) + '_guarded_*')
    files = sorted(glob.glob(pattern))
    return files[-1] if files else None

def get_desktop_path(name):
    return os.path.join(DESKTOP_BACKUP_DIR, name)

# ─── 命令实现 ────────────────────────────────────────

def cmd_check():
    all_ok = True
    for name in ALL_FILES:
        fp = path_of(name)
        lines, size = get_lines(fp), get_size(fp)
        threshold = MIN_HEALTHY_LINES.get(name, 10)
        if not os.path.exists(fp):
            status = 'MISSING'
        elif lines >= threshold:
            status = 'OK'
        else:
            status = 'SHRUNKEN'
        loc = '根目录' if name in ROOT_FILES else 'memory'
        print('  %-16s %-7s %5d 行  %8d 字节  [%s]' % (name, loc, lines, size, status))
        if status != 'OK':
            all_ok = False
    # FACT.md 关键章节检查
    fp = path_of('FACT.md')
    if os.path.exists(fp):
        with open(fp, 'r', encoding='utf-8') as f:
            content = f.read()
        critical = CONFIG.get('critical_sections', [])
        missing = [s for s in critical if s not in content]
        if missing:
            print('  FACT.md 缺失章节: %s' % ', '.join(missing))
            all_ok = False
    print('\n全体记忆文件: %s' % ('健康' if all_ok else '!!异常'))
    return all_ok

def cmd_backup():
    os.makedirs(BACKUP_DIR, exist_ok=True)
    ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    for name in ALL_FILES:
        src = path_of(name)
        if not os.path.exists(src):
            print('  %s 不存在，跳过' % name)
            continue
        ext = os.path.splitext(name)[1]
        dest = os.path.join(BACKUP_DIR, '%s_guarded_%s%s' % (base_name(name), ts, ext))
        shutil.copy2(src, dest)
        lines, size = get_lines(src), get_size(src)
        # JSONL 不能追加注释（会破坏格式），只对 md 写校验尾注
        if ext == '.md':
            with open(dest, 'a', encoding='utf-8') as f:
                f.write('\n<!-- GUARDED_BACKUP: file=%s, lines=%d, size=%d, ts=%s -->\n'
                        % (name, lines, size, ts))
        print('  %-16s → %s  (%d 行, %d 字节)' % (name, os.path.basename(dest), lines, size))
    print('\n备份完成 → %s' % BACKUP_DIR)

def cmd_verify():
    all_ok = True
    for name in ALL_FILES:
        cur = path_of(name)
        cur_lines = get_lines(cur)
        bk = find_latest_backup(name)
        if not bk:
            print('  %-16s 无备份，跳过' % name)
            continue
        bk_lines = get_lines(bk)
        ratio = cur_lines / bk_lines if bk_lines > 0 else 0
        flag = 'OK' if ratio >= 0.8 else 'SHRUNKEN'
        print('  %-16s 当前=%d行  备份=%d行  比例=%.0f%%  [%s]'
              % (name, cur_lines, bk_lines, ratio * 100, flag))
        if ratio < 0.8:
            all_ok = False
    print('\n全体: %s' % ('正常' if all_ok else '!!有文件异常缩小'))
    return all_ok

def cmd_recover(args):
    if not args:
        print('用法: python fact_guard.py recover <文件名>  或  recover --all')
        return
    target = args[0]
    if target == '--all':
        targets = ALL_FILES
    elif target in ALL_FILES:
        targets = [target]
    else:
        print('未知文件: %s，可选: %s' % (target, ', '.join(ALL_FILES)))
        return
    if not os.path.exists(DESKTOP_BACKUP_DIR):
        print('桌面备份目录不存在: %s' % DESKTOP_BACKUP_DIR)
        return
    os.makedirs(BACKUP_DIR, exist_ok=True)
    for name in targets:
        cur_path, desk_path = path_of(name), get_desktop_path(name)
        if not os.path.exists(desk_path):
            print('  %s 桌面副本不存在，跳过' % name)
            continue
        cur_lines, desk_lines = get_lines(cur_path), get_lines(desk_path)
        if desk_lines <= cur_lines:
            print('  %s  桌面副本(%d行) <= 当前(%d行)，跳过' % (name, desk_lines, cur_lines))
            continue
        ts = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        ext = os.path.splitext(name)[1]
        pre = os.path.join(BACKUP_DIR, '%s_pre_recover_%s%s' % (base_name(name), ts, ext))
        shutil.copy2(cur_path, pre)
        shutil.copy2(desk_path, cur_path)
        print('  %s  已从桌面副本恢复 (%d 行)  [原件已存: %s]'
              % (name, desk_lines, os.path.basename(pre)))

def cmd_desktop_sync():
    os.makedirs(DESKTOP_BACKUP_DIR, exist_ok=True)
    for name in ALL_FILES:
        src = path_of(name)
        if not os.path.exists(src):
            print('  %s 不存在，跳过' % name)
            continue
        shutil.copy2(src, get_desktop_path(name))
        print('  %-16s → 桌面  (%d 行)' % (name, get_lines(src)))
    print('\n桌面同步完成 → %s' % DESKTOP_BACKUP_DIR)

# 备份文件名: BASE_guarded_20260901_213000.md / BASE_pre_recover_... / BASE_backup_...
BK_PATTERN = re.compile(r'^(?P<base>.+?)_(guarded|pre_recover|backup)_(?P<ts>\d{8}(_\d{6})?)\.\w+$')

def cmd_prune(args):
    keep = 5
    target_dir = BACKUP_DIR
    rest = list(args)
    if rest and rest[0].isdigit():
        keep = int(rest.pop(0))
    if '--legacy' in rest:
        target_dir = CONFIG.get("legacy_backup_dir", BACKUP_DIR)
    elif '--dir' in rest:
        target_dir = rest[rest.index('--dir') + 1]
    if not os.path.isdir(target_dir):
        print('备份目录不存在: %s' % target_dir)
        return
    groups, unmatched = {}, []
    for f in os.listdir(target_dir):
        fp = os.path.join(target_dir, f)
        if not os.path.isfile(fp):
            continue
        m = BK_PATTERN.match(f)
        if m:
            groups.setdefault(m.group('base'), []).append((m.group('ts'), f))
        else:
            unmatched.append(f)
    deleted, freed = 0, 0
    print('清理目录: %s  (每组保留最近 %d 份)\n' % (target_dir, keep))
    for base in sorted(groups):
        items = sorted(groups[base], reverse=True)  # 时间戳降序
        drop = items[keep:]
        print('  %-14s 共 %3d 份 → 保留 %d，删除 %d' % (base, len(items), min(keep, len(items)), len(drop)))
        for _, f in drop:
            fp = os.path.join(target_dir, f)
            freed += os.path.getsize(fp)
            os.remove(fp)
            deleted += 1
    if unmatched:
        print('\n  以下 %d 个文件命名不规则，已保留未动:' % len(unmatched))
        for f in sorted(unmatched):
            print('    - %s' % f)
    print('\n删除 %d 个文件，释放 %.1f MB' % (deleted, freed / 1024 / 1024))

# ─── 入口 ────────────────────────────────────────────

if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'check'
    if cmd == 'check':
        cmd_check()
    elif cmd == 'backup':
        cmd_backup()
    elif cmd == 'verify':
        cmd_verify()
    elif cmd == 'recover':
        cmd_recover(sys.argv[2:])
    elif cmd == 'desktop-sync':
        cmd_desktop_sync()
    elif cmd == 'prune':
        cmd_prune(sys.argv[2:])
    else:
        print('未知命令: %s' % cmd)
        print('可用: check / backup / verify / recover / desktop-sync / prune')
