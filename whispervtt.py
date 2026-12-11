#!/usr/bin/env python3

import glob
import os
import argparse
import sys
from pathlib import Path
from langcodes import Language
import langcodes
import whisper
from whisper.utils import get_writer
from datetime import date, timedelta
import pandas as pd

sys.argv = [
    '/Users/nraogra/Desktop/Captioning/whispervtt-main/whispervtt.py',
    '/Users/nraogra/Desktop/Captioning/whisperdemo/vkttt_7min/data',
    '-t',
    '-o',
    '-f'
    ]

def valid_directory(path_string):
    if not os.path.isdir(path_string):
        raise argparse.ArgumentTypeError(f"'{path_string}' is not a valid directory.")
    return path_string

def valid_csv(path_csv):
    if not os.path.isfile(path_csv):
        raise argparse.ArgumentTypeError(f"'{path_csv}' is not a valid csv file.")
    if not path_csv.endswith(".csv"):
        raise argparse.ArgumentTypeError(f"'{path_csv}' is not a valid csv file.")
    else:
        return path_csv

# sets media directory, optional csv, and overwrite option
def setup(args_):
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "media_directory",
        type=valid_directory,
        help="Directory of media files"
        )
    parser.add_argument(
        "-c", "--csv",
        type=valid_csv,
        help="Metadata CSV"
        )
    parser.add_argument(
        "-o",
        "--overwrite",
        action="store_true",
        help="overwrite any existing output files"
        )
    parser.add_argument(
        "-t",
        "--txtheader",
        action="store_true",
        help="add FADGI header to txt file"
        )
    parser.add_argument(
        "-f",
        "--force_lang",
        action="store_true",
        help="for any AWP less than 80%, re-try as English language"
        )
    
    args = parser.parse_args(args_)
    return args

def choose_model():
    modelchoice = input("what model do you want to use?\noptions: tiny, base, small, medium, large-v3, turbo\n")
    while modelchoice not in {"tiny", "base", "small", "medium", "large-v3", "turbo"}:
        print("invalid input.")
        modelchoice = input("what model do you want to use? options: tiny, base, small, medium, large-v3, turbo\n")
    print(f"model selected: {modelchoice}")
    return modelchoice

def choose_lang():
    while True:
        langg = input("enter the content language or leave blank for auto-detect: ")
        if langg == "":
            langchoice = None
            print("auto-detecting language")
            return langchoice
        elif langg != "":
            try:
                find_lang = langcodes.find(langg)
                langchoice = str(find_lang)
                return langchoice
            except LookupError as e:
                print(f'error: {e}')

# check for output folder and create if needed
def output_direct(arg1):
    outputDir = os.path.join(arg1, "output")
    print("checking for output folder...")
    if not os.path.exists(outputDir):
        os.mkdir(outputDir)
        print("output folder %s created" % outputDir)
    else:
        print("output folder %s already exists" % outputDir)
    return outputDir

def get_title(mediaf, arg2):
    if arg2 == None:
        TitleLine = "Title: unknown"
        return TitleLine
    else:
        sourceFile = os.path.basename(mediaf)
        df = pd.read_csv(arg2, dtype="str", index_col="File")
        try:
            Title = df.at[sourceFile, "Title"]
            if pd.isna(df.at[sourceFile, "Title"]):
                TitleLine = "Title: unknown"
            else:
                TitleLine = f"Title: {Title}"
            return TitleLine
        except KeyError:
            TitleLine = "Title: unknown"
            return TitleLine
    
def get_mediaID(mediaf, arg2):
    if arg2 == None:
        MediaIDLine = "Media Identifier: unknown"
        return MediaIDLine
    else:
        sourceFile = os.path.basename(mediaf)
        df = pd.read_csv(arg2, dtype="str", index_col="File")
        try:
            MediaID = df.at[sourceFile, "Media Identifier"]
            if pd.isna(df.at[sourceFile, "Media Identifier"]):
                MediaIDLine = "Media Identifier: unknown"
            else:
                MediaIDLine = f"Media Identifier: {MediaID}, Emory PID"
            return MediaIDLine
        except KeyError:
            MediaIDLine = "Media Identifier: unknown"
            return MediaIDLine

def get_language(mediaf, modelo):
    model = whisper.load_model(modelo)
    audio = whisper.load_audio(mediaf)
    audio = whisper.pad_or_trim(audio)
    mel = whisper.log_mel_spectrogram(audio, n_mels=model.dims.n_mels).to(model.device)
    _, probs = model.detect_language(mel)
    alpha2 = max(probs, key=probs.get)
