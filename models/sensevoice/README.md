# SenseVoice model (Cantonese + multilingual)

Place the sherpa-onnx SenseVoice model here.  Download it from HuggingFace:

```bash
pip install huggingface-hub
huggingface-cli download csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-int8-2025-09-09 \
    --local-dir models/sensevoice/
```

This directory must contain, after download:

- `model.int8.onnx`  — the converted SenseVoice int8 model (~237 MB)
- `tokens.txt`       — the tokenizer

Both files are gitignored; they are not stored in this repository.

`test_wavs/` contains Cantonese (yue) and other sample audio clips for testing.