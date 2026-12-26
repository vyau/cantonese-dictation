# Third-Party Open Source Notices

This project uses the following open source software. Full license texts are available at the project URLs listed below.

## Python packages

| Package                        | Version | License      | URL                                                | Used by |
|--------------------------------|---------|--------------|----------------------------------------------------|---------|
| sherpa-onnx                    | 2.0.4   | Apache 2.0   | https://github.com/k2-fsa/sherpa-onnx              | CPU     |
| faster-whisper                 | 1.2.1   | MIT          | https://github.com/SYSTRAN/faster-whisper          | GPU     |
| ctranslate2                    | 4.9.4   | MIT          | https://github.com/OpenNMT/CTranslate2             | GPU     |
| sounddevice                    | 0.5.6   | MIT          | https://github.com/spatialaudio/python-sounddevice | Both    |
| python-xlib                    | 0.33    | LGPLv2+      | https://github.com/python-xlib/python-xlib         | Both    |
| opencc-python-reimplemented    | 0.1.7   | Apache 2.0   | https://github.com/yichen0831/opencc-python        | Both    |
| numpy                          | 2.5.5   | BSD-3-Clause | https://numpy.org                                  | Both    |
| onnxruntime                    | 1.32.0  | MIT          | https://onnxruntime.ai                             | CPU     |
| huggingface-hub                | 2.8.0   | Apache 2.0   | https://github.com/huggingface/huggingface_hub     | GPU     |

## Machine learning models

| Model                               | Source                                                            | License |
|--------------------------------------|-------------------------------------------------------------------|---------|
| SenseVoice Small int8 (zh/en/ja/ko/yue) | FunAudioLLM/SenseVoice, converted by k2-fsa/sherpa-onnx       | MIT     |
| faster-whisper-large-v3-turbo (CT2)  | deepdml/faster-whisper-large-v3-turbo (derived from OpenAI Whisper) | MIT     |

## OpenCC data

The Traditional-to-Simplified Chinese conversion uses OpenCC's `t2s.json`
dictionary, bundled with `opencc-python-reimplemented` (Apache 2.0).

---

This file lists direct runtime dependencies. Transitive dependencies (packages
installed as dependencies of the above) may carry their own licenses; see each
package's METADATA or LICENSE file for details.
