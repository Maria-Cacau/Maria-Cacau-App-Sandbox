"""Installer job: installs silently, checks the installed version against the installer's, writes version=<x> to GITHUB_OUTPUT.

The version comes from the uninstall registry entry; when there is none, from the app's own footer."""

import os
import pathlib
import re
import sys
import winreg

import app as driver


def registry_version() -> str | None:
    for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
        try:
            root = winreg.OpenKey(hive, r'Software\Microsoft\Windows\CurrentVersion\Uninstall')
        except OSError:
            continue
        for index in range(winreg.QueryInfoKey(root)[0]):
            try:
                with winreg.OpenKey(root, winreg.EnumKey(root, index)) as key:
                    if driver.NAME in winreg.QueryValueEx(key, 'DisplayName')[0]:
                        return winreg.QueryValueEx(key, 'DisplayVersion')[0]
            except OSError:
                continue
    return None


def footer_version() -> str:
    app = driver.App()
    app.launch()
    try:
        return app.text_of('status_bar.trailing').lstrip('v')
    finally:
        app.kill()


def main(installer: pathlib.Path) -> int:
    wanted = re.search(r'(\d+\.\d+\.\d+)-setup\.exe$', installer.name).group(1)
    driver.install(installer)
    installed = registry_version()
    print(f'installer version {wanted}; registry version {installed}', flush=True)
    shown = footer_version()
    print(f'footer version {shown}', flush=True)
    for source, value in (('registry', installed or wanted), ('footer', shown)):
        if value != wanted:
            print(f'FAIL: {source} says {value}, the installer is {wanted}')
            return 1
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as out:
        out.write(f'version={wanted}\n')
    return 0


if __name__ == '__main__':
    sys.exit(main(pathlib.Path(sys.argv[1])))
