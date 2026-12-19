def check_directory_existence(dir):
    if (not dir.exists()) or (not dir.is_dir()):
        raise FileNotFoundError("No directory exists at path: ", str(dir))

def check_file_existence(file):
    if (not file.exists()) or (not file.is_file()):
        raise FileNotFoundError("No file exists at: ", str(file))

def get_stream_file_name(index, codec_type):
    return codec_type + str(index).zfill(3)