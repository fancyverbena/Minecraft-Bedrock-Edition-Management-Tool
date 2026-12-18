import os
import re
import time
import json
import hashlib
import shutil
import subprocess
import sys
import tempfile
import locale
import warnings
import ctypes
import atexit
import winreg
import traceback

import requests
import win32api
from tqdm import tqdm

warnings.filterwarnings("ignore", category=DeprecationWarning)

ONIX_RELEASES_API = (
    "https://api.github.com/repos/OnixClient/onix_compatible_appx/releases"
)
GITHUB_HEADERS = {
    "Accept": "application/vnd.github+json",
    "User-Agent": "BedrockUpdater/1.0 (Python requests)",
}

PYROCLASTIC_LATEST_API = (
    "https://api.github.com/repos/Aetopia/Pyroclastic/releases/latest"
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LANG_DIR = os.path.join(BASE_DIR, "languages")
DEFAULT_LANG = "en"

CACHE_DIR = os.path.join(BASE_DIR, "cache")
UPDATE_CHECK_INTERVAL = 24 * 60 * 60

MINECRAFT_PFN = "Microsoft.MinecraftUWP_8wekyb3d8bbwe"
RELEASES_PER_PAGE = 10

ELEVATION_MARKER = os.path.join(
    tempfile.gettempdir(), "bedrock_updater_elevated.marker"
)
CRASH_LOG = os.path.join(tempfile.gettempdir(), "bedrock_updater_crash.log")

DEFAULT_MESSAGES = {
    "language_name": "English",
    "main_menu": {
        "title": "========== Minecraft Bedrock Edition Updater ==========",
        "update_check": "Check for Updates",
        "downgrade": "Version Downgrade",
        "install_pyroclastic": "Install / Uninstall Pyroclastic (Auto-Update Bypass)",
        "language": "Language Settings",
        "launch": "Launch Minecraft",
        "folders": "Open Folder (Install / Save Data)",
        "exit": "Exit",
        "select": "Select",
        "invalid_input": "Invalid input",
    },
    "update": {
        "auto_checking": "Checking for updates automatically...",
        "new_version_available": "New version available: {0}",
        "proceed_with_update": "Proceed with update? (y/n): ",
        "no_update": "You are on the latest version",
        "current_version": "Current version: {0}",
        "latest_version": "Latest version: {0}",
        "get_failed": "Failed to get version",
        "updating": "Updating...",
        "update_complete": "Update complete",
        "update_failed": "Update failed",
        "downloading": "Downloading {0}...",
        "download_complete": "Download complete: {0}",
        "download_failed": "Download failed: {0}",
        "installing": "Installing...",
        "install_complete": "Installation complete",
        "install_failed": "Installation failed: {0}",
        "no_releases": "Could not fetch release information",
        "version_not_found": "Installer for version {0} not found",
        "using_fallback": "Using version {0} instead",
        "selected_release": "Selected release: {0} / {1}",
        "opening_store": "Opening Microsoft Store updates page...",
    },
    "downgrade": {
        "warning": "Downgrade is at your own risk.",
        "proceed": "Proceed? (y/n): ",
        "select_version": "Select version",
        "select_mode": (
            "\n1: Auto install\n"
            "2: Manual install\n"
            "3: Uninstall → Auto install\n"
            "Select (1/2/3): "
        ),
        "cancelled": "Cancelled",
        "success": "Downgrade successful!",
        "auto_failed": "Auto install failed — continue manually",
        "manual_instructions": (
            "\nManual install steps\n"
            " 1. Open file in Explorer: {0}\n"
            " 2. Allow install → wait for completion\n"
        ),
        "open_folder": "Open download folder? (y/n): ",
        "page_help": (
            "\nOperation: enter a number / n=next page / p=previous page / q=cancel"
        ),
        "page_title": "=== Version list (Page {0}/{1} / Total {2}) ===",
        "select_prompt": "Select: ",
        "last_page": "Already on the last page",
        "first_page": "Already on the first page",
        "out_of_range": "Number out of range",
        "invalid_input": "Invalid input",
        "no_versions": "No installable versions (.appx/.msixbundle etc.)",
        "total_installable": "Installable versions: {0} ({1} per page)",
    },
    "pyroclastic": {
        "menu_title": "=== Pyroclastic (Auto-Update Bypass) ===",
        "status_installed": "Current status: Installed",
        "status_not_installed": "Current status: Not installed",
        "status_unknown": "Current status: Minecraft not found",
        "menu_prompt": "\n1: Install  2: Uninstall  0: Back\nSelect: ",
        "installing": "Installing Pyroclastic (auto-update bypass)...",
        "download_failed": "Failed to download gamelaunchhelper.dll",
        "install_failed": "Failed to install Pyroclastic",
        "installed": "Pyroclastic installed successfully",
        "already_installed": "Pyroclastic is already installed",
        "not_installed": "Pyroclastic is not installed",
        "uninstalled": "Pyroclastic uninstalled successfully",
        "uninstall_failed": "Failed to uninstall: {0}",
        "minecraft_not_found": "Minecraft installation folder not found",
        "folder_not_found": "Minecraft installation folder does not exist: {0}",
        "downloading": "Downloading gamelaunchhelper.dll...",
        "copying": "Copying gamelaunchhelper.dll...",
        "verify": "Verifying installation...",
        "location": "Installed to: {0}",
    },
    "gui": {
        "subtitle": "Update / downgrade Minecraft Bedrock and keep your version with Pyroclastic",
        "current_version": "Current",
        "latest_version": "Latest",
        "unknown": "Unknown",
        "check_updates": "Check for Updates",
        "update_latest": "Update to Latest",
        "version_list": "Versions (Onix mirror)",
        "load_versions": "Load Version List",
        "install_selected": "Install Selected Version",
        "mode_auto": "Auto install",
        "mode_uninstall_auto": "Uninstall, then auto install",
        "mode_manual": "Manual install (open in Explorer)",
        "pyro_install": "Install Pyroclastic",
        "pyro_uninstall": "Uninstall Pyroclastic",
        "launch": "Launch Minecraft",
        "install_folder": "Install Folder",
        "save_folder": "Save Data Folder",
        "language": "Language",
        "ready": "Ready",
        "working": "Working...",
        "no_version_selected": "Select a version from the list first.",
        "confirm_install": "Install version {0}?\nMode: {1}",
        "confirm_update": "Update to the latest version?",
        "confirm_title": "Confirm",
        "admin": "Administrator",
        "non_admin": "Not administrator (install may fail)",
        "update_available": "New version available: {0}",
        "up_to_date": "You are on the latest version",
    },
}


CONFIG_PATH = os.path.join(BASE_DIR, "config.json")


def load_config():
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_config(config):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=4, ensure_ascii=False)
        return True
    except Exception:
        return False


def detect_system_language(available):
    """Best-effort UI language from the OS locale.

    Handles both 'ja_JP' style and Windows 'Japanese_Japan' style
    names, and maps Chinese to the shipped zh-CN pack (slicing the
    first two characters could never produce 'zh-CN').
    """
    try:
        name = (locale.getlocale()[0] or "").lower()
    except Exception:
        name = ""
    for prefix, code in (
        ("ja", "ja"),
        ("japanese", "ja"),
        ("ko", "ko"),
        ("korean", "ko"),
        ("zh", "zh-CN"),
        ("chinese", "zh-CN"),
        ("en", "en"),
        ("english", "en"),
    ):
        if name.startswith(prefix) and code in available:
            return code
    return None


