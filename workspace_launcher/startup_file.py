"""startup.blend の控えと復元 (設計書 8 章)。

他のアドオンが起動ファイルを保存すると、Maya や Blender で始めても中身がそのシーンになる。
起動のたびに内容を調べ、変わっていたら控えを取り、戻せるようにする。本拡張は起動ファイルを
自分では作らない。書くのは "Restore Startup File…" だけ。
"""
import hashlib
import os
import re
import shutil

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


def backups():
    """[(ファイル名, ハッシュ)] 古い順。"""
    found = [(m.group(0), m.group(2)) for m in map(_NAME.match, sorted(os.listdir(folder()))) if m]
    return found


def backup():
    """今の startup.blend の控えを取る。直前の控えと同じ内容なら作らない。"""
    current = digest(path())
    made = backups()
    if not current or (made and made[-1][1] == current):
        return
    number = int(made[-1][0][:6]) + 1 if made else 1
    shutil.copy2(path(), os.path.join(folder(), f"{number:06d}-{current}.blend"))
    for name, _ in backups()[:-KEEP]:
        os.remove(os.path.join(folder(), name))


def check(data):
    """前回から変わっていたら控えを取って記録する。data を変えたら True。"""
    current = digest(path())
    previous = data["startup_hash"]
    if current == previous:
        return False
    backup()
    data["startup_hash"] = current
    if previous is not None:  # 初回は比べる相手がない
        data["startup_changed"] = True
        data["startup_previous"] = previous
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
    data["startup_hash"] = digest(path())
    data["startup_changed"] = False
    return True
