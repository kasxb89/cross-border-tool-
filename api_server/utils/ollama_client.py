"""Ollama 本地模型 API 客户端"""

import base64
import io
import json
import time
from typing import Optional

import requests
from PIL import Image

from config import get_settings


class OllamaUnavailableError(Exception):
    """Ollama 服务不可用"""
    pass


class OllamaResponseError(Exception):
    """Ollama 返回异常"""
    pass


def _encode_image_to_base64(image_path: str) -> str | None:
    """将图片 resize 后编码为 base64 字符串，无效图片返回 None"""
    with open(image_path, "rb") as f:
        raw = f.read()
    # 跳过 SVG / 非图片文件
    if raw[:4] == b"<svg" or raw[:5] == b"<?xml":
        return None
    try:
        img = Image.open(io.BytesIO(raw)).convert("RGB")
    except Exception:
        return None
    # 最长边 800px
    w, h = img.size
    if max(w, h) > 800:
        ratio = 800 / max(w, h)
        img = img.resize((int(w * ratio), int(h * ratio)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def check_ollama_available() -> bool:
    """检查 Ollama 服务是否可用"""
    settings = get_settings()
    try:
        resp = requests.get(
            f"{settings.ollama_base_url}/api/tags",
            timeout=5,
        )
        return resp.status_code == 200
    except requests.RequestException:
        return False


def call_ollama_chat(
    model: str,
    messages: list,
    images_base64: Optional[list[str]] = None,
    temperature: float = 0.3,
    max_tokens: int = 1024,
) -> dict:
    """
    调用 Ollama chat API

    Args:
        model: 模型名
        messages: 消息列表（不含图片）
        images_base64: base64 编码的图片列表，会注入到最后一条 user message
        temperature: 温度
        max_tokens: 最大 token 数

    Returns: {"model": str, "content": str, "raw": dict}
    """
    settings = get_settings()

    # 构造包含图片的消息
    if images_base64:
        user_msg = messages[-1].copy()
        user_msg["images"] = images_base64
        messages = messages[:-1] + [user_msg]

    payload = {
        "model": model,
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": temperature,
            "num_predict": max_tokens,
        },
    }

    last_error = None
    for attempt in range(settings.ollama_max_retries + 1):
        try:
            resp = requests.post(
                f"{settings.ollama_base_url}/api/chat",
                json=payload,
                timeout=settings.ollama_timeout,
            )
            if resp.status_code != 200:
                raise OllamaResponseError(f"Ollama API 返回 {resp.status_code}: {resp.text[:300]}")

            data = resp.json()
            return {
                "model": data.get("model", model),
                "content": data["message"]["content"],
                "raw": data,
            }
        except requests.RequestException as e:
            last_error = e
            if attempt < settings.ollama_max_retries:
                time.sleep(2 ** attempt)
        except (KeyError, json.JSONDecodeError) as e:
            last_error = e
            if attempt < settings.ollama_max_retries:
                time.sleep(2 ** attempt)

    if isinstance(last_error, requests.RequestException):
        raise OllamaUnavailableError(f"Ollama 连接失败: {last_error}")
    raise OllamaResponseError(f"Ollama 返回异常: {last_error}")


def _parse_json_content(content: str, default: dict | None = None) -> dict:
    """从模型输出中提取 JSON"""
    import re

    # 去掉 markdown 代码块
    cleaned = content.strip()
    if cleaned.startswith("```"):
        parts = cleaned.split("```")
        if len(parts) >= 2:
            cleaned = parts[1]
            if cleaned.startswith("json"):
                cleaned = cleaned[4:]

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        m = re.search(r'\{.*\}', cleaned, re.DOTALL)
        if m:
            try:
                return json.loads(m.group())
            except json.JSONDecodeError:
                pass

    if default is not None:
        return default
    raise OllamaResponseError(f"无法解析 JSON 输出: {content[:300]}")


def describe_product_images(
    image_paths: list[str],
    model: Optional[str] = None,
) -> dict:
    """
    使用视觉模型描述商品图片，生成 eBay 英文标题、卖点和描述

    Returns:
        {"title": str, "bullet_points": [str, ...], "description": str}
    """
    settings = get_settings()
    vision_model = model or settings.ollama_vision_model

    images_b64 = [b for p in image_paths if (b := _encode_image_to_base64(p)) is not None]

    prompt = """You are an eBay product listing expert. Look at these product images CAREFULLY and generate an eBay-ready English listing.

Return ONLY a JSON object (no markdown, no explanation) with these fields:
{
  "title": "Compelling eBay title (max 80 characters, include key specs like weight/size/material)",
  "bullet_points": [
    "Bullet 1: Most important feature with specific detail (size, weight, material)",
    "Bullet 2: Another specific feature or spec visible in the images",
    "Bullet 3: Use case or benefit that can be REASONABLY inferred from the product type",
    "Bullet 4: Packaging details or what's included (describe what you SEE)",
    "Bullet 5: Target user or application scenario"
  ],
  "description": "A complete, SEO-friendly product description paragraph (100-200 words) describing the product, its features, benefits, and ideal use cases. Use natural English."
}

CRITICAL RULES — violations will cause the listing to be rejected:
1. BE SPECIFIC: don't say "high quality" — say "made of 304 stainless steel" or "weighs 250 grams"
2. READ VISIBLE TEXT: If the product package has Chinese text, try to read it — it may contain brand name, weight (克/g), ingredients, origin (产地), or certifications
3. NEVER INVENT CERTIFICATIONS: Do NOT claim "organic", "non-GMO", "FDA approved", "CE certified", "ISO", "BPA-free", "eco-friendly" or ANY certification unless you can clearly SEE the certification logo/text on the product or package
4. WHAT YOU SEE vs WHAT YOU GUESS: If you're not sure about a spec, describe what you SEE ("red berries in a sealed jar") rather than guessing ("premium organic goji berries")
5. TITLE must be under 80 characters — count them!
6. Every bullet point must describe a DIFFERENT aspect (don't repeat the same feature twice)
7. EXTRACT MEASUREMENTS: If the package says "250g" or "500ml" or "10pcs", include that exact number
8. DESCRIBE THE PACKAGING: jar, pouch, box, blister pack, etc. — this matters for eBay buyers"""

    messages = [
        {"role": "system", "content": "You are an expert eBay listing writer. Always return valid JSON only."},
        {"role": "user", "content": prompt},
    ]

    result = call_ollama_chat(vision_model, messages, images_base64=images_b64, temperature=0.4, max_tokens=1024)
    parsed = _parse_json_content(result["content"])

    return {
        "title": parsed.get("title", ""),
        "bullet_points": parsed.get("bullet_points", []),
        "description": parsed.get("description", ""),
        "_ollama_model": result["model"],
        "_ollama_raw": result["raw"],
    }


def assess_image_quality(
    image_paths: list[str],
    model: Optional[str] = None,
) -> dict:
    """
    评估商品图片质量

    Returns:
        {
            "overall_score": 1-10,
            "checks": {
                "clarity": {"score": int, "note": str},
                "lighting": {"score": int, "note": str},
                "angles": {"score": int, "note": str},
                "background": {"score": int, "note": str},
                "completeness": {"score": int, "note": str}
            },
            "issues": [str, ...],
            "recommendations": [str, ...]
        }
    """
    settings = get_settings()
    vision_model = model or settings.ollama_vision_model

    images_b64 = [b for p in image_paths if (b := _encode_image_to_base64(p)) is not None]

    prompt = f"""You are a product photography quality inspector for eBay listings. Review these {len(image_paths)} product images.

Return ONLY a JSON object with this structure:
{{
  "overall_score": <1-10>,
  "checks": {{
    "clarity": {{"score": <1-10>, "note": "<brief note>"}},
    "lighting": {{"score": <1-10>, "note": "<brief note>"}},
    "angles": {{"score": <1-10>, "note": "<brief note>"}},
    "background": {{"score": <1-10>, "note": "<brief note>"}},
    "completeness": {{"score": <1-10>, "note": "<brief note, does it show all important parts?>"}}
  }},
  "issues": ["<specific issue>"],
  "recommendations": ["<actionable fix>"]
}}

eBay quality standards:
- clarity: sharp, no blur, details visible
- lighting: even, no harsh shadows or overexposure
- angles: multiple views (front/back/side/detail), at least 3 different angles
- background: clean, preferably white/neutral
- completeness: shows all parts, size reference, packaging if applicable

Be honest and specific. If any check is low, explain exactly why."""

    messages = [
        {"role": "system", "content": "You are a product photography quality inspector. Always return valid JSON only."},
        {"role": "user", "content": prompt},
    ]

    result = call_ollama_chat(vision_model, messages, images_base64=images_b64, temperature=0.2, max_tokens=800)
    parsed = _parse_json_content(result["content"])

    return {
        "overall_score": parsed.get("overall_score", 5),
        "checks": parsed.get("checks", {}),
        "issues": parsed.get("issues", []),
        "recommendations": parsed.get("recommendations", []),
        "_ollama_model": result["model"],
        "_ollama_raw": result["raw"],
    }


def classify_product_category(
    image_paths: list[str],
    model: Optional[str] = None,
) -> dict:
    """
    根据图片识别 eBay 品类

    Returns:
        {
            "primary_category": str,
            "secondary_category": str,
            "confidence": float (0-1),
            "ebay_category_id_suggestion": str,
            "keywords": [str, ...]
        }
    """
    settings = get_settings()
    vision_model = model or settings.ollama_vision_model

    images_b64 = [b for p in image_paths if (b := _encode_image_to_base64(p)) is not None]

    prompt = """You are an eBay category specialist. Look at these product images and identify the most appropriate eBay category.

Return ONLY a JSON object:
{
  "primary_category": "Main eBay category (e.g., 'Home & Garden > Kitchen Tools')",
  "secondary_category": "Alternative category if applicable",
  "confidence": <0.0-1.0>,
  "ebay_category_id_suggestion": "Best guess at eBay category ID path (e.g., '20625 > 43720')",
  "keywords": ["keyword1", "keyword2", "keyword3", "keyword4", "keyword5"]
}

Be precise. The primary and secondary categories must be different. Keywords should help buyers find this item."""

    messages = [
        {"role": "system", "content": "You are an eBay category expert. Always return valid JSON only."},
        {"role": "user", "content": prompt},
    ]

    result = call_ollama_chat(vision_model, messages, images_base64=images_b64, temperature=0.3, max_tokens=600)
    parsed = _parse_json_content(result["content"])

    return {
        "primary_category": parsed.get("primary_category", ""),
        "secondary_category": parsed.get("secondary_category", ""),
        "confidence": parsed.get("confidence", 0.5),
        "ebay_category_id_suggestion": parsed.get("ebay_category_id_suggestion", ""),
        "keywords": parsed.get("keywords", []),
        "_ollama_model": result["model"],
        "_ollama_raw": result["raw"],
    }


def ollama_pricing_analysis(
    product_info: dict,
    model: Optional[str] = None,
) -> dict:
    """
    使用 Ollama 文本模型进行定价分析（纯文本，无图片）

    Returns:
        {"suggested_price_usd": float, "estimated_profit_cny": float, "cost_breakdown": dict, "analysis": str}
    """
    settings = get_settings()
    text_model = model or settings.ollama_text_model
    cost_price = float(product_info.get("price_min", 10) or 10)

    prompt = f"""你是跨境电商定价专家。根据以下1688商品信息，计算eBay美国站建议售价（美元）。

成本结构：
- 商品进货成本：¥{cost_price}/件
- 预估物流费：¥{settings.shipping_cost_cny}/件
- eBay佣金：{settings.ebay_commission_rate*100}%
- PayPal手续费：{settings.paypal_rate*100}% + ${settings.paypal_fixed_fee_usd}
- 目标净利润率：{settings.target_profit_margin*100}%

商品信息：
- 品名：{product_info.get('title', '')}
- 1688价格区间：¥{product_info.get('price_min', '?')} - ¥{product_info.get('price_max', '?')}
- 最小起批量：{product_info.get('min_order', '?')}

请返回纯JSON（不要markdown代码块）：
{{"suggested_price_usd": 数字, "estimated_profit_cny": 数字, "cost_breakdown": {{"进货成本": 数字, "物流费": 数字, "eBay佣金": 数字, "PayPal手续费": 数字, "净利润": 数字}}, "analysis": "简单分析"}}"""

    messages = [
        {"role": "system", "content": "你是跨境电商定价专家。只返回纯JSON，不要markdown代码块。"},
        {"role": "user", "content": prompt},
    ]

    result = call_ollama_chat(text_model, messages, temperature=0.2, max_tokens=600)
    parsed = _parse_json_content(result["content"])

    return {
        "model": result["model"],
        "raw_response": result["raw"],
        "parsed": {
            "suggested_price_usd": parsed.get("suggested_price_usd", 0),
            "estimated_profit_cny": parsed.get("estimated_profit_cny", 0),
            "cost_breakdown": parsed.get("cost_breakdown", {}),
            "analysis": parsed.get("analysis", ""),
        },
    }
