from __future__ import annotations

from ssh_command_builder import (
    build_download_file_command,
    build_download_folder_command,
    build_upload_command,
)


def upload_command(profile: dict, local_file_path: str, remote_folder: str) -> str:
    if not local_file_path.strip():
        raise ValueError("Choose a local file to upload.")
    if not remote_folder.strip():
        raise ValueError("Remote folder cannot be blank.")
    return build_upload_command(profile, local_file_path.strip(), remote_folder.strip())


def download_file_command(profile: dict, remote_file_path: str, local_destination: str) -> str:
    if not remote_file_path.strip():
        raise ValueError("Remote file path cannot be blank.")
    if not local_destination.strip():
        raise ValueError("Local destination cannot be blank.")
    return build_download_file_command(profile, remote_file_path.strip(), local_destination.strip())


def download_folder_command(profile: dict, remote_folder_path: str, local_destination: str) -> str:
    if not remote_folder_path.strip():
        raise ValueError("Remote folder path cannot be blank.")
    if not local_destination.strip():
        raise ValueError("Local destination cannot be blank.")
    return build_download_folder_command(profile, remote_folder_path.strip(), local_destination.strip())