class Translator:
    def __init__(self):
        self.messages = {}
        self.current_lang = DEFAULT_LANG
        self.available_languages = self._get_available_languages()

        # A saved choice wins; a missing/invalid one (including the
        # empty config shipped in the repo) falls back to the OS
        # language instead of silently staying on the default.
        saved_lang = load_config().get("language")
        if saved_lang in self.available_languages:
            self.current_lang = saved_lang
        else:
            detected = detect_system_language(self.available_languages)
            if detected:
                self.current_lang = detected

        self._load_messages()
        if not self.messages:
            self.messages = DEFAULT_MESSAGES

    def _get_available_languages(self):
        languages = {}
        if os.path.exists(LANG_DIR):
            for file in os.listdir(LANG_DIR):
                if file.endswith(".json"):
                    lang_code = file[:-5]
                    try:
                        with open(
                            os.path.join(LANG_DIR, file), encoding="utf-8"
                        ) as f:
                            lang_data = json.load(f)
                            languages[lang_code] = lang_data.get(
                                "language_name", lang_code
                            )
                    except Exception:
                        pass
        return languages or {"en": "English", "ja": "日本語"}

    def _load_messages(self):
        try:
            file_path = os.path.join(LANG_DIR, f"{self.current_lang}.json")
            if os.path.exists(file_path):
                with open(file_path, encoding="utf-8") as f:
                    self.messages = json.load(f)
        except Exception:
            self.messages = {}

    def get(self, key, *args):
        try:
            value = self.messages
            for k in key.split("."):
                value = value[k]
            return value.format(*args) if args else value
        except Exception:
            try:
                value = DEFAULT_MESSAGES
                for k in key.split("."):
                    value = value[k]
                return value.format(*args) if args else value
            except Exception:
                return key

    def save_language_setting(self):
        # Preserve other settings (e.g. auto_update_check) instead of
        # overwriting the whole config with just the language.
        config = load_config()
        config["language"] = self.current_lang
        save_config(config)

    def change_language(self):
        print("\n=== 言語設定 / Language Settings ===")
        # Stable numbering: os.listdir order is arbitrary.
        langs = sorted(self.available_languages.items())
        if not langs:
            print("No languages available.")
            return False
        for i, (code, name) in enumerate(langs, 1):
            print(f"{i}: {name} ({code})")
        try:
            choice = int(
                safe_input("\n選択 / Select (1-{}): ".format(len(langs))) or ""
            )
            if 1 <= choice <= len(langs):
                self.current_lang = langs[choice - 1][0]
                self._load_messages()
                if not self.messages:
                    self.messages = DEFAULT_MESSAGES
                self.save_language_setting()
                print("✅ 言語を変更しました / Language changed")
                return True
        except ValueError:
            pass
        return False


tr = Translator()


def safe_input(prompt=""):
    """input() that returns None on EOF / Ctrl+C instead of crashing."""
    try:
        return input(prompt)
    except (EOFError, KeyboardInterrupt):
        print()
        return None


def ask_yes_no(prompt, default=False):
    """Accept y/yes/はい (and n/no/いいえ); empty answer = default."""
    while True:
        answer = safe_input(prompt)
        if answer is None:
            return False
        answer = answer.strip().lower()
        if not answer:
            return default
        if answer in ("y", "yes", "はい", "うん"):
            return True
        if answer in ("n", "no", "いいえ"):
            return False
        print(tr.get("main_menu.invalid_input"))


def is_admin():
    test_name = "BedrockUpdaterAdminTest"
    try:
        with winreg.CreateKeyEx(
            winreg.HKEY_LOCAL_MACHINE,
            f"SOFTWARE\\{test_name}",
            0,
            winreg.KEY_WRITE | winreg.KEY_WOW64_64KEY,
        ) as k:
            winreg.SetValueEx(k, "t", 0, winreg.REG_DWORD, 1)
        try:
            winreg.DeleteKey(
                winreg.HKEY_LOCAL_MACHINE, f"SOFTWARE\\{test_name}"
            )
        except Exception:
            pass
        return True
    except OSError:
        return False


def elevate_and_exit():
    try:
        script = os.path.abspath(sys.argv[0])
        script_dir = os.path.dirname(script)

        try:
            with open(ELEVATION_MARKER, "w") as f:
                f.write("1")
        except Exception:
            pass

        if getattr(sys, "frozen", False):
            target = [sys.executable] + sys.argv[1:]
        else:
            target = [sys.executable, script] + sys.argv[1:]

        def bat_quote(value):
            # '%' would be expanded by cmd.exe even inside quotes, and a
            # '"' would break out of the quoted argument.
            return '"' + str(value).replace("%", "%%").replace('"', "") + '"'

        args_str = " ".join(bat_quote(a) for a in target)

        # Unpredictable name in the shared temp dir: a fixed .bat path
        # could be pre-created/swapped by another local process and
        # would then be executed elevated via ShellExecuteW "runas".
        fd, bat_path = tempfile.mkstemp(
            prefix="bedrock_updater_elevate_", suffix=".bat"
        )
        os.close(fd)

        bat_lines = [
            "@echo off",
            "chcp 65001 > nul",
            f'cd /d {bat_quote(script_dir)}',
            args_str,
            "set RC=%ERRORLEVEL%",
            "if not %RC%==0 (",
            "  echo.",
            "  echo ========================================",
            "  echo  エラー終了コード: %RC%",
            "  echo ========================================",
            "  echo ログ: %TEMP%\\bedrock_updater_crash.log",
            "  pause",
            ")",
        ]
        bat_content = "\r\n".join(bat_lines) + "\r\n"

        write_ok = False
        for enc in ("cp932", "mbcs", "utf-8"):
            try:
                with open(bat_path, "w", encoding=enc) as f:
                    f.write(bat_content)
                write_ok = True
                break
            except Exception:
                continue
        if not write_ok:
            print("❌ 昇格用バッチの作成に失敗")
            return False

        ret = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", bat_path, None, script_dir, 1
        )
        return int(ret) > 32
    except Exception as e:
        print(f"❌ 昇格実行に失敗: {e}")
        return False


def run_ps(cmd: str, capture=True, env=None, strict=False):
    # strict=True turns PowerShell cmdlet errors into terminating errors.
    # Without it, cmdlets such as Add-AppxPackage can fail while
    # PowerShell still exits with code 0, so callers would report a
    # failed install/uninstall as a success.
    if strict:
        cmd = "$ErrorActionPreference = 'Stop'; " + cmd
    try:
        result = subprocess.run(
            ["powershell", "-NoLogo", "-NoProfile", "-Command", cmd],
            capture_output=capture,
            text=True,
            encoding="cp932",
            errors="replace",
            env=env,
        )
        return result.returncode, result.stdout, result.stderr
    except Exception as e:
        return 1, "", str(e)


def run_ps_path(cmd: str, **paths):
    """Run PowerShell passing file paths via environment variables.

    Paths must never be interpolated into the command string: a path or
    file name containing quotes, '$' or ';' (for example one that came
    from a remote release asset name) would otherwise be executed as
    PowerShell code by the (elevated) shell.
    """
    env = dict(os.environ)
    env.update(paths)
    return run_ps(cmd, env=env, strict=True)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def asset_sha256(asset):
    """SHA-256 digest GitHub reports for a release asset, or None."""
    digest = (asset or {}).get("digest") or ""
    if digest.startswith("sha256:"):
        value = digest[len("sha256:"):].strip().lower()
        if re.fullmatch(r"[0-9a-f]{64}", value):
            return value
    return None


def sanitize_filename(name, fallback="download.bin"):
    """Reduce a remote-supplied file name to a safe plain file name."""
    base = os.path.basename(str(name or "").replace("\\", "/"))
    base = re.sub(r"[^A-Za-z0-9._-]", "_", base).lstrip(".")
    return base or fallback


def private_temp_path(filename):
    """Create a private, unpredictably named temp file for a download.

    Fixed names under the shared temp directory let another local
    process pre-create or swap the file between download and install,
    which matters because this tool runs elevated.
    """
    safe = sanitize_filename(filename)
    suffix = os.path.splitext(safe)[1]
    fd, path = tempfile.mkstemp(prefix="bedrock_updater_", suffix=suffix)
    os.close(fd)
    return path


