# Install Kobra screen on a Kobra S1

Allow **10–15 minutes** for the touchscreen app once Rinkhals is running, the printer is on Wi-Fi, and your computer
has the tools below. Set aside extra time for a first Rinkhals or WSL install, a firmware change, or a slow download.
The printer timings below are estimates pending hardware validation.

> [!IMPORTANT]
> Kobra screen and the update tooling are a **release candidate**. Wait until the printer is idle, the print
> queue is empty, all heater targets are zero, and the hotend and bed are below 50 °C and 45 °C respectively.
> The ACE and MMU must be inactive, including drying, feeding and retracting. Hold new print submissions until
> setup and verification are finished.

## 1. Prepare the printer and computer

- **Printer.** The tested base is an Anycubic Kobra S1 Combo with stock firmware **2.7.2.7**, Rinkhals
  **`20261123_01_test`**, and the stock GoKlipper/Moonraker stack with Rinkhals' bundled Python and LVGL.
  Keep Moonraker enabled. Check the printer model and firmware before using this guide. Other base versions
  and the S1 Max are outside the tested setup. See [Versions and provenance](VERSIONS.md).
- **Network and storage.** Connect the printer to Wi-Fi through its stock screen. Keep your computer on the
  same trusted LAN. Allow at least **150 MiB free on `/useremain`** for the roughly 61 MiB upload and
  extracted first install. Keep a spare FAT32/MBR USB drive handy for recovery.
