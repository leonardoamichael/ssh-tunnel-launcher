from __future__ import annotations

import os
import socket
import subprocess
import webbrowser
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from tkinter import BOTH, END, LEFT, RIGHT, X, Listbox, StringVar, Text, Tk, Toplevel, filedialog, messagebox, simpledialog
from tkinter import ttk

import file_transfer
from profile_manager import DEFAULT_PROFILE, DEFAULT_TUNNEL, load_profiles, normalize_profile, normalize_tunnel, save_profiles, validate_profile
from ssh_command_builder import build_all_tunnels_command, build_ssh_command, build_test_command, build_tunnel_command, powershell_command_args


@dataclass
class SessionRecord:
    id: int
    name: str
    profile_name: str
    tunnel_name: str
    session_type: str
    command: str
    start_time: datetime
    process: subprocess.Popen | None = None
    status: str = "Unknown"
    browser_url: str = ""

    @property
    def pid(self) -> str:
        if self.process:
            return str(self.process.pid)
        return ""


class LauncherApp:
    def __init__(self, root: Tk) -> None:
        self.root = root
        self.root.title("SSH Tunnel & File Transfer Launcher")
        self.root.geometry("1100x760")
        self.profiles: list[dict] = []
        self.selected_profile_index: int | None = None
        self.selected_tunnel_index: int | None = None
        self.sessions: list[SessionRecord] = []
        self.next_session_id = 1
        self.local_folder = StringVar(value="")
        self.remote_folder = StringVar(value="")
        self._build_ui()
        self._load_profiles()
        self._schedule_session_refresh()

    def _build_ui(self) -> None:
        outer = ttk.Frame(self.root, padding=12)
        outer.pack(fill=BOTH, expand=True)
        ttk.Label(outer, text="SSH Tunnel & File Transfer Launcher", font=("Segoe UI", 16, "bold")).pack(anchor="w")
        self.notebook = ttk.Notebook(outer)
        self.notebook.pack(fill=BOTH, expand=True, pady=(12, 0))
        launcher_tab = ttk.Frame(self.notebook)
        self.sessions_tab = ttk.Frame(self.notebook)
        self.notebook.add(launcher_tab, text="Launcher")
        self.notebook.add(self.sessions_tab, text="Open Sessions")
        main = ttk.Frame(launcher_tab)
        main.pack(fill=BOTH, expand=True)
        left = ttk.Frame(main, width=270)
        left.pack(side=LEFT, fill="y", padx=(0, 12))
        ttk.Label(left, text="Profiles").pack(anchor="w")
        self.profile_list = Listbox(left, height=18, exportselection=False)
        self.profile_list.pack(fill=BOTH, expand=True, pady=4)
        self.profile_list.bind("<<ListboxSelect>>", self._on_profile_select)
        for label, command in [("Add Profile", self._add_profile), ("Edit Profile", self._edit_profile), ("Delete Profile", self._delete_profile)]:
            ttk.Button(left, text=label, command=command).pack(fill=X, pady=2)
        right_panel = ttk.Frame(main)
        right_panel.pack(side=RIGHT, fill=BOTH, expand=True)
        details = ttk.LabelFrame(right_panel, text="Selected Profile", padding=10)
        details.pack(fill=X)
        self.profile_detail = ttk.Label(details, text="No profile selected.")
        self.profile_detail.pack(anchor="w")
        tunnel_frame = ttk.LabelFrame(right_panel, text="Tunnels", padding=10)
        tunnel_frame.pack(fill=BOTH, expand=True, pady=10)
        self.tunnel_list = Listbox(tunnel_frame, height=8, exportselection=False)
        self.tunnel_list.pack(fill=BOTH, expand=True)
        self.tunnel_list.bind("<<ListboxSelect>>", self._on_tunnel_select)
        actions = ttk.LabelFrame(right_panel, text="Actions", padding=10)
        actions.pack(fill=X)
        for label, command in [("Open SSH Terminal", self._open_ssh_terminal), ("Test SSH Connection", self._test_ssh_connection), ("Open Selected Tunnel", self._open_selected_tunnel), ("Open All Tunnels", self._open_all_tunnels), ("Open Browser URL", self._open_browser_url), ("Copy SSH Command", self._copy_ssh_command), ("Copy Tunnel Command", self._copy_tunnel_command)]:
            ttk.Button(actions, text=label, command=command).pack(side=LEFT, padx=3, pady=3)
        transfer = ttk.LabelFrame(right_panel, text="File Transfer", padding=10)
        transfer.pack(fill=X, pady=10)
        self._labeled_entry(transfer, "Local Folder:", self.local_folder).pack(fill=X, pady=2)
        self._labeled_entry(transfer, "Remote Folder:", self.remote_folder).pack(fill=X, pady=2)
        transfer_buttons = ttk.Frame(transfer)
        transfer_buttons.pack(fill=X, pady=(6, 0))
        for label, command in [("Upload File to Remote", self._upload_file), ("Download File from Remote", self._download_file), ("Download Folder from Remote", self._download_folder), ("Copy Upload Command", self._copy_upload_command), ("Copy Download Command", self._copy_download_command), ("Create Local Folder", self._create_local_folder), ("Open Local Folder", self._open_local_folder)]:
            ttk.Button(transfer_buttons, text=label, command=command).pack(side=LEFT, padx=3, pady=3)
        preview = ttk.LabelFrame(right_panel, text="Command Preview", padding=10)
        preview.pack(fill=BOTH, expand=True)
        self.preview_box = Text(preview, height=5, wrap="word")
        self.preview_box.pack(fill=BOTH, expand=True)
        self.preview_box.configure(state="disabled")
        self.empty_state = ttk.Label(outer, text="", foreground="#666")
        self.empty_state.pack(anchor="w", pady=(8, 0))
        self._build_sessions_tab()

    def _build_sessions_tab(self) -> None:
        outer = ttk.Frame(self.sessions_tab, padding=10)
        outer.pack(fill=BOTH, expand=True)
        columns = ("name", "type", "profile", "tunnel", "started", "pid", "status", "actions")
        self.sessions_tree = ttk.Treeview(outer, columns=columns, show="headings", selectmode="browse")
        headings = {
            "name": "Name",
            "type": "Type",
            "profile": "Profile",
            "tunnel": "Tunnel",
            "started": "Started",
            "pid": "PID",
            "status": "Status",
            "actions": "Actions",
        }
        widths = {
            "name": 220,
            "type": 130,
            "profile": 160,
            "tunnel": 140,
            "started": 145,
            "pid": 80,
            "status": 90,
            "actions": 180,
        }
        for column in columns:
            self.sessions_tree.heading(column, text=headings[column])
            self.sessions_tree.column(column, width=widths[column], anchor="w")
        self.sessions_tree.pack(fill=BOTH, expand=True)
        self.sessions_tree.bind("<<TreeviewSelect>>", self._on_session_select)
        actions = ttk.Frame(outer)
        actions.pack(fill=X, pady=(8, 0))
        self.focus_session_button = ttk.Button(actions, text="Focus Window", command=self._focus_selected_session, state="disabled")
        self.open_browser_button = ttk.Button(actions, text="Open Browser", command=self._open_selected_session_browser)
        self.copy_session_button = ttk.Button(actions, text="Copy Command", command=self._copy_selected_session_command)
        self.close_session_button = ttk.Button(actions, text="Close", command=self._close_selected_session)
        self.remove_session_button = ttk.Button(actions, text="Remove From List", command=self._remove_selected_session)
        for button in [self.focus_session_button, self.open_browser_button, self.copy_session_button, self.close_session_button, self.remove_session_button]:
            button.pack(side=LEFT, padx=3)
        ttk.Label(outer, text="Focus Window is reserved for a later Windows-specific pass.", foreground="#666").pack(anchor="w", pady=(8, 0))
        self._refresh_sessions_view()

    def _labeled_entry(self, parent: ttk.Frame, label: str, variable: StringVar) -> ttk.Frame:
        frame = ttk.Frame(parent)
        ttk.Label(frame, text=label, width=16).pack(side=LEFT)
        ttk.Entry(frame, textvariable=variable).pack(side=LEFT, fill=X, expand=True)
        return frame

    def _load_profiles(self) -> None:
        result = load_profiles()
        self.profiles = result.profiles
        if result.warning:
            messagebox.showerror("Profiles reset", result.warning)
        self._refresh_profiles()

    def _refresh_profiles(self) -> None:
        self.profile_list.delete(0, END)
        for profile in self.profiles:
            self.profile_list.insert(END, profile.get("name", "Unnamed Profile"))
        if self.profiles:
            self.empty_state.configure(text="")
            index = min(self.selected_profile_index or 0, len(self.profiles) - 1)
            self.profile_list.selection_set(index)
            self._select_profile(index)
        else:
            self.selected_profile_index = None
            self.empty_state.configure(text="No profiles yet. Add one to get started, or edit profiles.json if you prefer.")
            self._show_selected_profile()

    def _on_profile_select(self, _event: object) -> None:
        selection = self.profile_list.curselection()
        if selection:
            self._select_profile(selection[0])

    def _select_profile(self, index: int) -> None:
        self.selected_profile_index = index
        profile = self._current_profile()
        if profile:
            self.local_folder.set(profile.get("defaultLocalFolder", ""))
            self.remote_folder.set(profile.get("defaultRemoteFolder", ""))
            self.selected_tunnel_index = None
            self._show_selected_profile()
            self._set_preview(build_ssh_command(profile))

    def _show_selected_profile(self) -> None:
        profile = self._current_profile()
        self.tunnel_list.delete(0, END)
        if not profile:
            self.profile_detail.configure(text="No profile selected.")
            self._set_preview("")
            return
        self.profile_detail.configure(text=f"Name: {profile.get('name', '')}\nHost: {profile.get('host', '')}\nUsername: {profile.get('username', '')}\nSSH Port: {profile.get('sshPort', 22)}")
        for tunnel in profile.get("tunnels", []):
            self.tunnel_list.insert(END, f"{tunnel.get('label', 'Tunnel')}  {tunnel.get('localPort')} -> {tunnel.get('remoteHost')}:{tunnel.get('remotePort')}")
        if profile.get("tunnels"):
            self.tunnel_list.selection_set(0)
            self.selected_tunnel_index = 0

    def _on_tunnel_select(self, _event: object) -> None:
        selection = self.tunnel_list.curselection()
        if selection:
            self.selected_tunnel_index = selection[0]
            profile = self._current_profile()
            tunnel = self._current_tunnel()
            if profile and tunnel:
                self._set_preview(build_tunnel_command(profile, tunnel))

    def _current_profile(self) -> dict | None:
        if self.selected_profile_index is None or self.selected_profile_index >= len(self.profiles):
            return None
        return self.profiles[self.selected_profile_index]

    def _current_tunnel(self) -> dict | None:
        profile = self._current_profile()
        if not profile or self.selected_tunnel_index is None:
            return None
        tunnels = profile.get("tunnels", [])
        if self.selected_tunnel_index >= len(tunnels):
            return None
        return tunnels[self.selected_tunnel_index]

    def _add_profile(self) -> None:
        editor = ProfileEditor(self.root, normalize_profile(DEFAULT_PROFILE.copy()), "Add Profile")
        self.root.wait_window(editor.window)
        if editor.result:
            self.profiles.append(editor.result)
            save_profiles(self.profiles)
            self.selected_profile_index = len(self.profiles) - 1
            self._refresh_profiles()

    def _edit_profile(self) -> None:
        profile = self._require_profile()
        if profile:
            editor = ProfileEditor(self.root, normalize_profile(profile.copy()), "Edit Profile")
            self.root.wait_window(editor.window)
            if editor.result:
                self.profiles[self.selected_profile_index] = editor.result
                save_profiles(self.profiles)
                self._refresh_profiles()

    def _delete_profile(self) -> None:
        profile = self._require_profile()
        if profile and messagebox.askyesno("Delete profile", f"Delete profile '{profile.get('name')}'?"):
            del self.profiles[self.selected_profile_index]
            self.selected_profile_index = 0 if self.profiles else None
            save_profiles(self.profiles)
            self._refresh_profiles()

    def _require_profile(self) -> dict | None:
        profile = self._current_profile()
        if not profile:
            messagebox.showinfo("No profile selected", "Select or add a profile first.")
        return profile

    def _require_tunnel(self) -> dict | None:
        tunnel = self._current_tunnel()
        if not tunnel:
            messagebox.showinfo("No tunnel selected", "Select a tunnel first.")
        return tunnel

    def _open_ssh_terminal(self) -> None:
        profile = self._require_profile()
        if profile:
            self._launch(build_ssh_command(profile), "SSH", profile=profile, name=f"SSH - {profile.get('name', 'Profile')}")

    def _test_ssh_connection(self) -> None:
        profile = self._require_profile()
        if profile:
            self._launch(build_test_command(profile), "Test", profile=profile, name=f"Test - {profile.get('name', 'Profile')}")

    def _open_selected_tunnel(self) -> None:
        profile = self._require_profile()
        tunnel = self._require_tunnel()
        if profile and tunnel:
            if self._port_in_use(int(tunnel.get("localPort"))):
                messagebox.showerror("Port in use", f"Local port {tunnel.get('localPort')} is already in use.")
                return
            label = tunnel.get("label", "Tunnel")
            self._launch(
                build_tunnel_command(profile, tunnel),
                "Tunnel",
                profile=profile,
                tunnel=tunnel,
                name=f"{label} - {profile.get('name', 'Profile')}",
                browser_url=tunnel.get("browserUrl", "").strip(),
            )

    def _open_all_tunnels(self) -> None:
        profile = self._require_profile()
        if not profile:
            return
        if not profile.get("tunnels"):
            messagebox.showinfo("No tunnels", "This profile does not have any tunnels.")
            return
        busy = [str(t.get("localPort")) for t in profile.get("tunnels", []) if self._port_in_use(int(t.get("localPort")))]
        if busy:
            messagebox.showerror("Port in use", "These local ports are already in use: " + ", ".join(busy))
            return
        self._launch(build_all_tunnels_command(profile), "Tunnel", profile=profile, name=f"All Tunnels - {profile.get('name', 'Profile')}")

    def _open_browser_url(self) -> None:
        tunnel = self._require_tunnel()
        if tunnel:
            url = tunnel.get("browserUrl", "").strip()
            if url:
                webbrowser.open(url)
            else:
                messagebox.showinfo("No browser URL", "This tunnel does not have a browser URL.")

    def _copy_ssh_command(self) -> None:
        profile = self._require_profile()
        if profile:
            self._copy(build_ssh_command(profile))

    def _copy_tunnel_command(self) -> None:
        profile = self._require_profile()
        tunnel = self._require_tunnel()
        if profile and tunnel:
            self._copy(build_tunnel_command(profile, tunnel))

    def _upload_file(self) -> None:
        profile = self._require_profile()
        if profile:
            local_file = filedialog.askopenfilename(title="Choose file to upload")
            if local_file:
                self._run_transfer(lambda: file_transfer.upload_command(profile, local_file, self.remote_folder.get()), "Upload error", "SCP Upload", profile)

    def _download_file(self) -> None:
        profile = self._require_profile()
        if profile:
            remote_path = simpledialog.askstring("Download file", "Remote file path:", initialvalue=self.remote_folder.get())
            if remote_path:
                self._run_transfer(lambda: file_transfer.download_file_command(profile, remote_path, self.local_folder.get()), "Download error", "SCP Download", profile)

    def _download_folder(self) -> None:
        profile = self._require_profile()
        if profile:
            remote_path = simpledialog.askstring("Download folder", "Remote folder path:", initialvalue=self.remote_folder.get())
            if remote_path:
                self._run_transfer(lambda: file_transfer.download_folder_command(profile, remote_path, self.local_folder.get()), "Download error", "SCP Folder Download", profile)

    def _copy_upload_command(self) -> None:
        profile = self._require_profile()
        if profile:
            local_file = filedialog.askopenfilename(title="Choose file for upload command")
            if local_file:
                self._copy_transfer(lambda: file_transfer.upload_command(profile, local_file, self.remote_folder.get()), "Upload command error")

    def _copy_download_command(self) -> None:
        profile = self._require_profile()
        if profile:
            remote_path = simpledialog.askstring("Copy download command", "Remote file path:", initialvalue=self.remote_folder.get())
            if remote_path:
                self._copy_transfer(lambda: file_transfer.download_file_command(profile, remote_path, self.local_folder.get()), "Download command error")

    def _run_transfer(self, builder, title: str, session_type: str, profile: dict) -> None:
        try:
            self._launch(builder(), session_type, profile=profile, name=f"{session_type} - {profile.get('name', 'Profile')}")
        except ValueError as exc:
            messagebox.showerror(title, str(exc))

    def _copy_transfer(self, builder, title: str) -> None:
        try:
            self._copy(builder())
        except ValueError as exc:
            messagebox.showerror(title, str(exc))

    def _create_local_folder(self) -> None:
        folder = self.local_folder.get().strip()
        if not folder:
            messagebox.showerror("Local folder", "Local folder cannot be blank.")
            return
        Path(folder).mkdir(parents=True, exist_ok=True)
        messagebox.showinfo("Local folder", f"Folder is ready:\n{folder}")

    def _open_local_folder(self) -> None:
        folder = self.local_folder.get().strip()
        if not folder:
            messagebox.showerror("Local folder", "Local folder cannot be blank.")
            return
        Path(folder).mkdir(parents=True, exist_ok=True)
        if os.name == "nt":
            os.startfile(folder)
        else:
            subprocess.Popen(["xdg-open", folder])

    def _launch(self, command: str, session_type: str, profile: dict | None = None, tunnel: dict | None = None, name: str | None = None, browser_url: str = "") -> None:
        self._set_preview(command)
        session = self._create_session_record(command, session_type, profile, tunnel, name, browser_url)
        try:
            creationflags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0) if os.name == "nt" else 0
            session.process = subprocess.Popen(powershell_command_args(command), creationflags=creationflags)
            session.status = "Running"
        except FileNotFoundError:
            session.status = "Failed"
            messagebox.showerror("PowerShell not found", "PowerShell was not found. Run this app on Windows with PowerShell installed.")
        except Exception as exc:
            session.status = "Failed"
            messagebox.showerror("Launch failed", str(exc))
        self._refresh_sessions_view()

    def _copy(self, command: str) -> None:
        self._set_preview(command)
        self.root.clipboard_clear()
        self.root.clipboard_append(command)
        self.root.update()

    def _set_preview(self, command: str) -> None:
        self.preview_box.configure(state="normal")
        self.preview_box.delete("1.0", END)
        self.preview_box.insert("1.0", command)
        self.preview_box.configure(state="disabled")

    def _port_in_use(self, port: int) -> bool:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            sock.settimeout(0.2)
            return sock.connect_ex(("127.0.0.1", port)) == 0

    def _create_session_record(self, command: str, session_type: str, profile: dict | None, tunnel: dict | None, name: str | None, browser_url: str) -> SessionRecord:
        profile_name = profile.get("name", "") if profile else ""
        tunnel_name = tunnel.get("label", "") if tunnel else ""
        session_name = name or session_type
        session = SessionRecord(
            id=self.next_session_id,
            name=session_name,
            profile_name=profile_name,
            tunnel_name=tunnel_name,
            session_type=session_type,
            command=command,
            start_time=datetime.now(),
            browser_url=browser_url,
        )
        self.next_session_id += 1
        self.sessions.append(session)
        return session

    def _schedule_session_refresh(self) -> None:
        self._refresh_session_statuses()
        self._refresh_sessions_view()
        self.root.after(2000, self._schedule_session_refresh)

    def _refresh_session_statuses(self) -> None:
        for session in self.sessions:
            if session.status == "Failed":
                continue
            if not session.process:
                session.status = "Unknown"
                continue
            session.status = "Running" if session.process.poll() is None else "Closed"

    def _refresh_sessions_view(self) -> None:
        if not hasattr(self, "sessions_tree"):
            return
        selected_id = self._selected_session_id()
        self.sessions_tree.delete(*self.sessions_tree.get_children())
        for session in self.sessions:
            actions = "Copy Command, Remove From List"
            if session.status == "Running":
                actions = "Focus Window, Copy Command, Close"
                if session.browser_url:
                    actions = "Focus Window, Open Browser, Copy Command, Close"
            self.sessions_tree.insert(
                "",
                END,
                iid=str(session.id),
                values=(
                    session.name,
                    session.session_type,
                    session.profile_name,
                    session.tunnel_name,
                    session.start_time.strftime("%Y-%m-%d %H:%M:%S"),
                    session.pid,
                    session.status,
                    actions,
                ),
            )
        if selected_id and self.sessions_tree.exists(str(selected_id)):
            self.sessions_tree.selection_set(str(selected_id))
        self._update_session_action_buttons()

    def _selected_session_id(self) -> int | None:
        if not hasattr(self, "sessions_tree"):
            return None
        selection = self.sessions_tree.selection()
        if not selection:
            return None
        try:
            return int(selection[0])
        except ValueError:
            return None

    def _selected_session(self) -> SessionRecord | None:
        selected_id = self._selected_session_id()
        if selected_id is None:
            return None
        for session in self.sessions:
            if session.id == selected_id:
                return session
        return None

    def _on_session_select(self, _event: object) -> None:
        self._update_session_action_buttons()

    def _update_session_action_buttons(self) -> None:
        if not hasattr(self, "copy_session_button"):
            return
        session = self._selected_session()
        has_session = session is not None
        is_running = has_session and session.status == "Running"
        has_browser = has_session and session.status == "Running" and bool(session.browser_url)
        self.focus_session_button.configure(state="disabled")
        self.open_browser_button.configure(state="normal" if has_browser else "disabled")
        self.copy_session_button.configure(state="normal" if has_session else "disabled")
        self.close_session_button.configure(state="normal" if is_running else "disabled")
        self.remove_session_button.configure(state="normal" if has_session and not is_running else "disabled")

    def _focus_selected_session(self) -> None:
        messagebox.showinfo("Focus Window", "Focus Window is not implemented yet.")

    def _open_selected_session_browser(self) -> None:
        session = self._selected_session()
        if session and session.status == "Running" and session.browser_url:
            webbrowser.open(session.browser_url)

    def _copy_selected_session_command(self) -> None:
        session = self._selected_session()
        if session:
            self._copy(session.command)

    def _close_selected_session(self) -> None:
        session = self._selected_session()
        if not session or not session.process or session.process.poll() is not None:
            self._refresh_session_statuses()
            self._refresh_sessions_view()
            return
        try:
            self._terminate_session_process(session.process)
            self.root.after(1000, lambda: self._finish_close_session(session.id))
        except Exception as exc:
            messagebox.showerror("Close failed", str(exc))
        self._refresh_session_statuses()
        self._refresh_sessions_view()

    def _finish_close_session(self, session_id: int) -> None:
        session = next((item for item in self.sessions if item.id == session_id), None)
        if not session or not session.process:
            return
        if session.process.poll() is None:
            try:
                self._kill_session_process(session.process)
            except Exception as exc:
                messagebox.showerror("Close failed", str(exc))
        self._refresh_session_statuses()
        self._refresh_sessions_view()

    def _terminate_session_process(self, process: subprocess.Popen) -> None:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            process.terminate()

    def _kill_session_process(self, process: subprocess.Popen) -> None:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(process.pid), "/T", "/F"], check=False, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            process.kill()

    def _remove_selected_session(self) -> None:
        session = self._selected_session()
        if not session or session.status == "Running":
            return
        self.sessions = [item for item in self.sessions if item.id != session.id]
        self._refresh_sessions_view()


