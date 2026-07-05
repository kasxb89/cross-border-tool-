"""
3080 模型客户端 — 通过 Tailscale 中继调用，OpenAI 兼容格式
使用 curl subprocess（Python SSL 库和 Tailscale 不兼容）
所有配置从 config/.env 读取，不硬编码

模型：
  qwen2.5-vl-7b-awq  — 视觉语言（图片+文本）
  holo3-35b-local     — 大语言（复杂推理）

工具：
  PaddleOCR-VL — 视觉 OCR（读图片中的中文）
  OmniParser   — UI 截图解析
  MinerU       — PDF/文档解析
"""
import base64
import io
import json
import subprocess
import tempfile
import os
from PIL import Image
from config import get_settings


def _cfg():
    """获取 3080 配置（每次调用可跟随 config 变更）"""
    s = get_settings()
    return s.dzs3080_base_url, s.dzs3080_api_key, s.dzs3080_vision_model, s.dzs3080_text_model


def _curl(method: str, path: str, body: dict | None = None, timeout: int = 120) -> dict:
    """通过 curl -k 调用 3080 API，返回 JSON"""
    base_url, api_key, _, _ = _cfg()
    url = f"{base_url}{path}"
    cmd = [
        "curl", "-k", "-s", "--connect-timeout", "10", "--max-time", str(timeout),
        "-H", f"Authorization: Bearer {api_key}",
        "-H", "Content-Type: application/json",
    ]
    if method == "POST" and body:
        # 写入临时文件避免 Windows 命令行转义问题
        tf = tempfile.NamedTemporaryFile(mode="w", suffix=".json", delete=False, encoding="utf-8")
        json.dump(body, tf, ensure_ascii=False)
        tf.close()
        cmd += ["-X", "POST", "-d", f"@{tf.name}"]
    elif method == "POST":
        cmd += ["-X", "POST"]
    cmd.append(url)

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + 15, encoding="utf-8", errors="replace")
    finally:
        if method == "POST" and body and os.path.exists(tf.name):
            os.unlink(tf.name)

    if result.returncode != 0:
        raise RuntimeError(f"curl error {result.returncode}: {result.stderr[:300]}")
    if not result.stdout.strip():
        raise RuntimeError("empty response from 3080")
    return json.loads(result.stdout)


