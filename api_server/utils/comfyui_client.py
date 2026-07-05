"""
ComfyUI 客户端 — 通过 REST API 调用本地 ComfyUI 生成商品图

ComfyUI 默认端口: 8188
API: POST /prompt → 提交工作流
     GET /history/{prompt_id} → 获取结果

工作流文件放在项目 comfyui_workflows/ 目录下
"""
import asyncio
import json
import os
import uuid
import requests
import time
from pathlib import Path
from config import get_settings

def _cfg():
    from config import get_settings
    return get_settings()

def _comfy_url():
    return _cfg().comfyui_url

def _comfy_output_dir():
    return Path(_cfg().comfyui_install_dir) / "ComfyUI" / "output"


def _get_images_dir(product_id: int) -> Path:
    """获取商品图片目录"""
    settings = get_settings()
    d = Path(settings.image_dir) / str(product_id)
    d.mkdir(parents=True, exist_ok=True)
    return d


def _get_workflow(style: str, positive_prompt: str) -> dict:
    """加载 workflow 文件，替换 positive prompt 和 seed"""
    # api_server/utils/ → api_server/ → api_server/comfyui_workflows/
    base = Path(__file__).resolve().parent.parent  # api_server/
    workflow_file = base / "comfyui_workflows" / f"{style}.json"

    if not workflow_file.exists():
        workflow_file = base / "comfyui_workflows" / "white_bg.json"

    with open(workflow_file, "r", encoding="utf-8") as f:
        workflow = json.load(f)

    # 替换 positive prompt 和 seed
    # 找到 positive (ID较小或文本不含 negative 关键词) 的 CLIPTextEncode
    encode_nodes = [(nid, n) for nid, n in workflow.items() if n["class_type"] == "CLIPTextEncode"]
    for nid, node in encode_nodes:
        text = node["inputs"].get("text", "").lower()
        is_negative = any(w in text for w in ["ugly", "blurry", "low quality", "deformed", "bad anatomy"])
        if not is_negative:
            node["inputs"]["text"] = f"{positive_prompt}, product photography, studio lighting, 8k, high resolution"

    for node_id, node in workflow.items():
        if node["class_type"] == "KSampler":
            node["inputs"]["seed"] = int(time.time() * 1000) % 2147483647

    return workflow


def _default_workflow(prompt: str, style: str) -> dict:
    """默认 ComfyUI workflow — txt2img 基础流程"""
    # 这是一个最小化的 ComfyUI API workflow
    # 节点 ID 需要匹配你 ComfyUI 中的实际节点
    neg_prompts = {
        "white_bg": "ugly, blurry, low quality, text, watermark, logo, messy background, dark, shadow on face",
        "lifestyle": "ugly, blurry, low quality, text, watermark, logo, deformed, bad anatomy",
        "multi_angle": "ugly, blurry, low quality, text, watermark, logo",
    }
    negative = neg_prompts.get(style, neg_prompts["white_bg"])

    style_prompts = {
        "white_bg": "product photography, pure white background, studio lighting, clean, professional, e-commerce, 8k, high resolution",
        "lifestyle": "lifestyle photography, natural lighting, in use, real environment, modern, professional, 8k",
        "multi_angle": "product photography, multiple views, front view, side view, top view, white background, studio, 8k",
    }
    style_prompt = style_prompts.get(style, style_prompts["white_bg"])

    full_prompt = f"{prompt}, {style_prompt}"

    # 标准 ComfyUI API workflow 结构
    return {
        "3": {
            "class_type": "KSampler",
            "inputs": {
                "seed": int(time.time() * 1000) % 2147483647,
                "steps": 25,
                "cfg": 7.5,
                "sampler_name": "euler_ancestral",
                "scheduler": "normal",
                "denoise": 1,
                "model": ["4", 0],
                "positive": ["6", 0],
                "negative": ["7", 0],
                "latent_image": ["5", 0],
            },
        },
        "4": {
            "class_type": "CheckpointLoaderSimple",
            "inputs": {"ckpt_name": "realisticVisionV51_v51VAE.safetensors"},
        },
        "5": {
            "class_type": "EmptyLatentImage",
            "inputs": {"width": 768, "height": 768, "batch_size": 1},
        },
        "6": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": full_prompt, "clip": ["4", 1]},
        },
        "7": {
            "class_type": "CLIPTextEncode",
            "inputs": {"text": negative, "clip": ["4", 1]},
        },
        "8": {
            "class_type": "VAEDecode",
            "inputs": {"samples": ["3", 0], "vae": ["4", 2]},
        },
        "9": {
            "class_type": "SaveImage",
            "inputs": {"filename_prefix": "cross_border", "images": ["8", 0]},
        },
    }


