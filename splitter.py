from pathlib import Path
import subprocess
import json
import math
import shutil

from globals import APP_WORKING_DIR, DATA_STORAGE_SUB_PATH, INFO_FILE_NAME, METADATA_FILE_NAME, TEMP_DIRECTORY, MAX_FILE_SIZE_IN_BYTES, INFO, PROCESSING, ERROR
from helper import check_directory_existence, check_file_existence, get_stream_file_name, get_ffmpeg_cmd_starter, run_process_with_logs_callback

logger = lambda args: print(args[1], args[2])

def check_out_dir_correctness(out_dir):
    app_working_dir = out_dir / APP_WORKING_DIR
    if app_working_dir.exists():
        logger([ERROR, "Target directory already contains some splitted file data"])
        raise Exception("Target directory already contains some splitted file data")

def write_input_file_info(info_file, input_file):
    input_file_info = {
        'originalFileName': input_file.stem,
        # TODO: also take user preferred name input
        'givenFileName': ''
    }
    logger([INFO, "Writing file info: " + str(input_file_info)])
    json_str = json.dumps(input_file_info, indent=4)
    with open(str(info_file), "x") as f:
        f.write(json_str)

def parse_streams_output(streams_str):
    lines = streams_str.split('\n')
    output = {
        'audios': [],
        'videos': [],
        'subtitles': []
    }
    curr_obj = {}
    is_inside_block = False
    for token in lines:
        if token == '[STREAM]':
            if is_inside_block == False:
                is_inside_block = True
            else:
                raise Exception('Unparsable ffprobe output')
        elif token == '[/STREAM]':
            if is_inside_block == True:
                is_inside_block = False
                if curr_obj.get('codec_type') == 'audio':
                    output['audios'].append({
                        'index': int(curr_obj['index']),
                        'codec_name': curr_obj['codec_name']
                    })
                elif curr_obj.get('codec_type') == 'video':
                    output['videos'].append({
                        'index': int(curr_obj['index']),
                        'codec_name': curr_obj['codec_name']
                    })
                elif curr_obj.get('codec_type') == 'subtitle':
                    output['subtitles'].append({
                        'index': int(curr_obj['index']),
                        'codec_name': curr_obj['codec_name']
                    })
                else:
                    raise Exception('Unparsable ffprobe output')
                curr_obj = {}
                is_inside_block = False
            else:
                raise Exception('Unparsable ffprobe output')
        else:
            if is_inside_block:
                [key, value] = token.split("=")
                curr_obj[key] = value
            else:
                raise Exception('Unparsable ffprobe output')
    return output

def get_streams(input_file):
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "stream=index,codec_name,codec_type",
        str(input_file)
    ]
    result = subprocess.run(cmd, check=True, capture_output=True, text=True)
    streams_str = result.stdout.strip()
    return parse_streams_output(streams_str)

def save_streams_info_in_metadata(streams, metadata_file):
    json_str = json.dumps(streams, indent=4)
    with open(str(metadata_file), "x") as f:
        f.write(json_str)
    logger([INFO, "Saved streams information in metadata " + str(streams)])

def split_streams(input_file, data_dir, temp_dir, streams_info):
    cmd = get_ffmpeg_cmd_starter()
    cmd.extend([
        "-i", str(input_file)
    ])

    next_audio_num = 0
    for audio in streams_info['audios']:
        index = audio['index']
        audio_stream_file = temp_dir / str(get_stream_file_name(next_audio_num, 'audio')+".mka")
        logger([INFO, "Audio stream: " + str(get_stream_file_name(next_audio_num, 'audio')+".mka")])
        cmd.extend([
            "-map", "0:"+str(index), "-c", "copy", str(audio_stream_file)
        ])
        next_audio_num = next_audio_num + 1

    next_video_num = 0
    for video in streams_info['videos']:
        index = video['index']
        video_stream_file = temp_dir / str(get_stream_file_name(next_video_num, 'video')+".mkv")
        logger([INFO, "Video stream: " + str(get_stream_file_name(next_video_num, 'video')+".mkv")])
        cmd.extend([
            "-map", "0:"+str(index), "-c", "copy", str(video_stream_file)
        ])
        next_video_num = next_video_num + 1

    next_subtitle_num = 0
    for subtitle in streams_info['subtitles']:
        index = subtitle['index']
        codec_name = subtitle['codec_name']
        extension = '.ass'
        if codec_name == 'subrip':
            extension = '.srt'
        subtitle_file = data_dir / str(get_stream_file_name(next_subtitle_num, 'subtitle') + extension)
        logger([INFO, "Subtitle stream: " + str(get_stream_file_name(next_subtitle_num, 'subtitle')+extension)])
        cmd.extend([
            "-map", "0:"+str(index), "-c", "copy", str(subtitle_file)
        ])
        next_subtitle_num = next_subtitle_num + 1
    logger([INFO, "Splitting audio, video and subtitles"])
    logger([INFO, " ".join(cmd)])
    run_process_with_logs_callback(cmd, logger)