def download_verified(url, filename, expected_sha256, label, progress=None):
    """Download to a private temp file and verify its SHA-256.

    Fails closed: when GitHub reports no digest for the asset, or the
    downloaded bytes do not match it, nothing is returned and the
    partial file is removed, so unverified bytes are never installed.
    progress(done_bytes, total_bytes), when given, replaces the tqdm
    console bar (used by the GUI progress bar).
    """
    if not expected_sha256:
        print(f"❌ {label}: リリース情報に SHA256 が無いため、検証できないダウンロードを中止しました")
        return None
    temp_path = private_temp_path(filename)
    try:
        with requests.get(url, stream=True, timeout=60) as r:
            r.raise_for_status()
            total = int(r.headers.get("content-length", 0))
            h = hashlib.sha256()
            done = 0
            bar = None if progress else tqdm(total=total, unit="iB", unit_scale=True)
            try:
                with open(temp_path, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1024 * 1024):
                        if chunk:
                            h.update(chunk)
                            f.write(chunk)
                            done += len(chunk)
                            if progress:
                                progress(done, total)
                            elif bar:
                                bar.update(len(chunk))
            finally:
                if bar:
                    bar.close()
        actual = h.hexdigest()
        if actual.lower() != expected_sha256.lower():
            print(f"❌ {label}: SHA256 が一致しません (expected {expected_sha256}, got {actual})")
            try:
                os.remove(temp_path)
            except Exception:
                pass
            return None
        print(f"✅ {label}: SHA256 検証OK")
        return temp_path
    except Exception as e:
        print(f"❌ {label}: {e}")
        try:
            os.remove(temp_path)
        except Exception:
            pass
        return None


def open_in_explorer(path):
    # Pass the path as a single argv element; never build a shell
    # command string out of it.
    try:
        subprocess.run(["explorer", f"/select,{path}"], check=False)
    except Exception:
        pass


def get_minecraft_install_folder():
    try:
        rc, out, _ = run_ps(
            'Get-AppxPackage -Name "Microsoft.MinecraftUWP" | '
            "Select -ExpandProperty InstallLocation"
        )
        loc = out.strip()
        if loc and os.path.exists(loc):
            return loc
    except Exception:
        pass

    new_path = r"C:\XboxGames\Minecraft for Windows\Content"
    if os.path.exists(new_path):
        return new_path

    return None


def is_pyroclastic_installed():
    folder = get_minecraft_install_folder()
    if not folder:
        return False
    path = os.path.join(folder, "gamelaunchhelper.dll")
    try:
        return os.path.getsize(path) > 0
    except OSError:
        return False


def get_pyroclastic_asset():
    """(download_url, sha256) for gamelaunchhelper.dll, or (None, None).

    The digest comes from the GitHub releases API; the bare
    releases/latest/download URL on its own offers nothing to verify
    the downloaded DLL against.
    """
    try:
        r = requests.get(
            PYROCLASTIC_LATEST_API, headers=GITHUB_HEADERS, timeout=10
        )
        r.raise_for_status()
        for asset in r.json().get("assets", []):
            if asset.get("name") == "gamelaunchhelper.dll":
                return asset.get("browser_download_url"), asset_sha256(asset)
    except Exception as e:
        print(f"⚠️ Pyroclastic リリース情報取得失敗: {e}")
    return None, None


def install_pyroclastic():
    print(f"\n{tr.get('pyroclastic.installing')}")

    if is_pyroclastic_installed():
        print(f"ℹ️ {tr.get('pyroclastic.already_installed')}")
        return True

    folder = get_minecraft_install_folder()
    if not folder:
        print(f"❌ {tr.get('pyroclastic.minecraft_not_found')}")
        return False
    if not os.path.exists(folder):
        print(
            f"❌ {tr.get('pyroclastic.folder_not_found', folder)}"
        )
        return False

    print(tr.get("pyroclastic.downloading"))
    temp_path = None
    try:
        url, digest = get_pyroclastic_asset()
        if not url:
            print(f"❌ {tr.get('pyroclastic.download_failed')}")
            return False
        temp_path = download_verified(
            url, "gamelaunchhelper.dll", digest, tr.get("pyroclastic.downloading")
        )
        if not temp_path:
            print(f"❌ {tr.get('pyroclastic.download_failed')}")
            return False

        print("✅ ダウンロード完了")
        print(tr.get("pyroclastic.copying"))

        target = os.path.join(folder, "gamelaunchhelper.dll")

        try:
            shutil.copy2(temp_path, target)
        except PermissionError:
            rc, _, err = run_ps_path(
                "Copy-Item -Path $env:BEDROCK_SRC "
                "-Destination $env:BEDROCK_DST -Force -ErrorAction Stop",
                BEDROCK_SRC=temp_path,
                BEDROCK_DST=target,
            )
            if rc != 0:
                print(
                    "⚠️ 権限エラー。管理者権限で実行しているか確認してください。"
                    f" ({err.strip()})"
                )
                return False

        print(tr.get("pyroclastic.verify"))
        # Existence alone is not proof: a truncated or swapped copy must
        # not count as installed, so compare hashes.
        if os.path.exists(target) and sha256_file(target) == sha256_file(temp_path):
            print(f"✅ {tr.get('pyroclastic.installed')}")
            print(tr.get("pyroclastic.location", target))
            return True
        else:
            print(f"❌ {tr.get('pyroclastic.install_failed')}")
            return False

    except requests.RequestException as e:
        print(f"❌ {tr.get('pyroclastic.download_failed')}: {e}")
        return False
    except Exception as e:
        print(f"❌ {tr.get('pyroclastic.install_failed')}: {e}")
        return False
    finally:
        if temp_path:
            try:
                os.remove(temp_path)
            except Exception:
                pass


def uninstall_pyroclastic():
    folder = get_minecraft_install_folder()
    if not folder:
        print(f"❌ {tr.get('pyroclastic.minecraft_not_found')}")
        return False

    target = os.path.join(folder, "gamelaunchhelper.dll")
    if not os.path.exists(target):
        print(f"ℹ️ {tr.get('pyroclastic.not_installed')}")
        return True

    try:
        os.remove(target)
        print(f"✅ {tr.get('pyroclastic.uninstalled')}")
        return True
    except Exception as e:
        print(f"❌ {tr.get('pyroclastic.uninstall_failed', e)}")
        return False


def pyroclastic_menu():
    print("\n" + tr.get("pyroclastic.menu_title"))
    folder = get_minecraft_install_folder()
    if not folder:
        print(tr.get("pyroclastic.status_unknown"))
    elif is_pyroclastic_installed():
        print(tr.get("pyroclastic.status_installed"))
    else:
        print(tr.get("pyroclastic.status_not_installed"))

    sel = (safe_input(tr.get("pyroclastic.menu_prompt")) or "0").strip()
    if sel == "1":
        install_pyroclastic()
    elif sel == "2":
        if is_pyroclastic_installed():
            uninstall_pyroclastic()
        else:
            print(f"ℹ️ {tr.get('pyroclastic.not_installed')}")
    elif sel == "0":
        return
    else:
        print(tr.get("main_menu.invalid_input"))


def get_minecraft_windows_path():
    new_path = (
        r"C:\XboxGames\Minecraft for Windows\Content\Minecraft.Windows.exe"
    )
    if os.path.exists(new_path):
        return new_path

    rc, out, _ = run_ps(
        'Get-AppxPackage -Name "Microsoft.MinecraftUWP" | '
        "Select -ExpandProperty InstallLocation"
    )
    loc = out.strip()
    if loc:
        exe_legacy = os.path.join(loc, "Minecraft.Windows.exe")
        if os.path.exists(exe_legacy):
            return exe_legacy
    return None


def get_current_version(exe_path):
    if not exe_path or not os.path.exists(exe_path):
        return None
    try:
        manifest_path = os.path.join(
            os.path.dirname(exe_path), "AppxManifest.xml"
        )
        if os.path.exists(manifest_path):
            with open(manifest_path, "r", encoding="utf-8") as f:
                content = f.read()
                match = re.search(
                    r'<Identity.*?Version="(\d+\.\d+\.\d+\.\d+)"', content
                )
                if match:
                    return match.group(1)
    except Exception:
        pass
    try:
        info = win32api.GetFileVersionInfo(exe_path, "\\")
        ms, ls = info["FileVersionMS"], info["FileVersionLS"]
        return f"{ms >> 16}.{ms & 0xFFFF}.{ls >> 16}.{ls & 0xFFFF}"
    except Exception:
        pass
    return None


