# Split Large Video Files Losslessly
### Large file splitters is a tool to split large (in terms of storage) video files into smaller chunks not exceeding a particular size, without any loss of the inclused audio and subtitle tracks.
The tool offers for splitting and merging functionalities.

The splitting functionality splits a large video into smaller chunks and prepares the chunks in a `.files-splitter-info` folder which can be freely stored anywhere for later use.

The merging functionality prepares the original video file back from a given `.files-splitter-info` folder without any loss in quality. 

All the audio, video and subtitle tracks are preserved

# Usecases
- Transfering large video files over unreliable network (or, network with file size restrictions)
- Splitting video files to chunks for storing at destinations with file size limits
- Generating datasets of video and audio clips from large files
- Batch processing of large audio and video files

# Installation & Usage

## 1. Install dependencies

### ffmpeg
- You can use the official website [https://ffmpeg.org/download.html](https://ffmpeg.org/download.html) to download.

### tkinter (preinstalled with windows and Mac)
- Python library to render the GUI from python
- To install on linux
    ``` bash
    sudo apt update
    sudo apt install python${YOUR_PYTHON_VERSION}-tk
    ```
    For example, if you are using python 3.12, then use
    `sudo apt install python3.12-tk`

## 2. Clone the repo and use!
- Its as simple as that.
- Just clone this github repo
- `python main.py` in the root folder of the repo!

Suppose we have a large video file of 5 GB at exact path `~/Videos/Camera/traffic.mp4` containing:
- 1 video track
- 2 audio tracks (say, hindi and english commentaries)
- 1 subtitle track (say, english)

And we want to split it in such a way that none of the chunks size is greater than 50 MB

The workflow will look like:

Step 1: Select the file to split. We can type in the path manually, but browsing from the file explorer is more convenient.
![step 1](examples/split-step-1.png)


Step 2: Browse the file to split
![step 2](examples/split-step-2.jpeg)

Step 3: Similarly Browse the destination folder where we want the output (say, `~/SplitVideos/traffic-video`)
![step 3](examples/split-step-3.jpeg)

Step 4: Click on start splitting and wait for the split to complete. We can see the script logs in the bottom panel. Feel free to raise any issues to this repo if the operation gets stuck
![step 4](examples/split-step-4.jpeg)

Verify the folder created
![step5](examples/split-step-5.png)

This is the folder containing chunks of the video not larger than 50 MB

### NOTE
- Splitting a file is a one time process to be done on the original file only.
- Once the splitting process is complete, the original video can be deleted too. The `.files-splitter-info` folder is all that is needed should the original video file is ever required again.
- Subsequently, whenever we need to retrieve the original file, we must use the merge functionality.
- The merged file should not be split again as it might result in loss in quality.

To get the original video file back from the chunks, use the second tab of the app. Select the `.files-splitter-info` created previously and the target location where we want the original video back (say `~/OriginalVideos`)
![Merge step 1](examples/merge-step-1.jpeg)

On clicking the Start Rebuilding button, we will get the original file back at the required destination folder (Note that rebuiding might take more time than splitting - based on the hardware this program is being run on, and the video file size)
![Merge step 2](examples/merge-step-2.png)



# Caveats
- The `MAX_FILE_SIZE_IN_BYTES` variable in `globals.py` controls the chunk size the video will be split into.
- This size is not the guaranteed size of every chunk. However, it is guaranteed that every chunk will be smaller than (or, only slightly larger than) this specified size.
- Default value for `MAX_FILE_SIZE_IN_BYTES` is 25 MB (25 * 1000 * 1000)
- The script tries to calculate segment duration by assuming that every segment of same length will be of same size. However, that is not always true.
- Thus, it is recommended that you set the `MAX_FILE_SIZE_IN_BYTES` variable to **half** of the intended size of the maximum sized segment you want to divide the file in. For example, if you want to make sure that no chunk of the splitted video should be above 100 MB, set `MAX_FILE_SIZE_IN_BYTES` as `50 MB` (50 * 1000 * 1000)
- **With the default configurations, it is guaranteed that the app will split the video into chunks not larger than 50 MB each**


# How it works (Behind The Scenes)

There are 2 workflows:
1. Splitting a large video file for storage into small chunks
2. Merging a splitted video file back for viewing with any media player

## 1. Splitting a large video file for storage into small chunk files

### 1A. Steps involved
- The app takes the input file exact path - The file to be splitted.
- Takes the target directory exact path where the splitted contents would be stored. Let's call this target working directory (twd).
- Creates a .files-splittter-info folder in twd (this hidden folder will store all the splitted content that would be ever required to get the complete file back)
    - if it already exists, throws error (meaning that one folder can contain only one exported file's contents)
- Note that the `.files-splitter-info` folder is the baclbone of this project. Think of it as the output of this app.
- The app then saves file info like file name, user given file name, etc
- Creates a `data` directory in .files-splitter-info
- Runs the ffprobe command on input file and store its result in `${twd/.files-splitter-info/metadata.txt}`. This command gives information about the different streams contained in the video file.
    ```
    ffprobe
    -v error
    -show_entries stream=index,codec_name,codec_type
    ${input_file}
    ```
- The app will then form the ffmpeg command to split the streams using the metadata and store the split streams in ``${twd}/.files-splitter-info/.temp`
    - audio and video streams will be stored in `.temp` as `.mkv` and `.mka` files respectively
    - subtitles will be directly stored in the `data` folder as `.srt` or `.ass` based on their codec_name
    
- For example, if the input video file contains 1 video track, 2 audio tracks and 1 subtitle track, the app will run:
    ``` bash
    ffmpeg
    -i ${input_file}
    -map 0:0 -c copy ${twd}/.files-splitter-info/.temp/video000.mkv
    -map 0:1 -c copy ${twd}/.files-splitter-info/.temp/audio000.mka
    -map 0:2 -c copy ${twd}/.files-splitter-info/.temp/audio001.mka
    -map 0:3 -c copy ${twd}/.files-splitter-info/data/subtitle000.srt
    ```
- For each audio and video channel, the app creates a directory in `${twd}/.files-splitter-info/data`
- And uses ffmpeg to split audio and video tracks into segments. Example command for an audio track:
    ``` bash
    ffmpeg
    -i ${twd}/.files-splitter-info/.temp/audio000.mka
    -c:a copy
    -f segment
    -segment_time ${segment_duration_in_seconds}
    -reset_timestamps 1
    -segment_list ${twd}/.files-splitter-info/data/audio000/segments.txt
    -segment_list_type ffconcat
    ${twd}/.files-splitter-info/data/audio000/part_%4d.mka
    ```
- The segment duration is calculated dynamically for each video and audio track using its size in bytes and length in seconds. For the exact logic, check the function `calculate_segment_length_in_seconds` in `splitter.py`
- Cleanup
    - Finally the app deletes the .temp folder and its contents

### 1B. Data Structure of output directory
File structures that will be stored at target location:

``` bash
Directory tree of the final output:

${target-working-directory}         # Specified by the user
|-> .files-splitter-info
|   |-> info.json                   # Stores the original file name
|   |-> metadata.json               # Stores the info about all the audio/video/subtitle channels extracted from the input file (In other words, the result of ffprobe). This helps the app recognize the structure of files in data folder below.
|   |-> data
|   |   |-> audio000                # The directory to store the segments of first audio track
|   |   |   |-> segments.txt        # The file listing all the segment file names. This file is required by ffmpeg to concatenate the segments on demand
|   |   |   |-> part_0000.mka       # Number segments (Each segment's number is its strict order in sequence)
|   |   |   |-> part_NNNN.mka       # supports 10,000 segments of a single stream
|   |   |-> audioNNN                # supports 1,000 audio streams storage
|   |   |   |-> segments.txt
|   |   |   |-> part_0000.mka
|   |   |   |-> part_NNNN.mka
|   |   |-> video000                # The directory to store the segments of first video track
|   |   |   |-> segments.txt
|   |   |   |-> part_0000.mkv
|   |   |   |-> part_NNNN.mkv
|   |   |-> videoNNN                # For most cases, there will be only one video channel, hence no other video folder will be present except video000 already shown above
|   |   |   |-> segments.txt
|   |   |   |-> part_0000.mkv
|   |   |   |-> part_NNNN.mkv
|   |   |-> subtitle000.srt         # The first subtitle file
|   |   |-> subtitleNNN.ass         # Supports both srt and ass format subtitles
|   |-> .temp                       # The temporary directory which will be created to temporary store split streams while the app is segmenting them
|   |   |-> audio000.mka
|   |   |-> audioNNN.mka
|   |   |-> video000.mkv
|   |   |-> videoNNN.mkv
```
``` json
${target-working-directory}/.files-splitter-info/info.json:
{
    "originalFileName": "input-file-name",
    "givenFileName": "user-given-pretty-name",
}
```
``` json
${target-working-directory}/.files-splitter-infometadata.json
{
    "audios": [
        {
            "index": 1,             // denotes the index of the stream as given by ffprobe
            "codec_name": "aac",
        },
        {
            "index": 2,
            "codec_name": "ac3",
        }
    ],
    "videos": [
        {
            "index": 0,
            "codec_name": "h264",
        }
    ],
    "subtitles": [
        {
            "index": 3,
            "codec_name": "srt",
        },
        {
            "index": 4,
            "codec_name": "ass",
        }
    ]
}
```

### 1C. Note
None of the files created by the project at the target location should be deleted manually, otherwise, the data will be corrupted and original video file won't ever be recovered from it.

## 2. Reconstructing a splitted video file
### 1A. Steps involved
- The app takes a `.files-splitter-info` folder as input to construct a video from. This is the same folder which was built by the app when splitting the original video file.
- The app also takes a target location to store the prepared video file at.
- The app then checks the given twd for presence of:
    - info.json
    - metadata.json
    - data folder
        - audio, video folders based on the metadata info
        - subtitle files based on the metadata info
- Stops and gives error if any discrepancy is found.
- Creates a .temp folder to store the concatenated audio and video channel files temporarily
- Uses ffmpeg concat to concat the segments
    ``` bash
    ffmpeg
    -f concat
    -safe 0
    -i ${twd}/.files-splitter-info/data/audio000/segments.txt
    -c copy
    ${twd}/.files-splitter-info/.temp/audio000.mka
    ```
- Uses ffmpeg to combine the audio, video, subtitles into one file at the given target location to store
    ``` bash
    ffmpeg
    -i ${twd}/.files-splitter-info/.temp/audio000.mka
    -i ${twd}/.files-splitter-info/.temp/audioNNN.mka
    -i ${twd}/.files-splitter-info/.temp/video000.mkv
    -i ${twd}/.files-splitter-info/.temp/videoNNN.mkv
    -i ${twd}/.files-splitter-info/data/subtitle000.srt
    -t ${twd}/.files-splitter-info/data/subtitleNNN.ass
    -map 0:0
    -map 1:0
    -map 2:0
    -map 3:0
    -map 4:0
    -map 5:0
    -map 6:0
    -c copy ${given_target_path_to_store}/${givenFileName_or_originalFileName_fallback}.mkv
    ```
- Cleanup:
    - deletes the .temp folder

# Dependencies
- `tkinter` (preinstalled with windows and Mac) - to render the GUI from python
    - To install on linux
        ``` bash
        sudo apt update
        sudo apt install python${YOUR_PYTHON_VERSION}-tk
        ```
        For example, if you are using python 3.12, then use
        `sudo apt install python3.12-tk`
- `ffmpeg` - the famous video editting tool which this project uses to split and merge video clips
    - On linux
        ``` bash
        sudo apt update
        sudo apt install ffmpeg
        ```

---
# *Contributions Are Welcome!*
This is a hobby project and might be rough around the edges. Any contributions to refine/enhance or add functionalities are welcome.