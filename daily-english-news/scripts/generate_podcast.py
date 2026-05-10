#!/usr/bin/env python3
"""
Podcast-style dialogue audio generator.
Generates a two-host conversation from a dialogue script, then merges with ffmpeg.
"""

import argparse
import asyncio
import json
import os
import subprocess
import sys
import tempfile

VOICES = {
    "host_a": "en-US-JennyNeural",    # Female host - warm, conversational
    "host_b": "en-US-GuyNeural",      # Male host - news anchor style
    "host_c": "en-US-AndrewNeural",   # Male host - warm, storytelling
    "host_d": "en-US-AriaNeural",     # Female host - confident, clear
}

DEFAULT_STYLES = {
    "host_a": {"rate": "-3%", "pitch": "+0Hz"},
    "host_b": {"rate": "-2%", "pitch": "+0Hz"},
    "host_c": {"rate": "-5%", "pitch": "+0Hz"},
    "host_d": {"rate": "-3%", "pitch": "+0Hz"},
}

async def generate_segment(text: str, output_path: str, voice: str, rate: str = "-3%"):
    """Generate a single audio segment."""
    import edge_tts
    communicate = edge_tts.Communicate(text, voice, rate=rate)
    await communicate.save(output_path)
    return output_path

def concat_segments(segment_paths: list, output_path: str):
    """Concatenate audio segments using ffmpeg with brief pauses between them."""
    # Create a file list for ffmpeg concat
    list_file = tempfile.NamedTemporaryFile(mode='w', suffix='.txt', delete=False)
    
    for i, seg_path in enumerate(segment_paths):
        list_file.write(f"file '{seg_path}'\n")
    
    list_file.close()
    
    cmd = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", list_file.name,
        "-c:a", "libmp3lame", "-b:a", "48k", "-ar", "24000",
        output_path
    ]
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    os.unlink(list_file.name)
    
    if result.returncode != 0:
        print(f"ffmpeg error: {result.stderr}", file=sys.stderr)
        sys.exit(1)
    
    return output_path

async def generate_podcast(dialogue: list, output_path: str, 
                           voice_a: str = "host_a", voice_b: str = "host_b"):
    """Generate podcast audio from dialogue script.
    
    dialogue format:
    [
        {"speaker": "A", "text": "Welcome to..."},
        {"speaker": "B", "text": "Hey everyone..."},
        ...
    ]
    """
    tmp_dir = tempfile.mkdtemp(prefix="podcast_")
    segments = []
    
    voice_map = {
        "A": VOICES.get(voice_a, VOICES["host_a"]),
        "B": VOICES.get(voice_b, VOICES["host_b"]),
    }
    style_map = {
        "A": DEFAULT_STYLES.get(voice_a, DEFAULT_STYLES["host_a"]),
        "B": DEFAULT_STYLES.get(voice_b, DEFAULT_STYLES["host_b"]),
    }
    
    for i, line in enumerate(dialogue):
        speaker = line["speaker"].upper().replace("HOST_", "")
        if speaker not in voice_map:
            speaker = "A"
        
        text = line["text"]
        if not text.strip():
            continue
        
        seg_path = os.path.join(tmp_dir, f"seg_{i:04d}.mp3")
        voice = voice_map[speaker]
        rate = style_map[speaker]["rate"]
        
        print(f"  [{speaker}] {text[:60]}{'...' if len(text)>60 else ''}")
        await generate_segment(text, seg_path, voice, rate)
        segments.append(seg_path)
    
    print(f"\nMerging {len(segments)} segments...")
    concat_segments(segments, output_path)
    
    # Cleanup
    for seg in segments:
        os.unlink(seg)
    os.rmdir(tmp_dir)
    
    file_size = os.path.getsize(output_path)
    print(f"✅ Podcast audio: {output_path} ({file_size / 1024:.1f} KB)")

def main():
    parser = argparse.ArgumentParser(description="Podcast dialogue audio generator")
    parser.add_argument("--dialogue-file", type=str, required=True, 
                        help="JSON file with dialogue script")
    parser.add_argument("--output", type=str, required=True, 
                        help="Output audio file (MP3)")
    parser.add_argument("--voice-a", type=str, default="host_a",
                        help="Voice for speaker A")
    parser.add_argument("--voice-b", type=str, default="host_b",
                        help="Voice for speaker B")
    parser.add_argument("--list-voices", action="store_true")
    
    args = parser.parse_args()
    
    if args.list_voices:
        for name, vid in VOICES.items():
            print(f"  {name:10s} → {vid}")
        return
    
    with open(args.dialogue_file, 'r', encoding='utf-8') as f:
        dialogue = json.load(f)
    
    asyncio.run(generate_podcast(dialogue, args.output, args.voice_a, args.voice_b))

if __name__ == "__main__":
    main()