def open_store_updates_page():
    print(tr.get("update.opening_store"))
    os.system("start ms-windows-store://updates")


def get_latest_bedrock_version():
    try:
        r = requests.get("https://aka.ms/MinecraftStatus", timeout=5)
        if r.status_code == 200:
            data = r.json()
            for package in data.get("packages", []):
                if package.get("name") == "Microsoft.MinecraftUWP":
                    v = package.get("version")
                    if v:
                        return v
    except Exception:
        pass

    try:
        r = requests.get(
            "https://launcherapi.mojang.com/v1/products/mcgp/manifest.json",
            timeout=5,
        )
        if r.status_code == 200:
            data = r.json()
            for v in data.get("versions", []):
                if (
                    v.get("platform") == "windows-x64"
                    and v.get("type") == "release"
                ):
                    ver = v.get("version")
                    if ver:
                        return ver
    except Exception:
        pass

    try:
        r = requests.get(
            "https://feedback.minecraft.net/hc/en-us/sections/"
            "360001186971-Release-Changelogs",
            timeout=5,
        )
        if r.status_code == 200:
            match = re.search(
                r"Minecraft — (\d+\.\d+\.\d+(?:\.\d+)?)", r.text
            )
            if match:
                v = match.group(1)
                if v.count(".") == 2:
                    v += ".0"
                return v
    except Exception:
        pass

    return None


def version_tuple(v):
    """Version as a 4-part tuple, so 1.21.120 == 1.21.120.0.

    Sources disagree on part count (manifest 3 parts, AppxManifest 4,
    Onix tags sometimes carry a leading 'v'); comparing raw tuples
    made 1.21.120 < 1.21.120.0 true and produced false update prompts.
    Returns () when no numeric version can be read.
    """
    if not v:
        return ()
    text = str(v).strip().lstrip("vV")
    match = re.search(r"\d+(?:\.\d+)*", text)
    if not match:
        return ()
    parts = [int(x) for x in match.group(0).split(".")]
    return tuple((parts + [0, 0, 0, 0])[:4])


def versions_equal(a, b):
    ta, tb = version_tuple(a), version_tuple(b)
    return bool(ta) and ta == tb


def compare_versions(a, b):
    names = ["メジャー", "マイナー", "パッチ", "ビルド"]
    result = []
    n = max(len(a), len(b))
    for i in range(n):
        x = a[i] if i < len(a) else 0
        y = b[i] if i < len(b) else 0
        if x != y:
            label = names[i] if i < len(names) else f"その他{i}"
            result.append(f"{label}: {x} → {y}")
    return result


def get_onix_versions(max_pages=3):
    """Installable Onix releases, newest first.

    The GitHub API defaults to 30 releases per page, which hid older
    versions from the downgrade list; fetch up to 300 instead.
    """
    releases = []
    try:
        for page in range(1, max_pages + 1):
            r = requests.get(
                ONIX_RELEASES_API,
                headers=GITHUB_HEADERS,
                params={"per_page": 100, "page": page},
                timeout=15,
            )
            r.raise_for_status()
            batch = r.json()
            if not batch:
                break
            releases.extend(batch)
            if len(batch) < 100:
                break
    except Exception as e:
        print(f"⚠️ Onix バージョン一覧取得失敗: {e}")
        if not releases:
            return []
    return [
        (rel["tag_name"], rel["assets"])
        for rel in releases
        if rel.get("assets") and not rel.get("draft")
    ]


def find_asset_url(
    assets, exts=(".msixbundle", ".appxbundle", ".appx", ".msixvc")
):
    """(url, name, sha256) for the first installable asset, or Nones.

    The digest travels with the URL so the download can be verified
    before anything is installed from it.
    """
    for asset in assets:
        name = asset.get("name", "")
        if name.lower().endswith(exts):
            return asset.get("browser_download_url"), name, asset_sha256(asset)

    for asset in assets:
        name = asset.get("name", "").lower()
        if "minecraft" in name and name.endswith((".zip", ".rar")):
            return (
                asset.get("browser_download_url"),
                asset.get("name"),
                asset_sha256(asset),
            )

    return None, None, None


def filter_installable_releases(vers):
    result = []
    for tag, assets in vers:
        url, fname, digest = find_asset_url(assets)
        if url and fname:
            result.append((tag, url, fname, digest))
    return result


def select_release_paged(releases, page_size=RELEASES_PER_PAGE, current_version=None):
    total = len(releases)
    if total == 0:
        print(tr.get("downgrade.no_versions"))
        return None

    total_pages = (total + page_size - 1) // page_size
    page = 0

    while True:
        start = page * page_size
        end = min(start + page_size, total)

        print(
            "\n"
            + tr.get(
                "downgrade.page_title",
                page + 1,
                total_pages,
                total,
            )
        )
        for i in range(start, end):
            tag = releases[i][0]
            fname = releases[i][2]
            marker = "  ← 現在" if versions_equal(tag, current_version) else ""
            print(f"{i + 1}: {tag}  ({fname}){marker}")

        print(tr.get("downgrade.page_help"))
        sel = (safe_input(tr.get("downgrade.select_prompt")) or "q").strip().lower()

        if sel == "q":
            return None
        if sel == "n":
            if page < total_pages - 1:
                page += 1
            else:
                print(tr.get("downgrade.last_page"))
            continue
        if sel == "p":
            if page > 0:
                page -= 1
            else:
                print(tr.get("downgrade.first_page"))
            continue
        if sel.isdigit():
            idx = int(sel) - 1
            if 0 <= idx < total:
                return idx
            print(tr.get("downgrade.out_of_range"))
            continue
        print(tr.get("downgrade.invalid_input"))


DOWNLOAD_CACHE_DIR = os.path.join(CACHE_DIR, "downloads")


def download_bundle(url, filename, expected_sha256=None, progress=None):
    """Verified package download, cached under cache/downloads/.

    Packages are ~2 GB, so re-downloading on every attempt (or after
    a failed install) was the slowest part of using this tool. A
    cached file is only reused after its SHA-256 is re-verified
    against the release digest, and install_appx re-verifies again
    right before installing.
    """
    print(f"\n{tr.get('update.downloading', filename)}")
    if not expected_sha256:
        print(f"❌ {tr.get('update.download_failed', filename)}: SHA256 がありません")
        return None

    cache_path = os.path.join(
        DOWNLOAD_CACHE_DIR, sanitize_filename(filename)
    )
    try:
        if os.path.exists(cache_path) and sha256_file(cache_path) == expected_sha256.lower():
            print(f"✅ キャッシュを使用します: {cache_path}")
            if progress:
                size = os.path.getsize(cache_path)
                progress(size, size)
            return cache_path
    except Exception:
        pass

    # The file name comes from a remote release asset: sanitize it and
    # download under a private, unpredictable temp name instead of
    # os.path.join(tempdir, filename), which allowed both path
    # traversal ('../' in the asset name) and pre-creation / swapping
    # of the file by another local process.
    temp_path = download_verified(
        url,
        filename,
        expected_sha256,
        tr.get("update.downloading", filename),
        progress=progress,
    )
    if not temp_path:
        print(f"❌ {tr.get('update.download_failed', filename)}")
        return None

    try:
        os.makedirs(DOWNLOAD_CACHE_DIR, exist_ok=True)
        shutil.move(temp_path, cache_path)
        print(f"✅ {tr.get('update.download_complete', cache_path)}")
        return cache_path
    except Exception:
        # Cache unavailable (e.g. read-only folder): fall back to the
        # verified temp file and clean it up on exit as before.
        print(f"✅ {tr.get('update.download_complete', temp_path)}")

        def cleanup_temp_file():
            try:
                if os.path.exists(temp_path):
                    os.remove(temp_path)
                    print("✨ 一時ファイルを削除しました")
            except Exception as e:
                print(f"⚠️ 一時ファイルの削除に失敗: {e}")

        atexit.register(cleanup_temp_file)
        return temp_path


