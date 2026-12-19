import subprocess
from globals import INFO, ERROR
def check_directory_existence(dir, logger):
    if (not dir.exists()) or (not dir.is_dir()):
        logger([ERROR, "No directory exists at path: " + str(dir)])
        raise FileNotFoundError("No directory exists at path: ", str(dir))

def check_file_existence(file, logger):
    if (not file.exists()) or (not file.is_file()):
        logger([ERROR, "No file exists at: " + str(file)])
        raise FileNotFoundError("No file exists at: ", str(file))

def get_stream_file_name(index, codec_type):
    return codec_type + str(index).zfill(3)

def get_ffmpeg_cmd_starter():
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-stats"
    ]
    return cmd

def run_process_with_logs_callback(cmd, output_callback):
    process = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )

    for line in process.stdout:
        output_callback([INFO, line.rstrip("\r\n")])

    process.wait()
    return process.returncode
