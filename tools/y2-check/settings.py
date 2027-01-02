# SPDX-License-Identifier: GPL-2.0-or-later
"""Exercise actual default writers with host stand-ins and abrupt process exits."""
from pathlib import Path
import subprocess
import tempfile

root = Path(__file__).resolve().parents[2] / "android/src/org/rockbox"
service = (root/"RockboxService.java").read_text()
helper = (root/"Y2Resources.java").read_text()
hook = "if (!tmp.renameTo(dest))"
assert helper.count(hook) == 1
helper = helper.replace(hook, 'if (Boolean.getBoolean("cut")) Runtime.getRuntime().halt(74);\n            '+hook)
methods = service[service.index('    private boolean shouldWriteDefaultConfig'):
                  service.index('    private void logStorageAndDatabaseState')]
version = next(line for line in service.splitlines() if "String Y2_CONFIG_VERSION =" in line)
src = """
package org.rockbox;
import java.io.*;
class SettingsHost {
    static class Environment {
        static File getExternalStorageDirectory() { return new File("."); }
    }
    static class R { static class string { static int rockbox_language_file; } }
    static class Y2Marker { static void write(Object... args) {} }
    String getString(int id) { return "english"; }
    String chooseStartDirectory() { return "/Music/"; }
    public static void main(String[] args) throws Exception {
        SettingsHost h = new SettingsHost();
        File cfg = new File(".rockbox/config.cfg");
        if (args[0].equals("config.cfg")) {
            if (h.shouldWriteDefaultConfig(cfg)) h.writeDefaultConfig(cfg);
        } else h.writeDefaultShortcuts();
    }
""" + version + methods + "}"


def compile_host(work):
    (work/"SettingsHost.java").write_text(src)
    (work/"Y2Resources.java").write_text(helper)
    subprocess.run(["javac","--release","7","-proc:none","-d",".",
                    "SettingsHost.java","Y2Resources.java"],cwd=work,check=True)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        folder = work/".rockbox"
        folder.mkdir()
        compile_host(work)
        for name in ("config.cfg","shortcuts.txt"):
            dest = folder/name
            def run(cut=False, expected=0):
                cmd = ["java","-Dcut="+str(cut).lower(),"org.rockbox.SettingsHost",name]
                assert subprocess.run(cmd,cwd=work).returncode == expected
            run(True,74)
            assert not dest.exists()
            run()
            data = dest.read_bytes()
            assert data.endswith(b"\n") and len(data)>250 and b"version: 27\n" in data
            if name == "config.cfg":
                assert b"database scan paths: " in data and b"tagcache_autoupdate: off" in data
            else:
                assert data.count(b"[shortcut]") == 7
            old = data.replace(b"version: 27",b"version: 26")
            dest.write_bytes(old)
            run(True,74)
            assert dest.read_bytes() == old
            run()
            assert dest.read_bytes() == data
            marker = b"version: 27\n"
            header = data[:data.index(marker)+len(marker)]
            for custom in (data+b"# custom\n", b"# user\nvolume: -60\n",
                           old+b"# owner edit\n", old.replace(b"Music", b"Audio"),
                           data.replace(marker,b"version: 28\n"),
                           data.replace(marker,b"version: 127\n"),
                           b"# user\n"+old, header+b"custom: value\n", data[:-4],
                           b"", old+b"x"*70000):
                dest.write_bytes(custom)
                run(True)
                assert dest.read_bytes() == custom
            for partial in (header.splitlines(True)[0], header[:-2], header):
                dest.write_bytes(partial)
                run(True,74)
                assert dest.read_bytes() == partial
                run()
                assert dest.read_bytes() == data
            print("PASS", name, "fresh, upgrade, 11 preserved variants, 3 partial headers and retries")