async def generate_product_image(product: dict, prompt: str, style: str = "white_bg") -> dict:
    """
    用 ComfyUI 为商品生成图片
    返回 {"images": ["path/to/img1.png", ...]}
    """
    product_id = product.get("id", 0)

    # 检查 ComfyUI 是否在线
    try:
        r = requests.get(f"{_comfy_url()}/system_stats", timeout=5)
        if r.status_code != 200:
            raise RuntimeError("ComfyUI 未启动")
    except requests.ConnectionError:
        raise RuntimeError(f"无法连接 ComfyUI ({_comfy_url()})，请确认 ComfyUI 已启动")

    # 构建 workflow
    workflow = _get_workflow(style, prompt)

    # 提交 prompt
    payload = {"prompt": workflow, "client_id": f"cross_border_{product_id}"}
    r = requests.post(f"{_comfy_url()}/prompt", json=payload, timeout=30)
    if r.status_code != 200:
        raise RuntimeError(f"ComfyUI 提交失败: {r.text[:300]}")

    resp_data = r.json()
    if resp_data.get("node_errors"):
        err = resp_data["node_errors"]
        raise RuntimeError(f"ComfyUI workflow 错误: {json.dumps(err, ensure_ascii=False)[:300]}")

    prompt_id = resp_data.get("prompt_id")
    if not prompt_id:
        raise RuntimeError("ComfyUI 未返回 prompt_id")

    # 轮询等待生成完成
    result_images = []
    max_wait = 120
    waited = 0
    while waited < max_wait:
        await asyncio.sleep(2)
        waited += 2
        try:
            history_r = requests.get(f"{_comfy_url()}/history/{prompt_id}", timeout=10)
            if history_r.status_code != 200:
                continue
            history = history_r.json()
            if prompt_id not in history:
                continue

            outputs = history[prompt_id].get("outputs", {})
            for node_id, output in outputs.items():
                for img in output.get("images", []):
                    filename = img.get("filename", "")
                    subfolder = img.get("subfolder", "") or ""
                    img_type = img.get("type", "output")

                    # 生成图片在 ComfyUI output 目录
                    comfy_output = _comfy_output_dir() / (subfolder or "") / filename
                    # 复制到项目 images 目录
                    import shutil
                    dest_dir = _get_images_dir(product_id)
                    dest_name = f"gen_{style}_{uuid.uuid4().hex[:8]}.png"
                    dest_path = dest_dir / dest_name
                    if comfy_output.exists():
                        shutil.copy2(str(comfy_output), str(dest_path))
                        result_images.append(str(dest_path))

            if result_images:
                break
        except Exception:
            continue

    if not result_images:
        raise RuntimeError(f"ComfyUI 生成超时 ({max_wait}s) 或未产出图片")

    return {"images": result_images, "prompt_id": prompt_id, "style": style}


def health_check() -> dict:
    """检查 ComfyUI 状态"""
    try:
        r = requests.get(f"{_comfy_url()}/system_stats", timeout=5)
        if r.status_code == 200:
            data = r.json()
            return {
                "online": True,
                "system": data.get("system", {}),
                "device": data.get("devices", [{}])[0].get("name", "unknown"),
            }
    except Exception as e:
        pass
    return {"online": False}