#     print(f"Language: {max(probs, key=probs.get)}")
    lang_obj = Language.get(alpha2)
    alpha3 = lang_obj.to_alpha3()
    return alpha3

def parse_result(result):
    seg = result.get("segments", {})
    file_probs = []
    seg_attrs = []
    for x in seg:
        id = x["id"]
        start_np = x["start"]
        start = timedelta(seconds=float(start_np))
        end_np = x["end"]
        end = timedelta(seconds=float(end_np))
        text = x["text"]
        words = x.get("words", "unknown")
        seg_probs = []
        for w in words:
            prob_np = w["probability"]
            file_probs.append(prob_np)
            seg_probs.append(prob_np)
        if seg_probs:
            seg_avg = sum(seg_probs) / len(seg_probs)
            seg_attrs.append([id, seg_avg, start, end, text])
    if file_probs:
        avg_word_prob = sum(file_probs) / len(file_probs)
    return avg_word_prob, seg_attrs

def get_segments(seg_attrs):
    check_seg = [seg for seg in seg_attrs if seg[1] < .80]
    readable_check_seg = []
    for seg in check_seg:
        id = seg[0]
        percent = f"{seg[1]:.2%}"
        start = str(seg[2])
        end = str(seg[3])
        text = seg[4]
        readable_check_seg.append([id, percent, start, end, text])
    return readable_check_seg
        
def log_bad_segments(avg_word_prob, readable_check_seg, justName, output_dir):
    log = f"{output_dir}/{justName}_low-prob-segments.txt"
    str_prob = f"{avg_word_prob:.2%}"
    print('Logging low-probability segments...')
    with open(log, "a", encoding='utf-8') as f:
        f.write(justName + '\n' + 'Average Word Probability: ' + str_prob + '\n\n')
        for seg in readable_check_seg:
            id = str(seg[0])
            percent = seg[1]
            start = str(seg[2])
            end = str(seg[3])
            text = seg[4]
            f.write('Segment ' + id + ':\n')
            f.write('\t' + 'Avg Word Probability ' + percent + '\n')
            f.write('\t' + 'Start Time: ' + start + '\n')
            f.write('\t' + 'End Time: ' + end + '\n')
            f.write('\t' + 'Text:' + text + '\n')
            print(f'Segment {seg[0]}: Avg Word Probability {seg[1]}')
    f.close()

