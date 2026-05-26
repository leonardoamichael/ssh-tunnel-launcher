from __future__ import annotations


def _target(profile: dict) -> str:
    return f"{profile.get('username', '')}@{profile.get('host', '')}"


def quote_path(path: str) -> str:
    return f'"{path}"'


def build_ssh_command(profile: dict) -> str:
    return f"ssh -p {int(profile.get('sshPort', 22))} {_target(profile)}"


def build_test_command(profile: dict) -> str:
    return f'{build_ssh_command(profile)} "echo connected"'


def build_tunnel_command(profile: dict, tunnel: dict) -> str:
    forward = (
        f"{int(tunnel.get('localPort'))}:"
        f"{tunnel.get('remoteHost', '')}:"
        f"{int(tunnel.get('remotePort'))}"
    )
    return f"ssh -p {int(profile.get('sshPort', 22))} -L {forward} {_target(profile)}"


def build_all_tunnels_command(profile: dict) -> str:
    forwards = []
    for tunnel in profile.get("tunnels", []):
        forwards.append(
            "-L "
            + f"{int(tunnel.get('localPort'))}:"
            + f"{tunnel.get('remoteHost', '')}:"
            + f"{int(tunnel.get('remotePort'))}"
        )
    return f"ssh -p {int(profile.get('sshPort', 22))} {' '.join(forwards)} {_target(profile)}"


def build_upload_command(profile: dict, local_file_path: str, remote_folder: str) -> str:
    return (
        f"scp -P {int(profile.get('sshPort', 22))} "
        f"{quote_path(local_file_path)} "
        f"{_target(profile)}:{quote_path(remote_folder)}"
    )


def build_download_file_command(profile: dict, remote_file_path: str, local_destination: str) -> str:
    return (
        f"scp -P {int(profile.get('sshPort', 22))} "
        f"{_target(profile)}:{quote_path(remote_file_path)} "
        f"{quote_path(local_destination)}"
    )


def build_download_folder_command(profile: dict, remote_folder_path: str, local_destination: str) -> str:
    return (
        f"scp -P {int(profile.get('sshPort', 22))} -r "
        f"{_target(profile)}:{quote_path(remote_folder_path)} "
        f"{quote_path(local_destination)}"
    )


def powershell_command_args(command: str) -> list[str]:
    return ["powershell.exe", "-NoExit", "-Command", command]
