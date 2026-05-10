# Edge-TTS 美式英文语音参考

## 推荐语音

| 名称 | Voice ID | 特点 | 适用场景 |
|------|----------|------|----------|
| Jenny | en-US-JennyNeural | 自然友好、清晰 | **新闻学习首选** |
| Guy | en-US-GuyNeural | 新闻播报风格 | 正式新闻 |
| Aria | en-US-AriaNeural | 自信、清晰 | 专业内容 |
| Andrew | en-US-AndrewNeural | 温暖、真实 | 故事/叙事 |
| Emma | en-US-EmmaNeural | 清晰亲切 | 教学内容 |
| Brian | en-US-BrianNeural | 休闲自然 | 轻松话题 |
| Christopher | en-US-ChristopherNeural | 权威 | 严肃新闻 |
| Davis | en-US-DavisNeural | 沉稳 | 商业新闻 |
| Amber | en-US-AmberNeural | 专业 | 科技新闻 |
| Roger | en-US-RogerNeural | 活泼 | 轻松新闻 |
| Emily | en-US-EmilyNeural | 年轻 | 青年话题 |
| Stevan | en-US-StevanNeural | 自然 | 通用 |

## 语速设置

| 参数 | 效果 | 适用场景 |
|------|------|----------|
| `-10%` | 较慢 | 初学者 |
| `-5%` | 略慢 | **中级学习推荐** |
| `+0%` | 正常 | 高级学习者 |
| `+10%` | 较快 | 语速训练 |

## 音频格式

- 输出格式：MP3
- 采样率：24kHz
- 比特率：48 kbps
- 单声道

## 使用示例

```bash
# 基础用法
python3 scripts/generate_audio.py --text "Hello world" --output /tmp/test.mp3

# 指定语音和语速
python3 scripts/generate_audio.py --text "Hello world" --output /tmp/test.mp3 --voice guy --rate "-10%"

# 从文件读取文本
python3 scripts/generate_audio.py --text-file /tmp/article.txt --output /tmp/article.mp3

# 列出可用语音
python3 scripts/generate_audio.py --list-voices
```
