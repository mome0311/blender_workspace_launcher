"""startup.blend の控えと復元 (設計書 8 章)。

他のアドオンが起動ファイルを保存すると、Maya や Blender で始めても中身がそのシーンになる。
起動のたびに内容を調べ、変わっていたら控えを取り、戻せるようにする。本拡張は起動ファイルを
自分では作らない。書くのは "Restore Startup File…" だけ。
"""
import hashlib
import os
import re
import shutil
import time

import bpy

KEEP = 5
_NAME = re.compile(r"^(\d{6})-([0-9a-f]{64})\.blend$")


def path():
    return os.path.join(bpy.utils.user_resource("CONFIG"), "startup.blend")


def folder():
    return bpy.utils.extension_path_user(__package__, path="startup_backups", create=True)


def digest(file):
    """内容のハッシュ。ファイルがなければ ""。"""
    if not os.path.isfile(file):
        return ""
    with open(file, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


_cache = {}


def current_digest():
    """描画用。更新日時とサイズが同じ間は、前の結果を使う。"""
    try:
        stat = os.stat(path())
    except OSError:
        return ""
    key = (path(), stat.st_mtime_ns, stat.st_size)
    if key not in _cache:
        _cache.clear()
        _cache[key] = digest(path())
    return _cache[key]


def saved_time(name):
    saved = os.path.getmtime(os.path.join(folder(), name))
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(saved))


def backups():
    """[(ファイル名, ハッシュ)] 古い順。"""
    found = [(m.group(0), m.group(2)) for m in map(_NAME.match, sorted(os.listdir(folder()))) if m]
    return found


def backup(protect=None):
    """今の startup.blend を最新の控えにする。同じ内容の控えがあれば、それを最新にする。

    protect のハッシュの控えは、整理で消さない。
    """
    current = digest(path())
    made = backups()
    if not current or (made and made[-1][1] == current):
        return
    number = int(made[-1][0][:6]) + 1 if made else 1
    target = os.path.join(folder(), f"{number:06d}-{current}.blend")
    same = next((n for n, d in made if d == current), None)
    if same:
        os.replace(os.path.join(folder(), same), target)
    else:
        shutil.copy2(path(), target)
    made = backups()
    removable = [n for n, d in made[:-1] if d != protect]
    for name in removable[:max(len(made) - KEEP, 0)]:
        os.remove(os.path.join(folder(), name))


def check(data):
    """前回から変わっていたら控えを取って記録する。data を変えたら True。

    利用者に知らせるまで (startup_changed の間) は、戻り先を最初の変更の前のままにする。
    """
    current = digest(path())
    previous = data["startup_hash"]
    if current == previous:
        return False
    if previous is not None:  # 初回は比べる相手がない
        if not data["startup_changed"]:
            data["startup_previous"] = previous
        data["startup_changed"] = current != data["startup_previous"]
    backup(data["startup_previous"] if data["startup_changed"] else None)
    data["startup_hash"] = current
    return True


def source(data, name=""):
    """戻す控えのファイル名。"" は「起動ファイルなし」に戻す。戻せなければ None。"""
    made = backups()
    if name:
        return name if any(n == name for n, _ in made) else None
    previous = data["startup_previous"]
    if previous == "":
        return "" if data["startup_changed"] else None
    return next((n for n, d in reversed(made) if d == previous), None)


def restore(data, name=""):
    """現物を控えてから戻す。"""
    target = source(data, name)
    if target is None:
        return False
    content = None
    if target:  # 控えの整理で消える前に読む
        with open(os.path.join(folder(), target), "rb") as f:
            content = f.read()
    backup()
    if content is None:
        if os.path.isfile(path()):
            os.remove(path())
    else:
        temporary = path() + ".tmp"
        with open(temporary, "wb") as f:
            f.write(content)
        os.replace(temporary, path())
    backup()  # 戻した内容が、次の上書きと整理で失われないように最新にする
    data["startup_hash"] = digest(path())
    data["startup_changed"] = False
    return True
