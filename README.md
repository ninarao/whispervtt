# whispervtt
Runs Whisper over a directory of media files.  For each mp4, mp3, and wav file, it generates a text transcript and a WebVTT caption file with FADGI metadata, using an optional CSV for Title and Media Identifier. 

The script also calculates the average word confidence of the output.  For any score below 80%, it creates a log file listing the start/stop times and text for all segments with an average word confidence below 80%. Using the "-f" flag will automatically re-run Whisper for these media files, with the language set to English, which may produce a more accurate result.

The CSV file should be set up with these headers: "File", "Title", "Media Identifier". Include the names of each reference file in the "File" column. (For best results, save the CSV as utf-8 encoded.) For example:
File | Title |	Media Identifier
--- | --- | ---
filename.mp4 | media_title | uniqueID 	

Optional flags:<br>
`-c` [path to csv file] include CSV file for title and media identifier<br>
`-o` overwrite any existing output files<br>
`-t` include FADGI metadata header in text transcript files<br>
`-f` for output with average word probability less than 80%, automatically re-try with English language specified<br>

Script is customized for Emory Libraries; FADGI metadata is generated from the script or matched from the CSV as follows:

Element | Source
--- | ---
Type | hard-coded
Language | auto-detected by Whisper or supplied by user
Responsible Party | hard-coded
Media Identifier | matched from CSV
Originating File | generated from media file
File Creator | hard-coded/version info generated from script
File Creation Date | generated from script
Title | matched from CSV
Origin History | hard-coded
Local Usage Element: Review History | hard-coded
Local Usage Element: Average Word Confidence | generated from script

## Requirements:
- [Whisper](https://github.com/openai/whisper)
- [ffmpeg](https://ffmpeg.org/)
- [langcodes](https://pypi.org/project/langcodes/)

## run_whisper.py
run_whisper.py is an optional script that finds new (created within the previous 24 hours) video and audio files in a folder and runs whispervtt on them.

## move_vtts.py
move_vtts.py is an optional script that finds vtt and txt files, copies them to a sync folder for review, and moves them to a staging folder