- **Windows.** Open PowerShell as Administrator and run `wsl --install -d Ubuntu-24.04` if you need WSL.
  Restart Windows if prompted and finish Ubuntu's first launch. In PowerShell, run the following command.
  The rest of this guide uses the resulting Ubuntu shell. Keep the checkout under the Linux home directory.
  See [Microsoft's WSL install guide](https://learn.microsoft.com/en-us/windows/wsl/install).

  ```powershell
  wsl -d Ubuntu-24.04 --cd ~
  ```

- **Ubuntu/Debian, including WSL.** Install the OpenSSH client for either install path. A prebuilt package
  uses the system's `sha256sum`. Building from source also needs Git, Git LFS, Python 3, Bash and GNU tar.

  ```sh
  sudo apt update && sudo apt install openssh-client
  ```

  For a source build, also run `sudo apt install git git-lfs python3`.

- **macOS.** A prebuilt package uses the built-in SSH client and `shasum`. For a source build, install the
  build tools with [Homebrew](https://brew.sh/).

  ```sh
  brew install git git-lfs python coreutils gnu-tar
  export PATH="$(brew --prefix coreutils)/libexec/gnubin:$PATH"
  export COPYFILE_DISABLE=1
  ```

### Install Rinkhals if needed

1. Open the [pinned Rinkhals release](https://github.com/rinkhals-community/Rinkhals/releases/tag/20261123_01_test)
   and download **`installer-ks1.swu`**. Compare its SHA-256 with [Versions and provenance](VERSIONS.md)
   (`sha256sum` on Linux, `shasum -a 256` on macOS, or `Get-FileHash -Algorithm SHA256` in PowerShell).
2. On a FAT32 USB drive with an **MBR** partition table, create `aGVscF9zb3Nf` at the root and copy the
   installer there as `update.swu`. Plug the drive into the idle printer and wait for the installer.
3. In the installer, open **Install & Updates → Manage Rinkhals versions**, show test versions, and select
   **`20261123_01_test`**. Wait for the install and reboot to finish, then remove the drive. You should see
   **Rinkhals** in the stock screen's **Settings**. The installer uses the printer's Internet connection to
   download the selected version. See the [pinned Rinkhals installer instructions](https://github.com/rinkhals-community/Rinkhals/blob/20261123_01_test/docs/docs/about/rinkhals-installer.md).

## 2. Check SSH access (about 2 minutes)

Find the printer's IP in its Wi-Fi settings or your router's device list. Replace `<printer-ip>` below.
Keep using the same terminal so `P` stays set. After Rinkhals starts normally, SSH uses port **22**.
For password prompts, use the printer's root password. The factory default is listed in the
[upstream Kobra S1 notes](https://github.com/rinkhals-community/Rinkhals/blob/20261123_01_test/docs/docs/printers/kobra-s1.md).
Confirm the address belongs to your printer before accepting its SSH host key. Expect a password prompt for
each SSH or SCP connection. If your OpenSSH client already uses
[connection sharing](https://man.openbsd.org/ssh_config#ControlMaster) for this printer, those commands can
reuse the login until the printer reboots.

```sh
P='root@<printer-ip>'
ssh -o ConnectTimeout=5 "$P" \
  'cat /useremain/dev/version /useremain/rinkhals/.current/.version; python -V; df -k /useremain'
```

Check for **2.7.2.7**, **20261123_01_test**, **Python 3.11**, and about **153,600 KiB** or more in the
`Available` column. If the stock firmware differs, check the downgrade guidance in the
[Rinkhals installer’s Manage system versions instructions](https://github.com/rinkhals-community/Rinkhals/blob/20261123_01_test/docs/docs/about/rinkhals-installer.md#manage-system-versions).
Only select **2.7.2.7** if it is supported for your printer and its components. If Rinkhals differs, install
the tested version in [step 1](#install-rinkhals-if-needed). Continue when the version checks match.

## 3. Download and prepare the first-install archive (about 3 minutes)

### Option: download a prebuilt package

Available once the maintainers publish a release with packages. On the [Releases page](https://github.com/Maximus-Regent/kobra-s1-touchscreen/releases),
open the release for your firmware and Rinkhals versions, record its tag, and download
**`kobra-ui-first-install.tar`** and **`kobra-ui-first-install.tar.sha256`** to the same directory.
If the release assets are unavailable, [build from a Git checkout](#build-from-a-git-checkout).

On Windows, open `/mnt/c/Users/<your-Windows-user>/Downloads` in WSL to reach your browser downloads.
Verify the archive from the download directory on Linux or WSL.

```sh
sha256sum -c kobra-ui-first-install.tar.sha256
```

On macOS, run `shasum -a 256 -c kobra-ui-first-install.tar.sha256`. Continue to
[step 4](#4-copy-and-enable-the-app-about-3-minutes) from the same directory only after the check prints
`kobra-ui-first-install.tar: OK`. If the check fails, download both files again from the same release.
The checksum detects download corruption. Verify the authenticity of the release separately.

### Build from a Git checkout

The clone below installs the current `main` branch. A public checkout needs no GitHub sign-in. If the
repository is private, [authenticate first](#if-the-repository-is-private). Use the same terminal for each block.

```sh
git lfs install &&
GIT_LFS_SKIP_SMUDGE=1 git clone --depth 1 --branch main https://github.com/Maximus-Regent/kobra-s1-touchscreen.git &&
cd kobra-s1-touchscreen
```

**Optional release tag.** If the maintainers publish an approved release tag, replace both instances
of `vX.Y.Z` with that tag and run this before pulling LFS files.

```sh
git fetch --depth 1 origin tag vX.Y.Z &&
GIT_LFS_SKIP_SMUDGE=1 git checkout vX.Y.Z
```

Record the printed commit SHA so you know which revision you installed. The LFS pull includes the app assets
and documentation images checked by `scripts/verify.sh`.

```sh
git rev-parse HEAD &&
git lfs pull --include='app/**,docs/media/**' --exclude='' &&
bash scripts/verify.sh &&
commit_time=$(git log -1 --format=%ct) &&
LC_ALL=C "$(command -v gtar || command -v tar)" --format=ustar --owner=0 --group=0 --numeric-owner \
  --sort=name --mtime="@$commit_time" --mode='u=rwX,go=rX' -cf kobra-ui-first-install.tar -C app .
```

You should see successful app manifest, native binary, Python compile and image checks followed by a
`kobra-ui-first-install.tar` file in the checkout. The first install uses the checked-in Python sources and
ARM binaries. The printer runs them with its bundled Rinkhals runtime. See [Updating](#updating) for the
separate update package.

### If the repository is private

You need access from the maintainer before GitHub will let you clone or fetch LFS files. Install GitHub CLI
in the shell you use to clone.

- **Windows with WSL or Ubuntu:** `sudo apt update && sudo apt install gh` in Ubuntu.
- **macOS:** `brew install gh` in Terminal.
- **Native Windows Git:** `winget install --id GitHub.cli -e` in PowerShell. If following the WSL path
  above, install and sign in from Ubuntu instead.

Choose HTTPS during login, then configure Git and Git LFS to use those credentials.

```sh
gh auth login --hostname github.com && gh auth setup-git
```

## 4. Copy and enable the app (about 3 minutes)

This is the manual Rinkhals install for a printer that has never had Kobra screen. It stages and checks the
copy before moving it into the app directory. If Kobra screen is already installed, use
[Updating](#updating). The reboot in the next step applies the enable flag.

**Upload from your computer.** Both commands should exit successfully. The first creates a unique directory
on flash, and the second uses legacy SCP because the printer may lack an SFTP subsystem.

```sh
incoming=$(ssh "$P" 'mkdir -p /useremain/tmp/kobra-deploy &&
  mktemp -d /useremain/tmp/kobra-deploy/first-install.XXXXXX') &&
scp -O kobra-ui-first-install.tar "$P:$incoming/"
```

**Check and enable from your computer.** With the printer still idle, paste this whole block into the same
terminal. It runs on the printer. It refuses to replace an existing app and runs the app's read-only idle,
heater, ACE/MMU and memory check before enabling it.

```sh
ssh "$P" "sh -s -- '$incoming'" <<'INSTALL'
set -e
incoming=$1
apps=/useremain/home/rinkhals/apps
target=$apps/90-kobra-ui
if [ -e "$target" ] || [ -L "$target" ]; then
    echo "Kobra screen is already installed. Use the update procedure." >&2
    exit 1
fi
mkdir "$incoming/90-kobra-ui"
cd "$incoming/90-kobra-ui"
tar -xf "$incoming/kobra-ui-first-install.tar"
# The archive sidecar covers bundled bytecode. This manifest covers tracked app files.
sha256sum -c SHA256SUMS >/dev/null || { echo "App checksum failed. Upload a verified archive." >&2; exit 1; }
python -I -B reboot_guard.py panel-check
chmod 755 ./*.sh boot-player hero_tint_worker
mkdir -p "$apps"
mv "$incoming/90-kobra-ui" "$apps/"
. /useremain/rinkhals/.current/tools.sh
enable_app 90-kobra-ui
test "$(is_app_enabled 90-kobra-ui)" = 1
sync
echo "Kobra screen is enabled for the next boot."
INSTALL
```

You should see the idle check result and **Kobra screen is enabled for the next boot.** If a command fails,
see [Troubleshooting](#troubleshooting) before restarting.

## 5. Restart and verify (budget up to 4 minutes)

With the printer idle and no new jobs submitted, run this from your computer. It checks the queue, heaters
and ACE/MMU again before rebooting. If the guard refuses, resolve its reported reason and retry. The SSH
connection may close as the printer restarts.

```sh
ssh "$P" 'cd /useremain/home/rinkhals/apps/90-kobra-ui &&
  sync && python -I -B reboot_guard.py panel-check && reboot'
```

The stock screen may appear briefly while Wi-Fi starts. Kobra screen then shows the printer artwork with **Connecting to Wi-Fi** or a
startup message. Once connected and ready, it switches to the custom **Home**. A warm update may skip the boot
artwork. Wi-Fi association and printer startup govern how long the handoff takes.

| Cold startup example | Home after startup |
| --- | --- |
| <img src="media/screens/boot-wifi.png" alt="Custom boot screen with printer artwork and Wi-Fi status" width="350"> | <img src="media/screens/home.png" alt="Custom Home with the printer model and navigation rail" width="350"> |

On Home, check the live status and temperatures, then tap **Settings** and **Home** to check touch.
Once SSH is back, run these checks on your computer.

```sh
ssh "$P" 'cat /tmp/kobra-ui-app.pid; tail -60 /tmp/kobra-ui.out; tail -60 /tmp/kobra-ui.log'
```

Look for `Wi-Fi gate passed` or `Wi-Fi already associated without stock UI`, a KMS startup message,
`home rendered` (or `first LVGL frame rendered: home`), and `touch grabbed pid=…` for the PID shown.
If the screen is still waiting after a few minutes, check the logs. See [Troubleshooting](#troubleshooting).

**Laptop timings.** A fresh Ubuntu 24.04 WSL checkout on ext4, entered from PowerShell on Windows 11, took
1.26 s to clone, 8.01 s to pull app and documentation LFS files, 0.76 s to verify, and 0.03 s to archive.
WSL, the command-line tools and GitHub access were set up before timing. Copy to the printer, first boot and
stock recovery are **pending hardware validation**. macOS was reviewed for compatibility.
The optional update build took 21.2 s in a fresh WSL checkout, including the uv download, Python 3.11 and
CFFI setup, LVGL build, package checks and sidecar verification. Clang and curl were already installed.

## Updating

Keep the current app enabled and running. The transactional updater checks for it and needs space to back it up.
Use a trusted release's **`kobra-ui-<stamp>.tar`** and matching **`.tar.sha256`**, plus the `deploy/` scripts
from that same Git tag. Pass the downloaded sidecar to `sha256sum -c` (Linux or WSL) or
`shasum -a 256 -c` (macOS) from the download directory and wait for `OK` before uploading.
If the release has no update package, build one using
[Build an update package](#build-an-update-package). The first-install archive uses a different format.

Use [Deploy and rollback](DEPLOY.md#2-deploy) for the exact upload, deploy and status commands. It stages
under `/useremain/tmp/kobra-deploy/`, backs up the current app, swaps the app directory and starts a **warm**
trial. The printer needs free flash equal to three times the update tar size plus the current app backup
**after the upload**. A 61 MiB update and a similarly sized app need about 245 MiB free after upload.

Wait for **Deploy complete. Active build …** and **`{"status": "ok"}`**. The health trial observes at least
20 seconds of stable Home, touch and KMS, with median available memory above 60 MiB. A failed trial can report
**Automatic rollback verified** with a failed result. Read the run log before retrying. Keep the verified
backups and confirm one normal cold boot before printing.

## Return to the stock screen

- **For one boot.** From the idle custom screen, hold **Settings → Stock screen**. Expect the printer to restart into the Anycubic screen when the idle checks pass.
  The following normal reboot brings back Kobra screen.
- **Keep the stock screen.** From your computer, use SSH when the printer is in standby. This works from the
  custom screen and when the display is blank but SSH still works. The command disables **Kobra screen**,
  verifies that it is disabled and rechecks idle before rebooting into the Anycubic screen.

  ```sh
  ssh "$P" 'cd /useremain/home/rinkhals/apps/90-kobra-ui &&
    python -I -B reboot_guard.py check &&
    . /useremain/rinkhals/.current/tools.sh &&
    disable_app 90-kobra-ui && test "$(is_app_enabled 90-kobra-ui)" = 0 &&
    sync && python -I -B reboot_guard.py check && reboot'
  ```

- **If SSH is down.** At the root of a FAT32/MBR USB drive, create an empty file named `.disable-rinkhals`
  with no extension. Boot the idle printer with the drive inserted to bypass Rinkhals. Check the Wi-Fi
  settings on the stock screen, then remove the drive before booting back into Rinkhals. See
  [Rinkhals recovery](https://github.com/rinkhals-community/Rinkhals/blob/20261123_01_test/docs/docs/about/installation-and-firmware-updates.md#how-to-uninstall-rinkhals).
- **Return to a previous Kobra screen build after an update.** Use
  [transactional rollback](DEPLOY.md#3-roll-back) while idle. Wait for **Rollback complete. Active build …**
  and **`{"status": "ok"}`**. This restores a verified custom app backup. To stay on the Anycubic screen,
  disable the app as described above.

### Uninstall the app

First disable Kobra screen and restart. Confirm you are looking at the Anycubic screen and the printer is
idle. To remove Kobra screen from the Apps list, move its disabled directory and any verified update backups
outside the apps directory. Keep the printed archive path if you might want those files later.

```sh
ssh "$P" 'sh -s' <<'UNINSTALL'
set -e
rinkhals_home=/useremain/home/rinkhals
cd "$rinkhals_home/apps/90-kobra-ui"
python -I -B reboot_guard.py check
. /useremain/rinkhals/.current/tools.sh
if [ "$(is_app_enabled 90-kobra-ui)" != 0 ] || [ -e /tmp/kobra-ui-app.pid ]; then
    echo "Disable Kobra screen and boot into stock first." >&2
    exit 1
fi
archive=$(mktemp -d /useremain/tmp/kobra-screen-uninstall.XXXXXX)
cd "$rinkhals_home"
mv apps/90-kobra-ui "$archive/"
if [ -d .kobra-ui-backups ]; then mv .kobra-ui-backups "$archive/"; fi
sync
printf 'Archived Kobra screen at %s\n' "$archive"
UNINSTALL
```

## Troubleshooting

| Symptom | Likely cause | Fix |
| --- | --- | --- |
| SSH times out or refuses the connection | Wrong IP, isolated Wi-Fi, or Rinkhals hasn't started | Check the printer's current IP and network, and confirm the Rinkhals menu opens. Use port 22 after normal boot. |
| SSH says permission denied | The printer rejected the credential | Check the upstream Kobra S1 password source or the password you set. |
| SSH warns that the host key changed | Reflash, a different device at the same IP, or an unexpected identity change | Confirm the printer and the reason for the new key. After verifying the change, run `ssh-keygen -R <printer-ip>` and reconnect. |
| Git clone reports “Repository not found” or LFS returns 401/403 | Missing repository access or Git credentials | Get access to the private repo, run `gh auth login` and `gh auth setup-git`, then retry the clone or the LFS pull. |
| The Rinkhals installer shows a red bar or beeps three times | Rinkhals installation failed | Read `aGVscF9zb3Nf/install.log` on the USB drive, check the KS1 asset and the firmware version, then follow the pinned installer instructions before continuing. |
| Checkout has small text files in place of renders, or verify reports hash errors | Git LFS assets are missing or line endings were converted | In a fresh clone, run the exact LFS pull in step 3. On Windows use WSL's Linux home. |
| SCP reports a missing SFTP subsystem | OpenSSH selected SFTP | Use `scp -O` as shown in step 4. |
| Extract or deploy reports insufficient space | The upload, stage or upgrade backup will not fit | Check `df -k /useremain`. Remove only your old uploads or data you can restore. Keep verified backups. |
| Idle or memory check refuses setup | Queue, heater, ACE/MMU or Klipper state is active or unknown, or available memory is low | Wait for idle and cooling, finish any ACE work, and close extra browser tabs or clients connected to the printer. Keep Moonraker enabled. Read the reported reason and retry once the checks can pass. |
| Says the app is already installed | The app folder exists, including after a previous attempt | If it is already enabled, continue to step 5. If it is disabled, check Apps and enable it only after confirming the copy is intact and the printer is idle. For a running older build, follow Updating. |
| Stock screen stays up after restart | App disabled, one-time stock flag just consumed, or Wi-Fi gate still waiting | Check the app's enabled status and both logs. Set up Wi-Fi in stock, then try one idle restart. |
| Home appears but touch does not respond | The display is asleep or the app never grabbed the touchscreen | Tap once to wake, then check for `touch grabbed pid=…` for the current app PID. If touch still fails, save both logs and use the SSH stock-screen procedure. |
| Blank or frozen screen, or repeated restarts | Startup, KMS or asset failure | Save both logs and return to stock. After an update, try the verified rollback. |
| Offline persists on Home | Moonraker or Klipper is unavailable | Confirm Moonraker is enabled in Rinkhals and Klipper is ready. Let the reconnect backoff run. |
| Packaging reports `No module named 'lvgl'` or `_cffi_backend` | Missing host LVGL binding or CFFI | Use the binding parent directory and the CPython 3.11 environment in the build instructions below. |

## FAQ

**Can I use GitHub's source ZIP?** Use the Git LFS clone or an attached first-install archive. The clone
fetches the runtime graphics and fonts as actual binary files.

**Do I have to compile LVGL or install Python 3.11 on my computer?** For a first install, the clone route
uses any working Python 3 for the host checks. CPython 3.11 with CFFI and a native host LVGL binding is needed
only when building a transactional update archive. The app always uses the printer's own Python 3.11.

**Are the app and Rinkhals the same install?** Rinkhals is the firmware layer. This guide adds an app to it.
Disabling Kobra screen brings back the Anycubic display and keeps Rinkhals available.

**Can I clear the upload after setup?** After verification, you may remove your first-install upload and its
now-empty staging directory. Keep update trial logs until verified and keep `/useremain/home/rinkhals/.kobra-ui-backups/`
for rollback.

## Build an update package

Run these commands from the verified checkout in Bash on **x86-64 Ubuntu 24.04**, including WSL. They use
[uv’s standalone installer](https://docs.astral.sh/uv/getting-started/installation/#standalone-installer)
to put CPython 3.11 and CFFI in a temporary build directory.

```bash
sudo apt update && sudo apt install clang-18 curl
```

```bash
update_work=$(mktemp -d)
curl -fsSL https://astral.sh/uv/install.sh -o "$update_work/install-uv.sh" &&
UV_UNMANAGED_INSTALL="$update_work/uv" sh "$update_work/install-uv.sh" &&
export UV_PYTHON_INSTALL_DIR="$update_work/python" UV_CACHE_DIR="$update_work/cache" &&
"$update_work/uv/uv" python install 3.11.18 --no-bin &&
"$update_work/uv/uv" venv --python 3.11.18 --managed-python "$update_work/venv" &&
export KOBRA_PYTHON311="$update_work/venv/bin/python" &&
"$update_work/uv/uv" pip install --python "$KOBRA_PYTHON311" cffi==2.0.0 pycparser==2.23 &&
"$KOBRA_PYTHON311" -c 'import ssl, cffi, sys; assert sys.version_info[:2] == (3, 11)'
```

The smoke import needs **a host-native copy of the Rinkhals binding**, consisting of `lvgl/__init__.py`
and a same-architecture shared library beside it. The unusual `lvgl-arm-linux-uclibc.so` filename is what
the binding looks for. Build the library from the pinned sources below. These commands use a fresh
temporary directory and fetch public sources. The workflow runs the same build script.

```bash
host=$(mktemp -d) &&
bash scripts/build-host-lvgl.sh "$host/binding"
```

From the verified repo root with `KOBRA_PYTHON311` and `host` set, package the app.

```sh
bash scripts/verify.sh &&
sh deploy/build-package.sh app --host-path "$host/binding" --output-dir dist
```

The builder verifies the ARM binaries, compiles printer-compatible bytecode and imports all modules from
the exact extracted payload. It prints the paths to the update tar and its checksum under `dist/`.
The host binding is used for those checks and stays on your computer. The build above disables vector
graphics, ThorVG and Lottie for the smoke import on the host.

### Maintainer release recipe

The **Build release packages** workflow uploads both tar files and their SHA-256 sidecars under the run's
Artifacts. Run it manually from Actions or build from a pushed `v*` tag. Changes to packaging tooling in
pull requests also run the build and artifact upload. Artifacts are retained for 7 days on pull requests
and 30 days on manual and tag runs.

To reproduce a workflow build locally, check out the commit used by its checkout step, fetch the LFS
assets from step 3, and use the CPython and host LVGL setup above. Choose a fresh output directory and run:

```sh
bash deploy/build-release.sh "$host/binding" dist &&
(cd dist && sha256sum -c ./*.tar.sha256)
```

The release build uses the commit time for both archives and the update package's bytecode. Download and
unzip both workflow artifacts, then run their sidecars against the local tar files to compare the builds.

For tag pushes, maintainers can set the repository Actions variable `RELEASE_DRAFTS_ENABLED` to `true` to
create a draft release titled with the tag, using GitHub-generated notes and both tars and sidecars.
Review the assets and validate first install, cold boot, update rollback and stock recovery on the
printer before publishing. Add the tested firmware and Rinkhals versions to the release notes.
The tag supplies the matching `deploy/` scripts.