def uninstall_minecraft():
    if not is_admin():
        print("⚠️ 管理者権限が必要です。")
        return False
    rc, _, err = run_ps(
        'Get-AppxPackage -Name "Microsoft.MinecraftUWP" | '
        "Remove-AppxPackage -ErrorAction Stop",
        strict=True,
    )
    if rc == 0:
        print("✅ アンインストール完了")
        return True
    print("❌ アンインストール失敗:", err.strip())
    return False


def install_appx(path, force=False, expected_sha256=None):
    if not is_admin():
        print("⚠️ 管理者権限が必要です。")
        return False
    if expected_sha256:
        # Re-verify immediately before installing: the package may
        # have sat in the download cache since it was checked.
        try:
            if sha256_file(path) != expected_sha256.lower():
                print("❌ パッケージの SHA256 が一致しないため、インストールを中止しました")
                return False
        except Exception as e:
            print(f"❌ パッケージを確認できません: {e}")
            return False

    print(tr.get("update.installing"))
    try:
        # The package path is passed via an environment variable, not
        # interpolated into the command string. -AllowUnsigned is gone:
        # the download's SHA-256 is verified against the GitHub release
        # digest before this point, and Windows should still check the
        # package signature instead of installing unsigned packages.
        ps = (
            "Add-AppxPackage -Path $env:BEDROCK_APX_PATH "
            "-ForceApplicationShutdown -ErrorAction Stop"
        )
        if force:
            ps += " -ForceUpdateFromAnyVersion"
        rc, out, err = run_ps_path(ps, BEDROCK_APX_PATH=path)
        combined = (err or "") + (out or "")

        if rc == 0:
            print(f"✅ {tr.get('update.install_complete')}")
            return True

        if "0x80073D06" in combined and not force:
            print("↺ 新しいバージョンが存在 → 強制インストールで処理開始")
            return install_appx(path, force=True, expected_sha256=expected_sha256)

        print(f"❌ {tr.get('update.install_failed', combined.strip())}")
        return False
    except Exception as e:
        print(f"❌ {tr.get('update.install_failed', e)}")
        return False