def whisper_transcribe(audio_path: str, modell, langchoice, outputDir, arg2, txt_header, force_lang):
    if langchoice == None:
        lango = get_language(audio_path, modell)
    else:
        lango = Language.get(langchoice).to_alpha3()
        print(f"language: {lango}")

    model = whisper.load_model(modell)
    output_dir = outputDir
    options = whisper.DecodingOptions().__dict__.copy()
    options['beam_size'] = 10
    options['best_of'] = 5
    options['task'] = "transcribe"
    options['language'] = "en" if modell.endswith(".en") else langchoice if langchoice != None else None
    result = model.transcribe(
        audio_path, 
        verbose=True,
        no_speech_threshold=0.4,
        condition_on_previous_text=False, 
        word_timestamps=True, 
        **options
        )

    audio_obj = Path(audio_path)
    justName = audio_obj.stem
    sourceFile = os.path.basename(audio_path)
    engName = justName + '_eng'
    eng_path = audio_obj.with_stem(f'{audio_obj.stem}_eng')    
    
    txt_write = get_writer('txt', output_dir=output_dir)
    if force_lang == 2:
        txt_write(result, eng_path)
    else:
        txt_write(result, audio_path)
    
    avg_word_prob, seg_attrs = parse_result(result)
    print(f'average word probability for file: {avg_word_prob:.2%}')
    readable_check_seg = []
    if avg_word_prob < .80:
        print('warning: average word probability is less than 80%')
        readable_check_seg = get_segments(seg_attrs)
    if readable_check_seg:
        if force_lang == 2:
            log_bad_segments(avg_word_prob, readable_check_seg, engName, output_dir)
        else:
            log_bad_segments(avg_word_prob, readable_check_seg, justName, output_dir)

    word_options = {
        "max_line_count": 2,
        "max_line_width": 32
    }

    vtt_write = get_writer('vtt', output_dir=output_dir)
    if force_lang == 2:
        vtt_write(result, eng_path, word_options)
    else:
        vtt_write(result, audio_path, word_options)
    
    if force_lang == 2:
        outputVTT = f"{outputDir}/{engName}.vtt"
    else:
        outputVTT = f"{outputDir}/{justName}.vtt"
    
    today = str(date.today())
    ver = (whisper.__version__)
    
    MediaIDLine = get_mediaID(audio_path, arg2)
    TitleLine = get_title(audio_path, arg2)

    with open (outputVTT, 'rt', encoding="utf8") as newVTT:
        data = newVTT.read()
        mList = [
            "WEBVTT",
            "",
            "NOTE",
            "Type: caption",
            f"Language: {lango}",
            "Responsible Party: US, Emory University",
            f"{MediaIDLine}",
            f"Originating File: {sourceFile}",
            f"File Creator: Whisper v{ver}",
            f"File Creation Date: {today}",
            f"{TitleLine}",
            "Origin History: Created by Emory Libraries Media Preservation",
            "_Review History: unreviewed",
            f"_Average Word Confidence: {avg_word_prob:.2%}"
            ]
        mString = '\n'.join(mList)
        data = data.replace('WEBVTT', mString)
        newVTT.close()
    with open (outputVTT, 'wt', encoding="utf8") as newVTT:
        newVTT.write(data)
        newVTT.close()
    
    if txt_header == True:
        if force_lang == 2:
            outputTXT = f"{outputDir}/{engName}.txt"
        else:
            outputTXT = f"{outputDir}/{justName}.txt"
        with open (outputTXT, 'rt', encoding="utf8") as newTXT:
            lines = newTXT.readlines()
            data = newTXT.read()
            mList = [
                "Type: transcript",
                f"Language: {lango}",
                "Responsible Party: US, Emory University",
                f"{MediaIDLine}",
                f"Originating File: {sourceFile}",
                f"File Creator: Whisper v{ver}",
                f"File Creation Date: {today}",
                f"{TitleLine}",
                "Origin History: Created by Emory Libraries Media Preservation",
                "_Review History: unreviewed",
                f"_Average Word Confidence: {avg_word_prob:.2%}",
                "",
                f"{lines[0]}"
                ]
            mString = '\n'.join(mList)
            lines[0] = mString
            newTXT.close()
        with open (outputTXT, 'wt', encoding="utf8") as newTXT:
            newTXT.writelines(lines)
            newTXT.close()
    if avg_word_prob < .80 and force_lang == 1:
        force_lang = force_lang + 1
        langchoice = 'en'
        print(f'force_lang is {force_lang}')
        whisper_transcribe(audio_path, modell, langchoice, outputDir, arg2, txt_header, force_lang)

def main(args_):
    args = setup(args_)
    arg1 = args.media_directory
    print('media directory: ',arg1)
    if args.csv == None:
        arg2 = None
        print("No csv")
    else:
        arg2 = args.csv
        print('metadata csv: ',arg2)
    if args.overwrite == True:
        print("Existing output files will be overwritten.")
    if args.txtheader == True:
        print("FADGI header will be added to txt files.")
        txt_header = True
    else:
        txt_header = False
    if args.force_lang == True:
        force_lang = 1
        print("Output with AWP < 80% will be re-tried with English language specified.")
    else:
        force_lang = 0
        
    outputDir = output_direct(arg1)
    langchoice = choose_lang()
    modelchoice = choose_model()
    
    ext = ['.mp4', '.mp3', '.wav']
    for mediafile in glob.glob(f"{arg1}/*{ext}"):
        if os.path.isfile(mediafile):
            justName = Path(mediafile).stem
            sourceFile = os.path.basename(mediafile)
            outputName = justName + ".vtt"
            outputFile = os.path.join(outputDir, outputName)
            print(f"processing {sourceFile}")
            if not os.path.exists(outputFile):
                whisper_transcribe(mediafile, modelchoice, langchoice, outputDir, arg2, txt_header, force_lang)
            elif args.overwrite == True:
                whisper_transcribe(mediafile, modelchoice, langchoice, outputDir, arg2, txt_header, force_lang)
            else:
                while True:
                    print("output file %s already exists, do you want to overwrite? (y/n)" % outputName)
                    userDecide = input()
                    if userDecide == "n":
                        print("skipping file")
                        break
                    elif userDecide == "y":
                        print("overwriting file %s" % outputName)
                        whisper_transcribe(mediafile, modelchoice, langchoice, outputDir, arg2, txt_header, force_lang)
                        break

if __name__ == '__main__':
    main(sys.argv[1:])
