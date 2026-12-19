from pathlib import Path
import json
import shutil

from globals import INFO_FILE_NAME, METADATA_FILE_NAME, DATA_STORAGE_SUB_PATH, TEMP_DIRECTORY, INFO, PROCESSING, ERROR
from helper import check_directory_existence, check_file_existence, get_stream_file_name, get_ffmpeg_cmd_starter, run_process_with_logs_callback

logger = lambda args: print(args[1], args[2])

def verify_all_parts_present(stream_dir):
    # Check for presence of all the segments inside the stream folders as per the segments.txt files
    segment_file = stream_dir / 'segments.txt'
    check_file_existence(segment_file, logger)
    with open(str(segment_file), "r", encoding="utf-8") as f:
        lines = [line.strip() for line in f]
    i = 1
    while i < len(lines):
        part_file = stream_dir / lines[i].split(" ")[1]
        check_file_existence(part_file, logger)
        i = i + 1
    logger([INFO, "Verified: " + str(stream_dir)])

def verify_all_channels_data_present(metadata_file, data_dir):
    with open(str(metadata_file), "r") as f:
        data = json.load(f)
    logger([INFO, str(data)])
    audios = data['audios']
    videos = data['videos']
    subtitles = data['subtitles']
    for i in range(len(audios)):
        file_name = get_stream_file_name(i, 'audio')
        stream_dir = data_dir / file_name
        check_directory_existence(stream_dir, logger)
        verify_all_parts_present(stream_dir)
    logger([INFO, "Verified audio channels"])
    for i in range(len(videos)):
        file_name = get_stream_file_name(i, 'video')
        stream_dir = data_dir / file_name
        check_directory_existence(stream_dir, logger)
        verify_all_parts_present(stream_dir)
    logger([INFO, "Verified video channels"])
    for i in range(len(subtitles)):
        extension = '.ass'
        codec_name = subtitles[i]['codec_name']
        if codec_name == 'subrip':
            extension = '.srt'
        file_name = get_stream_file_name(i, 'subtitle') + extension
        subtitle_file = data_dir / file_name
        check_file_existence(subtitle_file, logger)
    logger([INFO, "Verified subtitles channels"])

def check_for_temp_folder_not_already_present(temp_dir):
    if temp_dir.exists():
        logger([INFO, "Source directory corrupt - contains a .temp folder already"])
        raise Exception("Source directory corrupt - contains a .temp folder already")

def concat_all_audio_and_video_segments(metadata_file, data_dir, temp_dir):
    with open(str(metadata_file), "r") as f:
        metadata = json.load(f)
    next_audio_num = 0
    logger([INFO, "Preparing audio tracks"])
    for audio in metadata['audios']:
        segment_file = data_dir / str(get_stream_file_name(next_audio_num, 'audio') + "/segments.txt")
        audio_stream_file = temp_dir / str(get_stream_file_name(next_audio_num, 'audio') + ".mka")
        logger([INFO, str(get_stream_file_name(next_audio_num, 'audio') + ".mka")])
        cmd = get_ffmpeg_cmd_starter()
        cmd.extend([
            "-f", "concat",
            "-safe", "0",
            "-i", str(segment_file),
            "-c", "copy",
            str(audio_stream_file)
        ])
        logger([INFO, " ".join(cmd)])
        run_process_with_logs_callback(cmd, logger)
        next_audio_num = next_audio_num + 1
    next_video_num = 0
    for video in metadata['videos']:
        segment_file = data_dir / str(get_stream_file_name(next_video_num, 'video') + "/segments.txt")
        video_stream_file = temp_dir / str(get_stream_file_name(next_video_num, 'video') + ".mkv")  
        logger([INFO, str(get_stream_file_name(next_video_num, 'video') + ".mkv")])
        cmd = get_ffmpeg_cmd_starter()
        cmd.extend([
            "-f", "concat",
            "-safe", "0",
            "-i", str(segment_file),
            "-c", "copy",
            str(video_stream_file)
        ])
        logger([INFO, " ".join(cmd)])
        run_process_with_logs_callback(cmd, logger)
        next_video_num = next_video_num + 1

def merge_all_streams(metadata_file, info_file, data_dir, temp_dir, output_dir):
    cmd = get_ffmpeg_cmd_starter()
    with open(str(metadata_file), "r") as f:
        metadata = json.load(f)
    for i in range(len(metadata['audios'])):
        stream_file = temp_dir / str(get_stream_file_name(i, 'audio') + ".mka")
        cmd.extend([
            "-i", str(stream_file)
        ])
    for i in range(len(metadata['videos'])):
        stream_file = temp_dir / str(get_stream_file_name(i, 'video') + ".mkv")
        cmd.extend([
            "-i", str(stream_file)
        ])
    for i in range(len(metadata['subtitles'])):
        codec_name = metadata['subtitles'][i]['codec_name']
        extension = '.ass'
        if codec_name == 'subrip':
            extension = '.srt'
        subtitle_file = data_dir / str(get_stream_file_name(i, 'subtitle') + extension)
        cmd.extend([
            "-i", str(subtitle_file)
        ])
    total_streams = len(metadata['audios']) + len(metadata['videos']) + len(metadata['subtitles'])
    for i in range(total_streams):
        cmd.extend([
            "-map", str(i) + ":0"
        ])
    with open(str(info_file), "r") as f:
        info = json.load(f)
    original_file_name = info['originalFileName']
    output_file = output_dir / str(original_file_name + ".mkv")
    cmd.extend([
        "-c", "copy", str(output_file)
    ])
    logger([INFO, " ".join(cmd)])
    run_process_with_logs_callback(cmd, logger)
    return output_file

def main(join_source, join_target, output_callback):
    global logger
    logger = output_callback

    # Check for existence of source and target folders
    logger([INFO, "Checking source and destination folders"])
    source_dir = Path(join_source)
    output_dir = Path(join_target)
    check_directory_existence(source_dir, logger)
    check_directory_existence(output_dir, logger)

    # Create a .temp folder in the join_source
    temp_dir = source_dir / TEMP_DIRECTORY
    check_for_temp_folder_not_already_present(temp_dir)
    temp_dir.mkdir(parents=True, exist_ok=True)
    logger([INFO, "Created temporary directory " + str(temp_dir)])

    # Check for presence of info.json, metadata.json, data folder inside the join_source
    info_file = source_dir / INFO_FILE_NAME
    check_file_existence(info_file, logger)

    metadata_file = source_dir / METADATA_FILE_NAME
    check_file_existence(metadata_file, logger)

    data_dir = source_dir / DATA_STORAGE_SUB_PATH
    check_directory_existence(data_dir, logger)

    # Check for presence of all the audio, video and subtitles streams given in metadata
    logger([INFO, "Verifying source folder contents"])
    verify_all_channels_data_present(metadata_file, data_dir)
    logger([INFO, "Verification successful"])

    # Using ffmpeg, Merge the segments of different audio and video streams in the temp folder
    logger([INFO, "Preparing file build"])
    concat_all_audio_and_video_segments(metadata_file, data_dir, temp_dir)
    logger([INFO, "All streams ready!"])

    # Use the ffmpeg command to merge the streams into one output mkv file
    logger([INFO, "Merging streams"])
    output_file = merge_all_streams(metadata_file, info_file, data_dir, temp_dir, output_dir)

    # Delete the temp folder
    logger([INFO, "Cleaning up temp directory: " + str(temp_dir)])
    shutil.rmtree(temp_dir)
    logger([INFO, "Prepared video file: " + str(output_file)])