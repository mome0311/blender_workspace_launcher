"""別プロセスでの分離起動 (設計書 M5)。元の設定は読むだけで、書き換えない。

設定フォルダーをプロファイル専用の場所へ写し、そこで対象外の Managed を外してから起動する。
"""
import json
import os
import shutil
import subprocess

import bpy

from . import model, store

ENV_SOURCE = "WORKSPACE_LAUNCHER_SOURCE"   # 分離起動した側が、元の設定フォルダーを引き継ぐ
ENV_ID = "WORKSPACE_LAUNCHER_ISOLATED"
EXTRA_ARGS = []   # テスト用: 起動する Blender に足す引数
PREPARE = os.path.join(os.path.dirname(__file__), "isolated_prepare.py")


class Error(Exception):
    pass


def source_config():
    return os.environ.get(ENV_SOURCE) or bpy.utils.user_resource("CONFIG")


def config_dir(profile_id):
    return bpy.utils.extension_path_user(__package__, path=f"isolated/{profile_id}", create=True)


def _copy_config(source, dest):
    shutil.rmtree(dest, ignore_errors=True)
    if os.path.isdir(source):
        shutil.copytree(source, dest, dirs_exist_ok=True)
    os.makedirs(dest, exist_ok=True)


def child_data(data, profile_id):
    """分離起動した側のデータ。選択画面を出さず、指定のプロファイルで始める。

    active は Blender にする: 写した設定に対象のキー変更が載っているとは限らないので、
    起動直後の記録で上書きしない。
    """
    data = json.loads(model.dumps(data))
    data.update(on_startup=profile_id, last=profile_id, active=model.BLENDER, error="")
    return data


def prepare(profile_id):
    """専用の設定フォルダーを作り直して、そのパスを返す。"""
    data = store.load()
    target = model.find(data, profile_id)
    if target is None:
        raise Error("Profile not found")
    if not bpy.app.binary_path:
        raise Error("Blender executable not found")
    source, dest = source_config(), config_dir(profile_id)
    enabled = bpy.context.preferences.addons.keys()
    spec = {"package": __package__, "config": dest,
            "data": child_data(data, profile_id),
            "enable": [a for a in target.addons if a in enabled],
            "disable": [a for a in model.managed(data) if a not in target.addons]}
    spec_path = os.path.join(dest, "workspace_launcher_isolated.json")
    try:
        _copy_config(source, dest)
        with open(spec_path, "w", encoding="utf-8") as f:
            json.dump(spec, f)
    except OSError as e:  # shutil.Error も含む
        print("Workspace Launcher: 設定を写せません:", e)
        raise Error("Could not copy the settings. See the system console") from e
    command = [bpy.app.binary_path, "--background", "--python-exit-code", "1",
               "--python", PREPARE, "--", spec_path]
    try:
        result = subprocess.run(command, env=_environment(profile_id, source, dest),
                                capture_output=True, timeout=180)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Error(str(e)) from e
    if result.returncode:
        print(result.stdout.decode(errors="replace")[-4000:])
        print(result.stderr.decode(errors="replace")[-4000:])
        raise Error("Could not prepare the settings. See the system console")
    return dest


def _environment(profile_id, source, dest):
    return dict(os.environ, BLENDER_USER_CONFIG=dest, **{ENV_SOURCE: source, ENV_ID: profile_id})


def launch(profile_id):
    source = source_config()
    dest = prepare(profile_id)
    # このプロセスを閉じても、起動した Blender は残す
    options = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
               else {"start_new_session": True})
    try:
        return subprocess.Popen([bpy.app.binary_path, *EXTRA_ARGS],
                                env=_environment(profile_id, source, dest), **options)
    except OSError as e:
        raise Error(str(e)) from e


class WORKSPACELAUNCHER_OT_open_isolated(bpy.types.Operator):
    bl_idname = "workspace_launcher.open_isolated"
    bl_label = "Open in New Blender"
    bl_description = "このプロファイルだけを有効にした Blender を、もう 1 つ起動する"

    profile: bpy.props.StringProperty()

    def execute(self, context):
        window = context.window
        if window:
            window.cursor_set("WAIT")
        try:
            launch(self.profile)
        except Error as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        finally:
            if window:
                window.cursor_set("DEFAULT")
        return {"FINISHED"}


CLASSES = (WORKSPACELAUNCHER_OT_open_isolated,)