class ProfileEditor:
    def __init__(self, parent: Tk, profile: dict, title: str) -> None:
        self.window = Toplevel(parent)
        self.window.title(title)
        self.window.geometry("760x620")
        self.window.transient(parent)
        self.window.grab_set()
        self.result: dict | None = None
        self.profile = normalize_profile(profile)
        self.tunnels = [normalize_tunnel(tunnel) for tunnel in self.profile.get("tunnels", [])]
        self.name = StringVar(value=self.profile.get("name", ""))
        self.host = StringVar(value=self.profile.get("host", ""))
        self.username = StringVar(value=self.profile.get("username", ""))
        self.ssh_port = StringVar(value=str(self.profile.get("sshPort", 22)))
        self.local_folder = StringVar(value=self.profile.get("defaultLocalFolder", ""))
        self.remote_folder = StringVar(value=self.profile.get("defaultRemoteFolder", ""))
        self.tunnel_vars = {"label": StringVar(), "localPort": StringVar(), "remoteHost": StringVar(), "remotePort": StringVar(), "browserUrl": StringVar()}
        self.selected_tunnel_index: int | None = None
        self._build()
        self._refresh_tunnels()

    def _build(self) -> None:
        outer = ttk.Frame(self.window, padding=12)
        outer.pack(fill=BOTH, expand=True)
        for label, variable in [("Profile name", self.name), ("Host/IP/domain", self.host), ("Username", self.username), ("SSH port", self.ssh_port), ("Default local folder", self.local_folder), ("Default remote folder", self.remote_folder)]:
            row = ttk.Frame(outer)
            row.pack(fill=X, pady=3)
            ttk.Label(row, text=label, width=22).pack(side=LEFT)
            ttk.Entry(row, textvariable=variable).pack(side=LEFT, fill=X, expand=True)
        tunnels_frame = ttk.LabelFrame(outer, text="Tunnels", padding=8)
        tunnels_frame.pack(fill=BOTH, expand=True, pady=8)
        self.tunnel_list = Listbox(tunnels_frame, height=7, exportselection=False)
        self.tunnel_list.pack(side=LEFT, fill=BOTH, expand=True)
        self.tunnel_list.bind("<<ListboxSelect>>", self._select_tunnel)
        tunnel_buttons = ttk.Frame(tunnels_frame)
        tunnel_buttons.pack(side=LEFT, fill="y", padx=(8, 0))
        for label, command in [("Add", self._add_tunnel), ("Update", self._update_tunnel), ("Delete", self._delete_tunnel)]:
            ttk.Button(tunnel_buttons, text=label, command=command).pack(fill=X, pady=2)
        fields = ttk.LabelFrame(outer, text="Tunnel Details", padding=8)
        fields.pack(fill=X)
        for label, key in [("Label", "label"), ("Local port", "localPort"), ("Remote host", "remoteHost"), ("Remote port", "remotePort"), ("Browser URL", "browserUrl")]:
            row = ttk.Frame(fields)
            row.pack(fill=X, pady=2)
            ttk.Label(row, text=label, width=18).pack(side=LEFT)
            ttk.Entry(row, textvariable=self.tunnel_vars[key]).pack(side=LEFT, fill=X, expand=True)
        buttons = ttk.Frame(outer)
        buttons.pack(fill=X, pady=(10, 0))
        ttk.Button(buttons, text="Save", command=self._save).pack(side=RIGHT, padx=4)
        ttk.Button(buttons, text="Cancel", command=self.window.destroy).pack(side=RIGHT, padx=4)

    def _refresh_tunnels(self) -> None:
        self.tunnel_list.delete(0, END)
        for tunnel in self.tunnels:
            self.tunnel_list.insert(END, f"{tunnel.get('label', 'Tunnel')}  {tunnel.get('localPort')} -> {tunnel.get('remoteHost')}:{tunnel.get('remotePort')}")
        if self.tunnels:
            index = min(self.selected_tunnel_index or 0, len(self.tunnels) - 1)
            self.tunnel_list.selection_set(index)
            self._load_tunnel(index)
        else:
            self._clear_tunnel_fields()

    def _select_tunnel(self, _event: object) -> None:
        selection = self.tunnel_list.curselection()
        if selection:
            self._load_tunnel(selection[0])

    def _load_tunnel(self, index: int) -> None:
        self.selected_tunnel_index = index
        tunnel = self.tunnels[index]
        for key, variable in self.tunnel_vars.items():
            variable.set(str(tunnel.get(key, "")))

    def _clear_tunnel_fields(self) -> None:
        self.selected_tunnel_index = None
        for variable in self.tunnel_vars.values():
            variable.set("")

    def _current_tunnel_from_fields(self) -> dict:
        return normalize_tunnel({key: variable.get().strip() for key, variable in self.tunnel_vars.items()})

    def _add_tunnel(self) -> None:
        self.tunnels.append(normalize_tunnel(DEFAULT_TUNNEL.copy()))
        self.selected_tunnel_index = len(self.tunnels) - 1
        self._refresh_tunnels()

    def _update_tunnel(self) -> None:
        if self.selected_tunnel_index is None:
            messagebox.showinfo("No tunnel", "Select or add a tunnel first.")
            return
        tunnel = self._current_tunnel_from_fields()
        errors = validate_profile({"name": "x", "host": "x", "username": "x", "sshPort": 22, "tunnels": [tunnel]})
        if errors:
            messagebox.showerror("Tunnel validation", "\n".join(errors))
            return
        self.tunnels[self.selected_tunnel_index] = tunnel
        self._refresh_tunnels()

    def _delete_tunnel(self) -> None:
        if self.selected_tunnel_index is None:
            return
        del self.tunnels[self.selected_tunnel_index]
        self.selected_tunnel_index = 0 if self.tunnels else None
        self._refresh_tunnels()

    def _save(self) -> None:
        profile = {"name": self.name.get().strip(), "host": self.host.get().strip(), "username": self.username.get().strip(), "sshPort": self.ssh_port.get().strip(), "defaultLocalFolder": self.local_folder.get().strip(), "defaultRemoteFolder": self.remote_folder.get().strip(), "tunnels": self.tunnels}
        errors = validate_profile(profile)
        if errors:
            messagebox.showerror("Profile validation", "\n".join(errors))
            return
        self.result = normalize_profile(profile)
        self.window.destroy()


def main() -> None:
    root = Tk()
    LauncherApp(root)
    root.mainloop()