def start_update_with_powershell():
    latest_version = get_latest_bedrock_version()
    if not latest_version:
        print(f"❌ {tr.get('update.get_failed')}")
        return

    vers = get_onix_versions()
    if not vers:
        print(f"❌ {tr.get('update.no_releases')}")
        return

    installable = filter_installable_releases(vers)
    if not installable:
        print(f"❌ {tr.get('update.no_releases')}")
        return

    url, fname, tag, digest = None, None, None, None
    for r_tag, r_url, r_fname, r_digest in installable:
        if versions_equal(r_tag, latest_version):
            url, fname, tag, digest = r_url, r_fname, r_tag, r_digest
            break

    if not url:
        print(
            f"❌ {tr.get('update.version_not_found', latest_version)}"
        )
        tag, url, fname, digest = installable[0]
        print(f"⚠️ {tr.get('update.using_fallback', tag)}")
        # The newest mirror release is not necessarily the version
        # that was asked for; never install it silently.
        if not ask_yes_no(f"バージョン {tag} をインストールしますか？ (y/n): "):
            print(tr.get("downgrade.cancelled"))
            return

    print(tr.get("update.selected_release", tag, fname))

    path = download_bundle(url, fname, digest)
    if not path:
        return

    try:
        subprocess.run(
            ["taskkill", "/IM", "Minecraft.Windows.exe", "/F"],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except Exception:
        pass

    if install_appx(path, expected_sha256=digest):
        print(f"\n✨ {tr.get('update.update_complete')}: {tag}")
        if is_pyroclastic_installed():
            print("ℹ️ Pyroclastic は既にインストールされています")
        else:
            print("🔄 更新後の自動更新を防ぐため Pyroclastic を適用します...")
            install_pyroclastic()
    else:
        print(f"\n❌ {tr.get('update.update_failed')}")
        print(f"  エクスプローラーで開く: {path}")
        open_in_explorer(path)


def downgrade_minecraft():
    print("\n⚠️ " + tr.get("downgrade.warning"))
    if not ask_yes_no(tr.get("downgrade.proceed")):
        return

    if is_pyroclastic_installed():
        print("ℹ️ Pyroclastic は既にインストールされています")
    else:
        print("🔄 自動更新を防ぐため Pyroclastic をインストールします...")
        if not install_pyroclastic():
            print("⚠️ Pyroclastic のインストールに失敗しました。")
            print("   自動更新が有効なままダウングレードを続行しますか？")
            if not ask_yes_no(tr.get("downgrade.proceed")):
                return

    vers = get_onix_versions()
    if not vers:
        return

    installable = filter_installable_releases(vers)
    if not installable:
        print("❌ " + tr.get("downgrade.no_versions"))
        return

    print(
        "\n"
        + tr.get(
            "downgrade.total_installable",
            len(installable),
            RELEASES_PER_PAGE,
        )
    )

    exe = get_minecraft_windows_path()
    current = get_current_version(exe) if exe else None
    if current:
        print(tr.get("update.current_version", current))
    idx = select_release_paged(
        installable, page_size=RELEASES_PER_PAGE, current_version=current
    )
    if idx is None:
        print(tr.get("downgrade.cancelled"))
        return

    tag, url, fname, digest = installable[idx]

    while True:
        mode = (safe_input(tr.get("downgrade.select_mode")) or "").strip()
        if mode in {"1", "2", "3"}:
            break
        if mode.lower() == "q":
            print(tr.get("downgrade.cancelled"))
            return
        print(tr.get("downgrade.invalid_input"))

    # Download first: mode 3 used to uninstall Minecraft before the
    # replacement package was even fetched, so a failed download left
    # the user with no Minecraft at all.
    path = download_bundle(url, fname, digest)
    if not path:
        return

    if mode == "3":
        if not uninstall_minecraft():
            return

    if mode in {"1", "3"}:
        if install_appx(path, expected_sha256=digest):
            print(f"\n✨ {tr.get('downgrade.success')}")
            if not is_pyroclastic_installed():
                print("🔄 Pyroclastic を再適用します...")
                install_pyroclastic()
            else:
                print("✅ Pyroclastic は正常にインストールされています")
            return
        print("\n" + tr.get("downgrade.auto_failed"))

    print(tr.get("downgrade.manual_instructions", path))
    if ask_yes_no(tr.get("downgrade.open_folder")):
        open_in_explorer(path)
    # A manual install replaces the install folder, dropping the
    # Pyroclastic DLL with it; wait for the user, then re-apply.
    answer = safe_input("手動インストールが終わったら Enter を押してください（スキップは q）: ")
    if answer is not None and answer.strip().lower() != "q":
        if not is_pyroclastic_installed():
            print("🔄 Pyroclastic を再適用します...")
            install_pyroclastic()


def launch_minecraft():
    exe = get_minecraft_windows_path()
    try:
        if exe:
            subprocess.Popen([exe], cwd=os.path.dirname(exe))
        else:
            subprocess.Popen(
                ["explorer", f"shell:AppsFolder\\{MINECRAFT_PFN}!App"]
            )
        print("🚀 Minecraft を起動しました")
        return True
    except Exception as e:
        print(f"❌ Minecraft を起動できません: {e}")
        return False


def save_data_folders():
    """Existing save-data folders, GDK layout first, then UWP."""
    folders = []
    appdata = os.environ.get("APPDATA", "")
    localappdata = os.environ.get("LOCALAPPDATA", "")
    gdk_users = os.path.join(appdata, "Minecraft Bedrock", "Users")
    if os.path.isdir(gdk_users):
        for user_id in sorted(os.listdir(gdk_users)):
            candidate = os.path.join(
                gdk_users, user_id, "games", "com.mojang"
            )
            if os.path.isdir(candidate):
                folders.append(candidate)
    uwp = os.path.join(
        localappdata, "Packages", MINECRAFT_PFN,
        "LocalState", "games", "com.mojang",
    )
    if os.path.isdir(uwp):
        folders.append(uwp)
    return folders


def open_folder(path):
    if path and os.path.isdir(path):
        try:
            subprocess.Popen(["explorer", path])
            return True
        except Exception:
            pass
    print(f"❌ フォルダが見つかりません: {path}")
    return False


def folders_menu():
    print("\n1: インストールフォルダ")
    print("2: セーブデータフォルダ")
    print("0: 戻る")
    sel = (safe_input(tr.get("main_menu.select") + ": ") or "0").strip()
    if sel == "1":
        open_folder(get_minecraft_install_folder())
    elif sel == "2":
        folders = save_data_folders()
        if not folders:
            print("❌ セーブデータフォルダが見つかりません")
        elif len(folders) == 1:
            open_folder(folders[0])
        else:
            for i, folder in enumerate(folders, 1):
                print(f"{i}: {folder}")
            choice = (safe_input(tr.get("main_menu.select") + ": ") or "").strip()
            if choice.isdigit() and 1 <= int(choice) <= len(folders):
                open_folder(folders[int(choice) - 1])


def current_status():
    exe = get_minecraft_windows_path()
    return {
        "version": get_current_version(exe) if exe else None,
        "pyroclastic": is_pyroclastic_installed(),
        "admin": is_admin(),
        "install_folder": get_minecraft_install_folder(),
    }


def check_for_updates_auto():
    if load_config().get("auto_update_check") is False:
        return False
    last_check_file = os.path.join(CACHE_DIR, "last_check.json")
    try:
        if os.path.exists(last_check_file):
            with open(last_check_file, "r") as f:
                data = json.load(f)
                if (
                    time.time() - data["last_check"]
                    < UPDATE_CHECK_INTERVAL
                ):
                    return False
    except Exception:
        pass

    print(tr.get("update.auto_checking"))
    exe = get_minecraft_windows_path()
    cur = get_current_version(exe) if exe else None
    lat = get_latest_bedrock_version()

    # Only remember the check when it actually succeeded; recording a
    # failed check suppressed retries for the next 24 hours.
    if lat:
        try:
            os.makedirs(CACHE_DIR, exist_ok=True)
            with open(last_check_file, "w") as f:
                json.dump({"last_check": time.time()}, f)
        except Exception:
            pass

    if cur and lat:
        print(tr.get("update.current_version", cur))
        print(tr.get("update.latest_version", lat))
        c = version_tuple(cur)
        l = version_tuple(lat)
        if c and l and c < l:
            print(f"🚨 {tr.get('update.new_version_available', lat)}")
            return True
        else:
            print(tr.get("update.no_update"))
    return False


def main():
    was_elevated = os.path.exists(ELEVATION_MARKER)
    try:
        os.remove(ELEVATION_MARKER)
    except Exception:
        pass

    if not is_admin():
        print("⚠️ このツールは管理者権限が必要です。")
        print("   UAC を承認すると管理者権限で再起動します。")
        if ask_yes_no("昇格して再起動しますか？ (y/n): "):
            if elevate_and_exit():
                sys.exit(0)
            print("❌ 昇格できませんでした。")
            safe_input("Enter で終了…")
            sys.exit(1)
        else:
            print("⚠️ 非管理者モードで起動します。")
    else:
        if was_elevated:
            print("✅ 管理者権限で起動しました")

    if check_for_updates_auto():
        if ask_yes_no(tr.get("update.proceed_with_update")):
            start_update_with_powershell()

    status = current_status()
    while True:
        print("\n" + tr.get("main_menu.title"))
        pyro = "Pyroclastic: ✅" if status["pyroclastic"] else "Pyroclastic: ❌"
        print(
            f"  {tr.get('update.current_version', status['version'] or tr.get('update.get_failed'))}"
            f"  /  {pyro}"
        )
        options = [
            ("exit", "0"),
            ("update_check", "1"),
            ("downgrade", "2"),
            ("install_pyroclastic", "3"),
            ("language", "4"),
            ("launch", "5"),
            ("folders", "6"),
        ]

        for key, num in options:
            print(f"{num}: {tr.get(f'main_menu.{key}')}")

        sel = (safe_input(
            f"\n{tr.get('main_menu.select')} (0-6): "
        ) or "0").strip()
        if sel.lower() == "q":
            break

        if not sel.isdigit() or not (0 <= int(sel) <= 6):
            print(tr.get("main_menu.invalid_input"))
            continue

        sel_num = int(sel)
        if sel_num == 0:
            break
        elif sel_num == 1:
            exe = get_minecraft_windows_path()
            cur = get_current_version(exe) if exe else None
            lat = get_latest_bedrock_version()

            print("\n--- バージョン情報 ---")
            print(tr.get("update.current_version", cur or tr.get("update.get_failed")))
            print(tr.get("update.latest_version", lat or tr.get("update.get_failed")))

            if cur and lat:
                c = version_tuple(cur)
                l = version_tuple(lat)
                if c and l:
                    if c < l:
                        print(f"\n🚨 {tr.get('update.new_version_available', lat)}")
                        sub = (safe_input(
                            "\n1: 自動更新  2: Store を開く: "
                        ) or "").strip()
                        if sub == "1":
                            start_update_with_powershell()
                        elif sub == "2":
                            open_store_updates_page()
                    else:
                        print(f"\n🎉 {tr.get('update.no_update')}")
        elif sel_num == 2:
            downgrade_minecraft()
        elif sel_num == 3:
            pyroclastic_menu()
        elif sel_num == 4:
            tr.change_language()
        elif sel_num == 5:
            launch_minecraft()
        elif sel_num == 6:
            folders_menu()

        if sel_num in (1, 2, 3):
            status = current_status()


# ---------------------------------------------------------------------------
# PySide6 GUI (default). The CLI above is kept: run with --cli.
# Long operations run on a worker thread; their print() output is routed
# into the log view and download progress into the progress bar, so the
# verified CLI code paths (SHA-256 checks, strict PowerShell, cache) are
# reused as-is instead of being duplicated for the GUI.
# ---------------------------------------------------------------------------

GUI_QSS = """
QWidget { background: #17171d; color: #ececf1; font-size: 13px; }
QFrame#card { background: #20202a; border: 1px solid #2e2e3d; border-radius: 12px; }
QLabel#title { font-size: 22px; font-weight: 700; }
QLabel#subtitle { color: #a7a7b8; }
QLabel#statusValue { font-size: 16px; font-weight: 700; }
QLabel#statusLabel { color: #a7a7b8; font-size: 11px; }
QPushButton {
    background: #2a2a38; border: 1px solid #3a3a4d; border-radius: 8px;
    padding: 8px 14px;
}
QPushButton:hover { background: #343446; }
QPushButton:disabled { color: #6d6d80; background: #23232e; }
QPushButton#primary { background: #7c5cff; border-color: #7c5cff; color: white; font-weight: 700; }
QPushButton#primary:hover { background: #8d70ff; }
QPushButton#primary:disabled { background: #4a3f7a; color: #b9b3d9; }
QListWidget, QPlainTextEdit, QComboBox {
    background: #1b1b24; border: 1px solid #2e2e3d; border-radius: 8px; padding: 4px;
}
QListWidget::item { padding: 6px 8px; border-radius: 6px; }
QListWidget::item:selected { background: #7c5cff; color: white; }
QProgressBar {
    background: #1b1b24; border: 1px solid #2e2e3d; border-radius: 6px;
    text-align: center; height: 18px;
}
QProgressBar::chunk { background: #7c5cff; border-radius: 6px; }
"""


def run_gui():
    try:
        from PySide6.QtCore import QObject, Qt, QThread, Signal
        from PySide6.QtWidgets import (
            QApplication, QComboBox, QFrame, QHBoxLayout, QLabel,
            QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox,
            QPlainTextEdit, QProgressBar, QPushButton, QVBoxLayout, QWidget,
        )
    except ImportError:
        print("PySide6 が無いため CLI で起動します（pip install PySide6 で GUI が使えます）")
        return main()

    import contextlib

    class Worker(QThread):
        log = Signal(str)
        progress = Signal(int, int)
        done = Signal(bool, object)

        def __init__(self, fn):
            super().__init__()
            self.fn = fn

        def run(self):
            worker = self

            class LogWriter:
                def __init__(self):
                    self.buffer = ""

                def write(self, text):
                    self.buffer += text
                    while "\n" in self.buffer:
                        line, self.buffer = self.buffer.split("\n", 1)
                        if line.strip():
                            worker.log.emit(line)

                def flush(self):
                    if self.buffer.strip():
                        worker.log.emit(self.buffer)
                    self.buffer = ""

            writer = LogWriter()
            try:
                with contextlib.redirect_stdout(writer):
                    result = self.fn(
                        lambda done, total: worker.progress.emit(done, total),
                        lambda message: worker.log.emit(str(message)),
                    )
                writer.flush()
                self.done.emit(bool(result), result)
            except Exception:
                writer.flush()
                self.log.emit(traceback.format_exc())
                self.done.emit(False, None)

    class MainWindow(QMainWindow):
        def __init__(self):
            super().__init__()
            self.worker = None
            self._workers = []
            self.pyro_installed = False
            self.latest_version = None
            self.current_version = None
            self.setWindowTitle("Minecraft Bedrock Edition Updater")
            self.resize(880, 680)
            self.setStyleSheet(GUI_QSS)

            root = QWidget()
            layout = QVBoxLayout(root)
            layout.setContentsMargins(18, 18, 18, 18)
            layout.setSpacing(12)

            self.title_label = QLabel("Minecraft Bedrock Edition Updater")
            self.title_label.setObjectName("title")
            self.subtitle_label = QLabel()
            self.subtitle_label.setObjectName("subtitle")
            layout.addWidget(self.title_label)
            layout.addWidget(self.subtitle_label)

            # Status card: current / latest / Pyroclastic / admin
            status_card = QFrame()
            status_card.setObjectName("card")
            status_layout = QHBoxLayout(status_card)
            self.status_values = {}
            self.status_labels = {}
            for key in ("current", "latest", "pyro", "admin"):
                box = QVBoxLayout()
                label = QLabel()
                label.setObjectName("statusLabel")
                value = QLabel("-")
                value.setObjectName("statusValue")
                box.addWidget(label)
                box.addWidget(value)
                status_layout.addLayout(box)
                self.status_labels[key] = label
                self.status_values[key] = value
            layout.addWidget(status_card)

            # Version list card
            list_card = QFrame()
            list_card.setObjectName("card")
            list_layout = QVBoxLayout(list_card)
            list_header = QHBoxLayout()
            self.version_list_label = QLabel()
            self.load_button = QPushButton()
            self.load_button.clicked.connect(self.load_versions)
            list_header.addWidget(self.version_list_label)
            list_header.addStretch(1)
            list_header.addWidget(self.load_button)
            list_layout.addLayout(list_header)
            self.version_list = QListWidget()
            list_layout.addWidget(self.version_list)
            install_row = QHBoxLayout()
            self.mode_combo = QComboBox()
            self.install_button = QPushButton()
            self.install_button.setObjectName("primary")
            self.install_button.clicked.connect(self.install_selected)
            install_row.addWidget(self.mode_combo, 1)
            install_row.addWidget(self.install_button)
            list_layout.addLayout(install_row)
            layout.addWidget(list_card, 1)

            # Action buttons
            actions = QHBoxLayout()
            self.check_button = QPushButton()
            self.check_button.clicked.connect(self.check_updates)
            self.update_button = QPushButton()
            self.update_button.setObjectName("primary")
            self.update_button.clicked.connect(self.update_latest)
            self.pyro_button = QPushButton()
            self.pyro_button.clicked.connect(self.toggle_pyroclastic)
            self.launch_button = QPushButton()
            self.launch_button.clicked.connect(lambda: launch_minecraft())
            self.folder_button = QPushButton()
            self.folder_button.clicked.connect(self.show_folder_menu)
            for button in (
                self.check_button, self.update_button, self.pyro_button,
                self.launch_button, self.folder_button,
            ):
                actions.addWidget(button)
            layout.addLayout(actions)

            # Progress + log
            self.progress_bar = QProgressBar()
            self.progress_bar.setRange(0, 100)
            self.progress_bar.setValue(0)
            layout.addWidget(self.progress_bar)
            self.log_view = QPlainTextEdit()
            self.log_view.setReadOnly(True)
            self.log_view.setMaximumBlockCount(2000)
            layout.addWidget(self.log_view, 1)

            # Footer: language + state
            footer = QHBoxLayout()
            self.language_label = QLabel()
            self.language_combo = QComboBox()
            for code, name in sorted(tr.available_languages.items()):
                self.language_combo.addItem(f"{name} ({code})", code)
            index = self.language_combo.findData(tr.current_lang)
            if index >= 0:
                self.language_combo.setCurrentIndex(index)
            self.language_combo.currentIndexChanged.connect(self.change_language)
            self.state_label = QLabel()
            footer.addWidget(self.language_label)
            footer.addWidget(self.language_combo)
            footer.addStretch(1)
            footer.addWidget(self.state_label)
            layout.addLayout(footer)

            self.setCentralWidget(root)
            self.retranslate()
            # Sequential: starting both at once would make the second
            # worker a no-op while the first is still running.
            if load_config().get("auto_update_check") is not False:
                self.refresh_status(then=self.check_updates)
            else:
                self.refresh_status()

        # -- helpers ---------------------------------------------------
        def log(self, message):
            self.log_view.appendPlainText(str(message))

        def set_busy(self, busy):
            for button in (
                self.load_button, self.install_button, self.check_button,
                self.update_button, self.pyro_button,
            ):
                button.setEnabled(not busy)
            self.state_label.setText(
                tr.get("gui.working") if busy else tr.get("gui.ready")
            )
            if not busy:
                self.progress_bar.setRange(0, 100)
                self.progress_bar.setValue(0)

        def start_worker(self, fn, on_done=None):
            if self.worker and self.worker.isRunning():
                return
            self.set_busy(True)
            worker = Worker(fn)
            self.worker = worker
            self._workers.append(worker)
            worker.log.connect(self.log)
            worker.progress.connect(self.on_progress)

            def finished(ok, result):
                # Clear before on_done: handlers often chain the next
                # operation (e.g. refresh status), which must not be
                # swallowed by the still-finishing previous thread.
                if worker in self._workers:
                    self._workers.remove(worker)
                if self.worker is worker:
                    self.worker = None
                self.set_busy(False)
                if on_done:
                    on_done(ok, result)

            worker.done.connect(finished)
            worker.start()

        def on_progress(self, done, total):
            if total > 0:
                self.progress_bar.setRange(0, 100)
                self.progress_bar.setValue(int(done * 100 / total))
            else:
                self.progress_bar.setRange(0, 0)

        def confirm(self, text):
            return QMessageBox.question(
                self, tr.get("gui.confirm_title"), text
            ) == QMessageBox.Yes

        def retranslate(self):
            self.subtitle_label.setText(tr.get("gui.subtitle"))
            self.status_labels["current"].setText(tr.get("gui.current_version"))
            self.status_labels["latest"].setText(tr.get("gui.latest_version"))
            self.status_labels["pyro"].setText("Pyroclastic")
            self.status_labels["admin"].setText(tr.get("gui.admin"))
            self.version_list_label.setText(tr.get("gui.version_list"))
            self.load_button.setText(tr.get("gui.load_versions"))
            self.install_button.setText(tr.get("gui.install_selected"))
            self.mode_combo.clear()
            self.mode_combo.addItems([
                tr.get("gui.mode_auto"),
                tr.get("gui.mode_uninstall_auto"),
                tr.get("gui.mode_manual"),
            ])
            self.check_button.setText(tr.get("gui.check_updates"))
            self.update_button.setText(tr.get("gui.update_latest"))
            self.pyro_button.setText(tr.get("gui.pyro_install"))
            self.launch_button.setText(tr.get("gui.launch"))
            self.folder_button.setText(tr.get("main_menu.folders"))
            self.language_label.setText(tr.get("gui.language"))
            self.state_label.setText(tr.get("gui.ready"))

        def change_language(self):
            code = self.language_combo.currentData()
            if code and code != tr.current_lang:
                tr.current_lang = code
                tr._load_messages()
                if not tr.messages:
                    tr.messages = DEFAULT_MESSAGES
                tr.save_language_setting()
                self.retranslate()
                self.refresh_status()

        # -- operations ------------------------------------------------
        def refresh_status(self, then=None):
            def work(progress, log):
                return current_status()

            def done(ok, status):
                if ok and status:
                    self._apply_status(status)
                if then:
                    then()

            self.start_worker(work, done)

        def _apply_status(self, status):
            self.current_version = status["version"]
            self.pyro_installed = status["pyroclastic"]
            self.status_values["current"].setText(
                status["version"] or tr.get("gui.unknown")
            )
            self.status_values["pyro"].setText(
                "✅" if status["pyroclastic"] else "❌"
            )
            self.pyro_button.setText(
                tr.get("gui.pyro_uninstall")
                if status["pyroclastic"]
                else tr.get("gui.pyro_install")
            )
            self.status_values["admin"].setText(
                "✅" if status["admin"] else "❌"
            )

        def check_updates(self):
            def work(progress, log):
                exe = get_minecraft_windows_path()
                cur = get_current_version(exe) if exe else None
                lat = get_latest_bedrock_version()
                return {"current": cur, "latest": lat}

            def done(ok, result):
                if not result:
                    return
                self.current_version = result["current"]
                self.latest_version = result["latest"]
                self.status_values["current"].setText(
                    result["current"] or tr.get("gui.unknown")
                )
                self.status_values["latest"].setText(
                    result["latest"] or tr.get("gui.unknown")
                )
                if result["current"] and result["latest"]:
                    if version_tuple(result["current"]) < version_tuple(result["latest"]):
                        self.log(tr.get("gui.update_available", result["latest"]))
                    else:
                        self.log(tr.get("gui.up_to_date"))

            self.start_worker(work, done)

        def load_versions(self):
            def work(progress, log):
                return filter_installable_releases(get_onix_versions())

            def done(ok, installable):
                self.version_list.clear()
                if not installable:
                    self.log(tr.get("downgrade.no_versions"))
                    return
                for tag, url, fname, digest in installable:
                    marker = "  ← 現在" if versions_equal(tag, self.current_version) else ""
                    item = QListWidgetItem(f"{tag}  ({fname}){marker}")
                    item.setData(Qt.UserRole, (tag, url, fname, digest))
                    self.version_list.addItem(item)
                self.log(
                    tr.get(
                        "downgrade.total_installable",
                        len(installable), RELEASES_PER_PAGE,
                    )
                )

            self.start_worker(work, done)

        def install_selected(self):
            item = self.version_list.currentItem()
            if not item:
                QMessageBox.information(
                    self, tr.get("gui.confirm_title"),
                    tr.get("gui.no_version_selected"),
                )
                return
            tag, url, fname, digest = item.data(Qt.UserRole)
            mode = self.mode_combo.currentIndex()  # 0 auto, 1 uninstall+auto, 2 manual
            if not self.confirm(
                tr.get("gui.confirm_install", tag, self.mode_combo.currentText())
            ):
                return
            self._install_package(tag, url, fname, digest, mode)

        def _install_package(self, tag, url, fname, digest, mode):
            def work(progress, log):
                # Download first, uninstall after (see CLI downgrade).
                path = download_bundle(url, fname, digest, progress=progress)
                if not path:
                    return None
                if mode == 2:
                    return ("manual", path)
                if mode == 1 and not uninstall_minecraft():
                    return None
                if not install_appx(path, expected_sha256=digest):
                    return None
                if not is_pyroclastic_installed():
                    install_pyroclastic()
                return ("done", path)

            def done(ok, result):
                self.refresh_status()
                if not result:
                    return
                kind, path = result
                if kind == "manual":
                    open_in_explorer(path)
                    QMessageBox.information(
                        self, tr.get("gui.confirm_title"),
                        tr.get("downgrade.manual_instructions", path),
                    )
                    def reapply(progress, log):
                        if not is_pyroclastic_installed():
                            return install_pyroclastic()
                        return True
                    self.start_worker(
                        reapply, lambda ok2, r2: self.refresh_status()
                    )
                else:
                    self.log(tr.get("downgrade.success"))

            self.start_worker(work, done)

        def update_latest(self):
            if not self.confirm(tr.get("gui.confirm_update")):
                return

            def fetch(progress, log):
                latest = get_latest_bedrock_version()
                if not latest:
                    return None
                installable = filter_installable_releases(get_onix_versions())
                for tag, url, fname, digest in installable:
                    if versions_equal(tag, latest):
                        return (tag, url, fname, digest, latest, True)
                if installable:
                    tag, url, fname, digest = installable[0]
                    return (tag, url, fname, digest, latest, False)
                return None

            def fetched(ok, result):
                if not result:
                    self.log(tr.get("update.no_releases"))
                    return
                tag, url, fname, digest, latest, exact = result
                if not exact:
                    # Never silently install a different version.
                    if not self.confirm(
                        tr.get("update.version_not_found", latest)
                        + "\n" + tr.get("update.using_fallback", tag)
                    ):
                        return
                self._install_package(tag, url, fname, digest, mode=0)

            self.start_worker(fetch, fetched)

        def toggle_pyroclastic(self):
            installed = self.pyro_installed

            def work(progress, log):
                if installed:
                    return uninstall_pyroclastic()
                return install_pyroclastic()

            self.start_worker(work, lambda ok, r: self.refresh_status())

        def show_folder_menu(self):
            menu = QMenu(self)
            install_action = menu.addAction(tr.get("gui.install_folder"))
            save_action = menu.addAction(tr.get("gui.save_folder"))
            chosen = menu.exec(
                self.folder_button.mapToGlobal(
                    self.folder_button.rect().bottomLeft()
                )
            )
            if chosen is install_action:
                open_folder(get_minecraft_install_folder())
            elif chosen is save_action:
                folders = save_data_folders()
                if folders:
                    open_folder(folders[0])
                else:
                    self.log("❌ セーブデータフォルダが見つかりません")

    app = QApplication(sys.argv)
    if not is_admin():
        answer = QMessageBox.question(
            None,
            "Minecraft Bedrock Edition Updater",
            "このツールは管理者権限が必要です。\n"
            "UAC を承認して管理者権限で再起動しますか？\n"
            "（「いいえ」で非管理者モードのまま起動します）",
        )
        if answer == QMessageBox.Yes:
            if elevate_and_exit():
                return 0
            QMessageBox.warning(
                None, "Minecraft Bedrock Edition Updater",
                "昇格できませんでした。非管理者モードで起動します。",
            )
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == "__main__":
    was_elevated = os.path.exists(ELEVATION_MARKER)
    try:
        if "--cli" in sys.argv:
            main()
        else:
            sys.exit(run_gui())
    except KeyboardInterrupt:
        print("\n終了します…")
    except SystemExit:
        raise
    except BaseException:
        tb = traceback.format_exc()
        try:
            with open(CRASH_LOG, "w", encoding="utf-8") as f:
                f.write(tb)
        except Exception:
            pass
        print("\n" + "=" * 60)
        print("❌ 予期しないエラーが発生しました")
        print("=" * 60)
        print(tb)
        print(f"\nログ保存先: {CRASH_LOG}")
        if was_elevated:
            try:
                input("\nEnter で終了…")
            except EOFError:
                pass
        sys.exit(1)