def get_size_in_bytes(file_path):
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "stream_tags=NUMBER_OF_BYTES",
        "-of", "default=nokey=1:noprint_wrappers=1",
        str(file_path)
    ]
    result = subprocess.run(cmd, check=True, capture_output=True, text=True)
    size = float(result.stdout.strip())
    return size

def get_duration_in_seconds(file_path):
    cmd = [
        "ffprobe",
        "-v", "error",
        "-show_entries", "format=duration",
        "-of", "default=nokey=1:noprint_wrappers=1",
        str(file_path)
    ]
    result = subprocess.run(cmd, check=True, capture_output=True, text=True)
    duration = float(result.stdout.strip())
    return duration

def calculate_segment_length_in_seconds(size_in_bytes, total_duration_in_seconds):
    size_in_bytes = size_in_bytes + 10
    number_of_segments_required = math.ceil(size_in_bytes / MAX_FILE_SIZE_IN_BYTES)
    segment_length_in_seconds = math.floor(total_duration_in_seconds / number_of_segments_required)
    segment_length_in_seconds = math.floor(segment_length_in_seconds / 10) * 10
    return max(segment_length_in_seconds, 10)

def segment_file_using_ffmpeg(input_file, destination_dir, segment_duration_in_seconds, codec_type):
    id = 'a'
    if codec_type == 'video':
        id = 'v'
    segments_file = destination_dir / "segments.txt"
    cmd = get_ffmpeg_cmd_starter()
    cmd.extend([
        "-i", str(input_file),
        "-c:" + id, "copy",
        "-f", "segment",
        "-segment_time", str(segment_duration_in_seconds),
        "-reset_timestamps", "1",
        "-segment_list", str(segments_file),
        "-segment_list_type", "ffconcat",
        str(destination_dir) + "/part_%4d.mk" + id
    ])
    logger([INFO, "\t" + " ".join(cmd)])
    run_process_with_logs_callback(cmd, logger)

def segment_audio_files(temp_dir, data_dir, audio_streams):
    idx = 0
    for audio in audio_streams:
        audio_file_name = get_stream_file_name(idx, 'audio') + ".mka"
        audio_file = temp_dir / audio_file_name
        audio_file_size = get_size_in_bytes(audio_file)
        audio_file_duration = get_duration_in_seconds(audio_file)
        segment_size_seconds = calculate_segment_length_in_seconds(audio_file_size, audio_file_duration)
        logger([INFO, "Audio stream: " + str(idx)])
        logger([INFO, "\tFile sie: " + str(audio_file_size) + " Bytes"])
        logger([INFO, "\tFile duration: " + str(audio_file_duration) + " Seconds"])
        logger([INFO, "\tSegment size calculated: " + str(segment_size_seconds) + " seconds"])
        destination_for_segments = data_dir / get_stream_file_name(idx, 'audio')
        destination_for_segments.mkdir(parents=True, exist_ok=True)
        logger([INFO, "\tCreated segments directory: " + str(destination_for_segments)])
        logger([INFO, "\tSegmenting file:"])
        segment_file_using_ffmpeg(audio_file, destination_for_segments, segment_size_seconds, 'audio')
        logger([INFO, "\tSegmentation successful for audio stream: " + str(idx)])
        idx = idx + 1

