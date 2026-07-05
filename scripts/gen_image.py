"""
快速生成产品图 — Z-Image-Turbo
用法: python -u scripts/gen_image.py "你的prompt"
"""
import json, urllib.request, sys

PROMPT = sys.argv[1] if len(sys.argv) > 1 else "A wireless Bluetooth earbud, pure white background, product photography, 4K"

WORKFLOW = {
    "1": {"inputs": {"unet_name": "z_image_turbo_bf16.safetensors", "weight_dtype": "default"}, "class_type": "UNETLoader"},
    "2": {"inputs": {"clip_name": "qwen_3_4b.safetensors", "type": "qwen_image"}, "class_type": "CLIPLoader"},
    "3": {"inputs": {"vae_name": "ae.safetensors"}, "class_type": "VAELoader"},
    "4": {"inputs": {"clip": ["2", 0], "prompt": PROMPT, "auto_resize_images": "enable"}, "class_type": "TextEncodeZImageOmni"},
    "5": {"inputs": {"width": 1024, "height": 1024, "batch_size": 1}, "class_type": "EmptyLatentImage"},
    "6": {"inputs": {"seed": 42, "steps": 8, "cfg": 2.0, "sampler_name": "euler", "scheduler": "simple", "denoise": 1.0, "model": ["1", 0], "positive": ["4", 0], "negative": ["4", 0], "latent_image": ["5", 0]}, "class_type": "KSampler"},
    "7": {"inputs": {"samples": ["6", 0], "vae": ["3", 0]}, "class_type": "VAEDecode"},
    "8": {"inputs": {"images": ["7", 0], "filename_prefix": "product"}, "class_type": "SaveImage"},
}

data = json.dumps({"prompt": WORKFLOW, "client_id": "cli"}).encode()
req = urllib.request.Request("http://127.0.0.1:8188/prompt", data=data, headers={"Content-Type": "application/json"})
try:
    resp = urllib.request.urlopen(req)
    result = json.loads(resp.read())
    print(f"已提交! ID: {result['prompt_id']}")
    print("在 http://127.0.0.1:8188 查看结果 -> output/ 目录")
except urllib.error.HTTPError as e:
    print(f"错误: {e.read().decode()}")
