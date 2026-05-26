# SSH Tunnel & File Transfer Launcher

A lightweight Windows desktop utility for saving SSH connection profiles, opening SSH terminals, creating localhost SSH tunnels, launching browser URLs for tunneled services, and moving files with `scp`.

The MVP is built with Python and Tkinter. It stays local, uses your existing OpenSSH setup, and does not store passwords.

## What The App Does

- Saves editable SSH profiles locally
- Opens normal SSH terminal sessions in a new PowerShell window
- Opens one tunnel or all tunnels for a selected profile
- Opens optional browser URLs for tunneled services
- Uploads files, downloads files, and downloads folders with `scp`
- Shows and copies generated SSH/SCP commands
- Tracks app-launched SSH, tunnel, SCP, and test sessions in an Open Sessions tab

## Who It Is For

Developers, homelab users, AI-agent workflows, small servers, Raspberry Pis, Linux laptops, cloud VMs, and other SSH-accessible machines.

## Install And Run

1. Install Python 3.10 or newer for Windows.
2. Make sure Windows OpenSSH is installed by running `ssh -V` in PowerShell.
3. Double-click `launch.vbs` for a no-console launch.

You can also double-click `launch.bat` if you want a visible console for debugging.

You can also start the app from PowerShell:

```powershell
cd ssh-tunnel-launcher
python main.py
```

Tkinter is included with most standard Python installers for Windows.

## Create A Profile

On first run, the app creates `profiles.json` from `profiles.example.json` when the example file is available. You can add, edit, and delete profiles from the UI, so manual JSON editing is optional.

To start from the example manually:

```powershell
copy profiles.example.json profiles.json
notepad profiles.json
```

Each profile contains a name, host, username, SSH port, default local transfer folder, default remote folder, and tunnel definitions.

`profiles.json` is ignored by Git because it may contain private hostnames, IPs, usernames, paths, and ports. Commit only `profiles.example.json`.

## How SSH Tunnels Work

A tunnel maps a local port on your Windows machine to a host and port reachable from the remote SSH machine.

Example:

```powershell
ssh -p 22 -L 8080:127.0.0.1:3000 your_username@192.168.1.100
```

Then a browser on Windows can open `http://127.0.0.1:8080`.

The app can open one selected tunnel or combine all tunnels for a profile into one SSH command.

## Open Sessions

The Open Sessions tab tracks commands launched from inside the app while keeping them in normal PowerShell windows. It does not embed terminals inside Tkinter.

Each tracked session shows:

- Name
- Type: SSH, Tunnel, SCP Upload, SCP Download, SCP Folder Download, or Test
- Profile
- Tunnel, when applicable
- Start time
- Process ID
- Status: Running, Closed, Failed, or Unknown
- Available actions

Running sessions can be managed from the tab:

- Copy Command copies the exact command that was launched.
- Open Browser is enabled only for running sessions with a browser URL.
- Close terminates the tracked PowerShell/SSH process.
- Focus Window is reserved for a later Windows-specific enhancement and is currently disabled.

Closed or failed sessions can be copied or removed from the list.

## How File Transfers Work

The MVP uses `scp`.

Upload a local file to a remote folder:

```powershell
scp -P 22 "C:\Users\YourName\Downloads\file.txt" your_username@192.168.1.100:"/home/your_username/outputs"
```

Download a remote file:

```powershell
scp -P 22 your_username@192.168.1.100:"/home/your_username/outputs/file.txt" "C:\Users\YourName\Downloads\SSH-Transfers"
```

Download a remote folder:

```powershell
scp -P 22 -r your_username@192.168.1.100:"/home/your_username/outputs" "C:\Users\YourName\Downloads\SSH-Transfers"
```

Important: `ssh` uses lowercase `-p` for port. `scp` uses uppercase `-P`.

## Why Passwords Are Not Stored

This app does not ask for, store, log, or manage SSH passwords. Use SSH keys, `ssh-agent`, hardware-backed keys, or normal PowerShell/OpenSSH prompts. Everything stays local and profile data is not uploaded anywhere.

## Set Up SSH Keys

Create a key:

```powershell
ssh-keygen -t ed25519 -C "your_email@example.com"
```

Copy the public key to the remote machine:

```powershell
type $env:USERPROFILE\.ssh\id_ed25519.pub | ssh your_username@192.168.1.100 "mkdir -p ~/.ssh && cat >> ~/.ssh/authorized_keys"
```

Test login:

```powershell
ssh your_username@192.168.1.100
```

## Troubleshooting

**SSH command not found**

Install Windows OpenSSH Client from Windows Settings, or make sure `ssh.exe` is on your `PATH`.

**Permission denied**

Check the username, host, SSH key, remote `authorized_keys`, and remote SSH server settings. Try the generated command directly in PowerShell.

**Port already in use**

Another app is already using the local port. Pick a different local port in the tunnel settings or close the app using it.

**Tunnel opens but browser does not connect**

Confirm the remote service is running and reachable from the SSH machine. For a service on the remote machine itself, `127.0.0.1` is often correct as the remote host.

**Open Sessions says Closed**

The app periodically checks the tracked PowerShell process. If the process exits, the session is marked Closed and can be removed from the list.

**Close does not stop a tunnel**

On Windows, the app attempts to close the tracked PowerShell process tree. If a tunnel remains open, close the PowerShell window manually or stop the process from Task Manager.

**SCP path issues on Windows**

Keep Windows paths quoted. Remote Linux paths should usually use forward slashes, such as `/home/user/outputs/file.txt`.

## Packaging Later

This MVP is intentionally simple. A later release can package it with PyInstaller:

```powershell
pyinstaller --onefile --windowed main.py
```