def segment_video_files(temp_dir, data_dir, video_streams):
    idx = 0
    for video in video_streams:
        video_file_name = get_stream_file_name(idx, 'video') + ".mkv"
        video_file = temp_dir / video_file_name
        video_file_size = get_size_in_bytes(video_file)
        video_file_duration = get_duration_in_seconds(video_file)
        segment_size_seconds = calculate_segment_length_in_seconds(video_file_size, video_file_duration)
        logger([INFO, "Video stream: " + str(idx)])
        logger([INFO, "\tFile sie: " + str(video_file_size) + " Bytes"])
        logger([INFO, "\tFile duration: " + str(video_file_duration) + " Seconds"])
        logger([INFO, "\tSegment size calculated: " + str(segment_size_seconds) + " seconds"])
        destination_for_segments = data_dir / get_stream_file_name(idx, 'video')
        destination_for_segments.mkdir(parents=True, exist_ok=True)
        logger([INFO, "\tCreated segments directory: " + str(destination_for_segments)])
        logger([INFO, "\tSegmenting file:"])
        segment_file_using_ffmpeg(video_file, destination_for_segments, segment_size_seconds, 'video')
        logger([INFO, "\tSegmentation successful for video stream: " + str(idx)])
        idx = idx + 1

def segment_audio_and_video_files(temp_dir, data_dir, streams_info):
    segment_audio_files(temp_dir, data_dir, streams_info['audios'])
    segment_video_files(temp_dir, data_dir, streams_info['videos'])

def main(split_source, split_target, output_callback = None):
    global logger
    if output_callback is not None:
        logger = output_callback
    logger([INFO, "Received file to split: " + split_source])
    logger([INFO, "Received destination directory: " + split_target])
    logger([INFO, "Checking input file and folder sanity"])
    # Create input file and target directory
    input_file = Path(split_source)
    target_working_directory = Path(split_target)

    # sanitization of input and output sources
    check_file_existence(input_file, logger)
    check_directory_existence(target_working_directory, logger)
    check_out_dir_correctness(target_working_directory)

    # making working directory
    app_working_dir = target_working_directory / APP_WORKING_DIR
    logger([INFO, "Created working directory " + str(app_working_dir)])

    # collecting file info in info.json
    info_file = app_working_dir / INFO_FILE_NAME
    info_file.parent.mkdir(parents=True, exist_ok=True)
    logger([INFO, "Created info file " + str(info_file)])
    write_input_file_info(info_file, input_file)

    # getting the streams of the input file and saving them in metadata file
    logger([INFO, "Collecting streams info"])
    streams_info = get_streams(input_file)
    logger([INFO, str(streams_info)])
    metadata_file = app_working_dir / METADATA_FILE_NAME
    metadata_file.parent.mkdir(parents=True, exist_ok=True)
    logger([INFO, "Created metadata file " + str(metadata_file)])
    save_streams_info_in_metadata(streams_info, metadata_file)

    # making the data directory
    data_dir = app_working_dir / DATA_STORAGE_SUB_PATH
    data_dir.mkdir(parents=True, exist_ok=True)
    logger([INFO, "Created data directory " + str(data_dir)])
    
    # making the .temp directory to temporarily store the audio and video streams
    temp_dir = app_working_dir / TEMP_DIRECTORY
    temp_dir.mkdir(parents=True, exist_ok=True)
    logger([INFO, "Created temporary directory " + str(temp_dir)])

    # storing the streams at respective locations
    split_streams(input_file, data_dir, temp_dir, streams_info)

    # splitting into segments
    logger([INFO, "Segmenting large audio and video files"])
    segment_audio_and_video_files(temp_dir, data_dir, streams_info)
    logger([INFO, "Segmentation of audio and video complete"])

    # cleaning up the .temp folder
    logger([INFO, "Cleaning up temp directory: " + str(temp_dir)])
    shutil.rmtree(temp_dir)
    logger([INFO, "Completed build file available at: " + str(app_working_dir)])