def _curl_multipart(path: str, file_path: str, timeout: int = 60) -> dict:
    """curl -F 上传文件"""
    base_url, api_key, _, _ = _cfg()
    url = f"{base_url}{path}"
    cmd = [
        "curl", "-k", "-s", "--connect-timeout", "10", "--max-time", str(timeout),
        "-H", f"Authorization: Bearer {api_key}",
        "-F", f"file=@{file_path}",
        url,
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout + 15, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        raise RuntimeError(f"curl error {result.returncode}: {result.stderr[:300]}")
    if not result.stdout.strip():
        raise RuntimeError("empty response from 3080")
    return json.loads(result.stdout)


def _encode_image_b64(image_path: str, max_size: int = 1024) -> str | None:
    """将图片编码为 base64 data URL"""
    with open(image_path, "rb") as f:
        raw = f.read()
    if raw[:4] == b"<svg" or raw[:5] == b"<?xml":
        return None
    try:
        img = Image.open(io.BytesIO(raw)).convert("RGB")
    except Exception:
        return None
    w, h = img.size
    if max(w, h) > max_size:
        ratio = max_size / max(w, h)
        img = img.resize((int(w * ratio), int(h * ratio)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    b64 = base64.b64encode(buf.getvalue()).decode("utf-8")
    return f"data:image/jpeg;base64,{b64}"


# ====== 视觉模型 ======

async def describe_images(image_paths: list[str]) -> dict:
    """qwen2.5-vl-7b 看图生成 eBay 英文标题/卖点/描述"""
    images_b64 = [b for p in image_paths if (b := _encode_image_b64(p)) is not None]

    content_parts = [{"type": "text", "text": """You are an eBay product listing expert. Look at these product images and generate an eBay-ready English listing.

Return ONLY a JSON object:
{
  "title": "eBay title (max 80 chars, include key specs)",
  "bullet_points": ["5 bullet points with specific details"],
  "description": "SEO-friendly product description (100-200 words)"
}

RULES:
- Read visible text on packaging (Chinese OK — translate to English specs)
- Include weight, size, quantity if visible
- NEVER invent certifications (organic, FDA, non-GMO) unless CLEARLY visible"""}]

    for b64 in images_b64:
        content_parts.append({"type": "image_url", "image_url": {"url": b64}})

    messages = [
        {"role": "system", "content": "You are an expert eBay listing writer. Return valid JSON only."},
        {"role": "user", "content": content_parts},
    ]

    body = {"model": _cfg()[2], "messages": messages, "temperature": 0.4, "max_tokens": 1024}
    result = _curl("POST", "/v1/chat/completions", body, timeout=120)
    parsed = _parse_json(result["choices"][0]["message"]["content"])

    return {
        "title": parsed.get("title", ""),
        "bullet_points": parsed.get("bullet_points", []),
        "description": parsed.get("description", ""),
        "_model": result.get("model", _cfg()[2]),
    }


async def assess_image_quality(image_paths: list[str]) -> dict:
    """qwen2.5-vl-7b 评估商品图片质量"""
    images_b64 = [b for p in image_paths if (b := _encode_image_b64(p)) is not None]

    prompt = f"""Review these {len(image_paths)} product images for eBay listing quality.

Return ONLY JSON:
{{
  "overall_score": 1-10,
  "checks": {{
    "clarity": {{"score": 1-10, "note": "brief"}},
    "lighting": {{"score": 1-10, "note": "brief"}},
    "angles": {{"score": 1-10, "note": "brief"}},
    "background": {{"score": 1-10, "note": "brief"}},
    "completeness": {{"score": 1-10, "note": "brief"}}
  }},
  "issues": ["specific issues"],
  "recommendations": ["actionable fixes"]
}}"""

    content_parts = [{"type": "text", "text": prompt}]
    for b64 in images_b64:
        content_parts.append({"type": "image_url", "image_url": {"url": b64}})

    messages = [
        {"role": "system", "content": "You are a product photography quality inspector. Return valid JSON only."},
        {"role": "user", "content": content_parts},
    ]

    body = {"model": _cfg()[2], "messages": messages, "temperature": 0.2, "max_tokens": 800}
    result = _curl("POST", "/v1/chat/completions", body)
    parsed = _parse_json(result["choices"][0]["message"]["content"])

    return {
        "overall_score": parsed.get("overall_score", 5),
        "checks": parsed.get("checks", {}),
        "issues": parsed.get("issues", []),
        "recommendations": parsed.get("recommendations", []),
        "_model": result.get("model", _cfg()[2]),
    }


async def classify_product_category(image_paths: list[str]) -> dict:
    """qwen2.5-vl-7b 根据图片识别 eBay 品类"""
    images_b64 = [b for p in image_paths if (b := _encode_image_b64(p)) is not None]

    prompt = """Identify the most appropriate eBay category for this product.
Return ONLY JSON:
{
  "primary_category": "Main eBay category",
  "secondary_category": "Alternative category",
  "confidence": 0.0-1.0,
  "ebay_category_id_suggestion": "eBay category ID path",
  "keywords": ["keyword1", "keyword2", ...]
}"""

    content_parts = [{"type": "text", "text": prompt}]
    for b64 in images_b64:
        content_parts.append({"type": "image_url", "image_url": {"url": b64}})

    messages = [
        {"role": "system", "content": "You are an eBay category expert. Return valid JSON only."},
        {"role": "user", "content": content_parts},
    ]

    body = {"model": _cfg()[2], "messages": messages, "temperature": 0.3, "max_tokens": 600}
    result = _curl("POST", "/v1/chat/completions", body)
    parsed = _parse_json(result["choices"][0]["message"]["content"])

    return {
        "primary_category": parsed.get("primary_category", ""),
        "secondary_category": parsed.get("secondary_category", ""),
        "confidence": parsed.get("confidence", 0.5),
        "ebay_category_id_suggestion": parsed.get("ebay_category_id_suggestion", ""),
        "keywords": parsed.get("keywords", []),
        "_model": result.get("model", _cfg()[2]),
    }


# ====== 文本模型 ======

async def copy_rewrite(prompt: str, content_type: str, platform: str, lang: str,
                       temperature: float = 0.7, max_tokens: int = 1024) -> str:
    """holo3-35b 文案改写 — 返回纯文本结果"""
    system_msgs = {
        "title": f"You are an expert {platform} title writer. Write in {lang}. Return ONLY the title, no explanation.",
        "bullets": f"You are an expert {platform} listing writer. Write in {lang}. Return ONLY bullet points, one per line, starting with •.",
        "description": f"You are an expert {platform} product description writer. Write in {lang}. Return ONLY the description, use HTML tags.",
        "full": f"You are an expert {platform} listing creator. Write in {lang}. Return a complete listing with Title, Bullets, Description sections.",
    }
    system_msg = system_msgs.get(content_type, system_msgs["title"])

    messages = [
        {"role": "system", "content": system_msg},
        {"role": "user", "content": prompt},
    ]
    body = {"model": _cfg()[3], "messages": messages, "temperature": temperature, "max_tokens": max_tokens}
    result = _curl("POST", "/v1/chat/completions", body)
    return result["choices"][0]["message"]["content"].strip()


# ====== 文本模型（原有） ======

async def pricing_analysis(product_info: dict) -> dict:
    """holo3-35b 定价分析"""
    settings = get_settings()
    cost_price = float(product_info.get("price_min", 10) or 10)

    # 直接用 Python 计算定价，不用 AI 做数学
    exchange_rate = 7.25
    duty_rate = settings.us_import_duty_rate or 0.175
    domestic = settings.shipping_domestic_cny
    intl_shipping = settings.shipping_to_us_cny
    ebay_rate = settings.ebay_commission_rate or 0.127
    ebay_fixed = settings.ebay_per_order_fee_usd or 0.40
    pp_rate = settings.paypal_rate or 0.044
    pp_fixed = settings.paypal_fixed_fee_usd or 0.30
    pp_fx = settings.paypal_fx_markup or 0.03
    target_margin = settings.target_profit_margin or 0.25

    # 成本合计（人民币）
    total_cost_cny = cost_price + domestic + intl_shipping
    # 关税（按成本计算）
    duty_cny = cost_price * duty_rate
    total_cost_with_duty = total_cost_cny + duty_cny

    # 利润目标 = 总成本 * 利润率
    target_profit_cny = total_cost_with_duty * target_margin

    # 需要从售价中收回的钱（人民币）
    needed_cny = total_cost_with_duty + target_profit_cny
    # 转换成美元
    needed_usd_before_fees = needed_cny / exchange_rate

    # eBay + PayPal + 汇率加价 合计约 (ebay_rate + pp_rate + pp_fx)
    total_fee_rate = ebay_rate + pp_rate + pp_fx
    # 建议售价 = (needed + fixed_fees) / (1 - total_fee_rate)
    fixed_fees_usd = ebay_fixed + pp_fixed
    suggested_price_usd = (needed_usd_before_fees + fixed_fees_usd) / (1 - total_fee_rate)

    # 反向计算实际费用
    ebay_fee = suggested_price_usd * ebay_rate + ebay_fixed
    pp_fee = suggested_price_usd * pp_rate + pp_fixed
    fx_loss = suggested_price_usd * pp_fx
    total_fees_usd = ebay_fee + pp_fee + fx_loss

    # 净利润（人民币）
    revenue_usd = suggested_price_usd - total_fees_usd
    revenue_cny = revenue_usd * exchange_rate
    profit_cny = revenue_cny - total_cost_with_duty

    # 让 AI 给个简短分析
    try:
        analysis_prompt = f"""This product costs ¥{cost_price}. Suggested price ${suggested_price_usd:.2f} with profit ¥{profit_cny:.0f}. Write a 1-sentence pricing analysis in Chinese."""
        body = {"model": _cfg()[3], "messages": [{"role":"user","content":analysis_prompt}], "temperature":0.3, "max_tokens":60}
        result = _curl("POST", "/v1/chat/completions", body)
        analysis = result["choices"][0]["message"]["content"].strip()[:100]
    except Exception:
        analysis = f"建议售价${suggested_price_usd:.2f}，预估利润¥{profit_cny:.0f}"

    return {
        "model": _cfg()[3],
        "parsed": {
            "suggested_price_usd": round(suggested_price_usd, 2),
            "estimated_profit_cny": round(profit_cny, 2),
            "cost_breakdown": {
                "进货成本": round(cost_price, 2),
                "国内运费": round(domestic, 2),
                "中美头程": round(intl_shipping, 2),
                "美国关税": round(duty_cny, 2),
                "eBay成交费": round(ebay_fee, 2),
                "PayPal手续费": round(pp_fee, 2),
                "汇率加价": round(fx_loss, 2),
                "净利润": round(profit_cny, 2),
            },
            "analysis": analysis,
        },
    }

async def review_content(original: dict, product_title: str = "") -> dict:
    """holo3-35b 审核英文描述质量"""
    prompt = f"""Review this eBay listing. Rate quality and fix issues.

Original 1688 title (Chinese): {product_title}

AI listing:
- Title: {original.get('title', '')}
- Bullets: {json.dumps(original.get('bullet_points', []), ensure_ascii=False)}
- Description: {original.get('description', '')}

Return ONLY JSON:
{{"review_score":1-10,"review_notes":["note"],"changes_made":["change"],"final":{{"title":"<80 chars","bullet_points":["5 items"],"description":"improved"}}}}

Check: accuracy (no invented certs), English quality, SEO, specificity."""

    messages = [
        {"role": "system", "content": "You are an eBay listing reviewer. Return valid JSON only."},
        {"role": "user", "content": prompt},
    ]

    body = {"model": _cfg()[3], "messages": messages, "temperature": 0.2, "max_tokens": 800}
    result = _curl("POST", "/v1/chat/completions", body)
    parsed = _parse_json(result["choices"][0]["message"]["content"])

    return {
        "review_score": parsed.get("review_score", 7),
        "review_notes": parsed.get("review_notes", []),
        "changes_made": parsed.get("changes_made", []),
        "final": parsed.get("final", original),
    }


async def review_pricing(pricing_output: dict, product_info: dict) -> dict:
    """holo3-35b 审核定价结果"""
    prompt = f"""验证以下eBay定价是否合理。

商品：{product_info.get('title','')}，1688价格¥{product_info.get('price_min','?')}-¥{product_info.get('price_max','?')}

定价结果：建议售价${pricing_output.get('parsed',{}).get('suggested_price_usd','?')}，预估利润¥{pricing_output.get('parsed',{}).get('estimated_profit_cny','?')}

返回纯JSON：{{"verified":true/false,"confidence":0.0-1.0,"issues":["问题"],"adjusted_price_usd":数字(如需调整),"adjustment_reason":"原因"}}"""

    messages = [
        {"role": "system", "content": "你是电商定价审核专家。只返回纯JSON。"},
        {"role": "user", "content": prompt},
    ]

    body = {"model": _cfg()[3], "messages": messages, "temperature": 0.1, "max_tokens": 400}
    result = _curl("POST", "/v1/chat/completions", body)
    parsed = _parse_json(result["choices"][0]["message"]["content"])

    return {"verified": parsed.get("verified", True), "confidence": parsed.get("confidence", 0.7),
            "issues": parsed.get("issues", []), "adjusted_price_usd": parsed.get("adjusted_price_usd"),
            "adjustment_reason": parsed.get("adjustment_reason", "")}


# ====== OCR 工具 ======

async def ocr_read_image(image_path: str) -> str:
    """
    PaddleOCR-VL 读取 1688 商品图片中的中文文字
    返回提取的文字内容（纯文本）
    """
    try:
        result = _curl_multipart("/paddleocr-vl/ocr", image_path, timeout=60)
        # 尝试提取文字
        if isinstance(result, dict):
            texts = []
            if "text" in result:
                texts.append(str(result["text"]))
            if "results" in result:
                for r in result["results"]:
                    if isinstance(r, dict) and "text" in r:
                        texts.append(r["text"])
                    elif isinstance(r, str):
                        texts.append(r)
            if "data" in result:
                data = result["data"]
                if isinstance(data, list):
                    for d in data:
                        if isinstance(d, dict) and "text" in d:
                            texts.append(d["text"])
            return " ".join(texts) if texts else json.dumps(result, ensure_ascii=False)
        if isinstance(result, list):
            texts = []
            for r in result:
                if isinstance(r, dict) and "text" in r:
                    texts.append(r["text"])
                elif isinstance(r, str):
                    texts.append(r)
            return " ".join(texts)
        return json.dumps(result, ensure_ascii=False)
    except Exception as e:
        return f"[OCR failed: {e}]"


async def ocr_batch(image_paths: list[str]) -> str:
    """批量 OCR，合并所有文字"""
    all_text = []
    for p in image_paths[:5]:  # 最多 5 张
        txt = await ocr_read_image(p)
        if txt and not txt.startswith("[OCR failed"):
            all_text.append(txt)
    return " | ".join(all_text)


# ====== OmniParser ======

async def omniparser_analyze(screenshot_path: str) -> dict:
    """
    OmniParser 解析 1688 页面截图，识别可点击元素
    返回：按钮、链接、输入框等 UI 元素的位置和标签
    """
    return _curl_multipart("/omniparser/parse", screenshot_path, timeout=60)


async def omniparser_find_elements(screenshot_path: str, element_type: str = "all") -> list[dict]:
    """
    用 OmniParser 找特定类型的 UI 元素，返回简化结构化列表
    element_type: "button" | "link" | "input" | "card" | "all"
    """
    result = await omniparser_analyze(screenshot_path)

    elements = []
    # OmniParser 返回格式可能是 {"elements": [...]} 或 [{...}]
    items = result.get("elements", result.get("data", result))
    if isinstance(items, dict):
        items = items.get("elements", [])
    if not isinstance(items, list):
        return elements

    for el in items:
        if not isinstance(el, dict):
            continue
        etype = str(el.get("type", el.get("element_type", ""))).lower()
        label = el.get("label", el.get("text", el.get("content", "")))

        if element_type == "all" or element_type.lower() in etype:
            elements.append({
                "type": etype,
                "label": str(label)[:100],
                "bbox": el.get("bbox", el.get("box", [])),
                "confidence": el.get("confidence", el.get("score", 0)),
            })

    return elements


# ====== 辅助 ======

def _parse_json(content: str, default: dict | None = None) -> dict:
    import re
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
    return {"error": f"JSON parse failed: {content[:200]}"}


def health_check() -> dict:
    """检查 3080 中转服务状态"""
    try:
        result = _curl("GET", "/v1/models", timeout=10)
        models = [m["id"] for m in result.get("data", [])]
        return {"online": True, "models": models}
    except Exception as e:
        return {"online": False, "error": str(e)}
