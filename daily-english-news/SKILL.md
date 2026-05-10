---
name: daily-english-news
description: 每日英语新闻学习工具。自动抓取当日 3 篇英文新闻，生成包含原文、重点单词（含音标）、关键句子、语法结构的学习文档，并使用 Edge-TTS 生成美式英文音频。支持写入飞书文档。触发关键词：每日英语新闻、英文新闻学习、daily english news、新闻精读、英语学习。
---

# 每日英语新闻学习

每日生成 3 篇英文新闻学习材料，含原文、词汇、语法和 TTS 音频。

## 工作流程

### 1. 抓取新闻

使用 `kimi_search` 搜索当日英文新闻，选择 3 篇不同主题的文章：
- 主题分散：科技、经济、政治、社会、文化等
- 难度适中：适合中级英语学习者（CEFR B1-B2）
- 每篇 200-400 词

### 2. 生成学习内容

对每篇文章生成以下内容：

#### 原文 (Original Text)
- 完整英文原文
- 附中文概要（2-3 句）

#### 重点单词 (Key Vocabulary)
每个单词包含：
- 单词
- 音标（IPA 国际音标）
- 词性
- 英文释义（简单英文）
- 中文翻译
- 例句

每篇文章选取 8-12 个重点单词。

#### 关键句子 (Key Sentences)
- 选取 3-5 个值得学习的长难句
- 提供中文翻译
- 标注语法结构

#### 语法结构 (Grammar Highlights)
- 每篇文章指出 2-3 个语法点
- 结合原文句子讲解
- 适合中级学习者

### 3. 生成音频

使用 `scripts/generate_audio.py` 为每篇文章生成完整的 TTS 音频：
- 语音：`en-US-JennyNeural`（自然友好的美式女声）
- 语速：适中（rate=-5%，略慢便于学习）
- 输出：MP3 格式，文件名格式 `news_article_N_YYYYMMDD.mp3`

```bash
python3 scripts/generate_audio.py --text "文章全文" --output /tmp/article_1.mp3 --voice en-US-JennyNeural
```

### 4. 写入飞书文档

使用 `feishu_create_doc` 创建飞书文档：
- 标题：`📰 每日英语新闻学习 - YYYY年MM月DD日`
- 格式：Markdown
- 包含全部学习内容（原文、单词、语法、句子）

使用 `feishu_doc_media` 插入音频文件：
```bash
feishu_doc_media insert --doc_id <doc_id> --file_path /tmp/article_1.mp3 --type file
```

### 5. 可选：设置定时任务

使用 cron 设置每日定时生成：
```json
{
  "name": "每日英语新闻",
  "schedule": {"kind": "cron", "expr": "30 7 * * *", "tz": "Asia/Shanghai"},
  "payload": {"kind": "agentTurn", "message": "生成今天的每日英语新闻学习材料，3篇文章，含音频，写入飞书文档。"}
}
```

## 音频生成脚本

见 `scripts/generate_audio.py`：
- 支持指定语音、语速、输出路径
- 默认使用 `en-US-JennyNeural`
- 输出 MP3 格式

## 参考信息

见 `references/edge-tts-voices.md`：
- 可用美式英文语音列表
- 语音风格对比

## 注意事项

1. 新闻来源需多样化，避免单一主题
2. 单词音标使用 IPA 国际音标
3. 语法讲解要简洁实用，避免过度学术化
4. 音频语速适中，便于学习者跟读
5. 飞书文档中音频以文件附件形式插入
