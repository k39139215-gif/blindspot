"""Inspect common user-selected local inference paths. No network, API or model loading."""
from datetime import datetime, timezone
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import platform
import shutil


def inspect(path):
    if str(path).startswith(('//', '\\\\')):
        return {'status': 'skipped network path'}
    if not path.is_dir():
        return {'status': 'absent'}
    hits = {'gguf': 0, 'safetensors': 0, 'pytorch_or_ggml': 0, 'genai_config': 0,
            'large_ollama_blobs': 0, 'unreadable': 0}

    def skipped(_error):
        hits['unreadable'] += 1

    for folder, _, names in os.walk(path, followlinks=False, onerror=skipped):
        for name in names:
            key = name.lower()
            if key.endswith('.gguf'):
                hits['gguf'] += 1
            elif key.endswith('.safetensors'):
                hits['safetensors'] += 1
            elif key.startswith(('pytorch_model', 'ggml')) and key.endswith('.bin'):
                hits['pytorch_or_ggml'] += 1
            elif key == 'genai_config.json':
                hits['genai_config'] += 1
            elif key.startswith('sha256-'):
                try:
                    hits['large_ollama_blobs'] += int((Path(folder) / name).stat().st_size >= 10_000_000)
                except OSError as err:
                    skipped(err)
    return {'status': 'inspected', **hits}


def inventory():
    names = ['llama-cpp-python', 'ollama', 'torch', 'transformers', 'onnxruntime', 'gpt4all', 'ctransformers']
    packages = {}
    for name in names:
        try:
            packages[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            packages[name] = None
    locations = ['.ollama/models', '.cache/huggingface', '.cache/lm-studio/models', '.lmstudio/models',
                 'models', 'Documents/Models', 'Downloads', '.cache/llama.cpp', '.cache/gpt4all',
                 '.cache/torch', 'AppData/Local/nomic.ai/GPT4All', 'AppData/Local/Programs/Ollama',
                 'AppData/Local/Programs/LM Studio', 'AppData/Local/llama.cpp', 'AppData/Local/uv/cache']
    paths = {key: inspect(Path.home() / key) for key in locations}
    for name in ['OLLAMA_MODELS', 'HF_HOME', 'HF_HUB_CACHE', 'TRANSFORMERS_CACHE', 'LMSTUDIO_HOME']:
        if value := os.environ.get(name):
            paths['$' + name] = inspect(Path(value))
    return {'observed_utc': datetime.now(timezone.utc).isoformat(), 'platform': platform.system(),
            'python': platform.python_version(), 'packages': packages,
            'commands': {x: bool(shutil.which(x)) for x in
                         ['ollama', 'llama-cli', 'llama-server', 'lms', 'foundry', 'gpt4all', 'local-ai']},
            'locations': paths, 'scope': 'Local file and package inventory only. No host or service queries.',
            'model_calls': 0, 'network_requests': 0}


if __name__ == '__main__':
    print(json.dumps(inventory(), indent=2))
