#!/usr/bin/env python3
"""
Edge-TTS 音频生成工具
使用微软 Edge-TTS 生成美式英文音频
"""

import argparse
import asyncio
import os
import sys
import tempfile

# 美式英文语音列表（推荐）
US_VOICES = {
    "jenny": "en-US-JennyNeural",        # 女 - 自然友好（推荐）
    "guy": "en-US-GuyNeural",            # 男 - 新闻风格
    "aria": "en-US-AriaNeural",          # 女 - 自信清晰
    "davis": "en-US-DavisNeural",        # 男 - 沉稳
    "amber": "en-US-AmberNeural",        # 女 - 专业
    "ana": "en-US-AnaNeural",            # 女 - 亲切
    "andrew": "en-US-AndrewNeural",      # 男 - 温暖
    "emma": "en-US-EmmaNeural",          # 女 - 清晰
    "brian": "en-US-BrianNeural",        # 男 - 休闲
    "christopher": "en-US-ChristopherNeural",  # 男 - 权威
    "emily": "en-US-EmilyNeural",        # 女 - 年轻
    "roger": "en-US-RogerNeural",        # 男 - 活泼
    "stevan": "en-US-StevanNeural",      # 男 - 自然
}

async def generate_audio(text: str, output_path: str, voice: str = "en-US-JennyNeural", rate: str = "-5%"):
    """生成 TTS 音频"""
    import edge_tts
    
    communicate = edge_tts.Communicate(text, voice, rate=rate)
    await communicate.save(output_path)
    return output_path

def main():
    parser = argparse.ArgumentParser(description="Edge-TTS 音频生成")
    parser.add_argument("--text", type=str, help="要转换的文本")
    parser.add_argument("--text-file", type=str, help="包含文本的文件路径")
    parser.add_argument("--output", type=str, required=True, help="输出音频文件路径 (MP3)")
    parser.add_argument("--voice", type=str, default="jenny", 
                        help="语音名称 (jenny/guy/aria/davis/amber/ana/andrew/emma/brian/christopher/emily/roger/stevan)")
    parser.add_argument("--rate", type=str, default="-5%", help="语速调整 (如 +10%%, -5%%)")
    parser.add_argument("--list-voices", action="store_true", help="列出可用语音")
    
    args = parser.parse_args()
    
    if args.list_voices:
        print("可用美式英文语音：")
        for name, voice_id in US_VOICES.items():
            print(f"  {name:15s} → {voice_id}")
        return
    
    # 获取文本
    if args.text_file:
        with open(args.text_file, 'r', encoding='utf-8') as f:
            text = f.read().strip()
    elif args.text:
        text = args.text
    else:
        print("错误：请提供 --text 或 --text-file", file=sys.stderr)
        sys.exit(1)
    
    if not text:
        print("错误：文本为空", file=sys.stderr)
        sys.exit(1)
    
    # 解析语音
    voice_id = US_VOICES.get(args.voice.lower(), args.voice)
    
    # 确保输出目录存在
    os.makedirs(os.path.dirname(args.output) or '.', exist_ok=True)
    
    # 生成音频
    print(f"正在生成音频...")
    print(f"  语音: {voice_id}")
    print(f"  语速: {args.rate}")
    print(f"  文本长度: {len(text)} 字符")
    
    asyncio.run(generate_audio(text, args.output, voice_id, args.rate))
    
    file_size = os.path.getsize(args.output)
    print(f"✅ 音频已生成: {args.output} ({file_size / 1024:.1f} KB)")

if __name__ == "__main__":
    main()
