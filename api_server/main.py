import os
import json
import csv
import io
import asyncio
import random
import time
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, HTTPException, Query, BackgroundTasks
from fastapi.responses import StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import requests

from config import get_settings
from database import get_pool, close_pool
import models.product as ProductModel
import models.pricing as PricingModel
import models.listing as ListingModel
import models.credential as CredentialModel

from utils.image_downloader import download_images
from utils.crypto import encrypt, decrypt
from utils.ollama_client import (
    check_ollama_available,
    describe_product_images,
    assess_image_quality,
    classify_product_category,
    ollama_pricing_analysis,
    OllamaUnavailableError,
    OllamaResponseError,
)
from utils.deepseek_reviewer import (
    review_description,
    review_quality_assessment,
    review_category,
    review_pricing,
)
from utils.image_utils import ensure_images_downloaded
import models.ai_content as AIContentModel
import models.debug_session as DebugModel
from utils.screenshot_debugger import (
    analyze_screenshot_with_vision,
    suggest_fix_with_deepseek,
    get_list_screenshots,
)

app = FastAPI(title="跨境电商自动化系统", version="1.0.0")

# --- 启动/关闭 ---

@app.on_event("startup")
async def startup():
    await get_pool()


@app.on_event("shutdown")
async def shutdown():
    await close_pool()


# --- Pydantic Schemas ---

class CredentialCreate(BaseModel):
    name: str
    provider: str
    credential_type: str = "api_key"
    plaintext_value: str
    description: str | None = None


class ProductSearch(BaseModel):
    keyword: str
    page: int = 1


class PricingRequest(BaseModel):
    product_ids: list[int]


class ListingCreate(BaseModel):
    product_id: int
    pricing_id: int | None = None
    listing_title: str | None = None
    listing_price: float | None = None


class ListingExport(BaseModel):
    listing_ids: list[int]


# --- 关键词管理 API ---

# ==== 3080 模型状态 ====

@app.get("/api/3080/status")
async def api_3080_status():
    """检查 3080 中转服务连通性"""
    from utils.remote_ai_client import health_check
    return health_check()

class KeywordPayload(BaseModel):
    keyword: str
    pages: int = 1


@app.get("/api/keywords")
async def api_list_keywords():
    """获取所有关键词（含状态）"""
    import models.keyword as KeywordModel
    return await KeywordModel.all_keywords()


@app.post("/api/keywords")
async def api_add_keyword(payload: KeywordPayload):
    """新增关键词"""
    import models.keyword as KeywordModel
    await KeywordModel.add(payload.keyword, payload.pages)
    return {"success": True, "keyword": payload.keyword}


@app.delete("/api/keywords/{keyword}")
async def api_deactivate_keyword(keyword: str):
    """停用关键词"""
    import models.keyword as KeywordModel
    await KeywordModel.deactivate(keyword)
    return {"success": True, "keyword": keyword}


# --- 浏览器配置 API ---

@app.get("/api/browser/status")
async def api_browser_status():
    """检查浏览器配置和连接状态"""
    from utils.scraper.browser import get_browser_status
    return get_browser_status()


class BrowserConfigPayload(BaseModel):
    chrome_path: str | None = None
    chrome_cdp_port: int | None = None
    chrome_headless: bool | None = None

@app.post("/api/browser/config")
async def api_browser_config(payload: BrowserConfigPayload):
    """更新浏览器配置（写入 .env 文件）"""
    import os
    env_path = os.path.join(os.path.dirname(__file__), ".env")

    # 读现有 .env
    lines = []
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

    updates = {}
    if payload.chrome_path is not None:
        updates["CHROME_PATH"] = payload.chrome_path
    if payload.chrome_cdp_port is not None:
        updates["CHROME_CDP_PORT"] = str(payload.chrome_cdp_port)
    if payload.chrome_headless is not None:
        updates["CHROME_HEADLESS"] = str(payload.chrome_headless).lower()

    # 更新或追加
    for key, val in updates.items():
        found = False
        for i, line in enumerate(lines):
            if line.startswith(key + "="):
                lines[i] = f"{key}={val}\n"
                found = True
                break
        if not found:
            lines.append(f"{key}={val}\n")

    with open(env_path, "w", encoding="utf-8") as f:
        f.writelines(lines)

    return {"success": True, "updates": updates}


# --- 凭证管理 API ---

@app.get("/api/credentials")
async def api_list_credentials(provider: str = None):
    """列出所有凭证（不返回加密值）"""
    import models.credential as CredentialModel
    return await CredentialModel.list_credentials(provider)

class CredentialUpdatePayload(BaseModel):
    plaintext_value: str

@app.put("/api/credentials/{credential_id}")
async def api_update_credential(credential_id: int, payload: CredentialUpdatePayload):
    """更新凭证（重新加密存储）"""
    import models.credential as CredentialModel
    from database import execute
    from utils.crypto import encrypt
    encrypted = encrypt(payload.plaintext_value)
    await execute(
        "UPDATE credentials SET encrypted_value = $1, updated_at = NOW() WHERE id = $2",
        encrypted, credential_id,
    )
    return {"success": True}


# --- 系统配置 API ---

@app.get("/api/system/config")
async def api_system_config():
    """获取完整系统配置"""
    from config import get_settings
    s = get_settings()
    # 检查各 provider 的状态
    import models.credential as CredentialModel
    creds = await CredentialModel.list_credentials()
    cred_map = {c["name"]: bool(c["is_active"]) for c in creds}

    # 检查 3080 连通性
    dzs_online = False
    try:
        from utils.remote_ai_client import health_check
        dzs_status = health_check()
        dzs_online = dzs_status.get("online", False)
    except Exception:
        pass

    return {
        "models": {
            "vision": {"label": "视觉分析", "provider": "3080", "model": s.dzs3080_vision_model, "online": dzs_online},
            "text": {"label": "文本/文案生成", "provider": "3080", "model": s.dzs3080_text_model, "online": dzs_online},
            "pricing": {"label": "定价分析", "provider": "3080", "model": s.dzs3080_text_model, "online": dzs_online},
            "review": {"label": "内容审核", "provider": "deepseek", "model": "deepseek-chat", "online": bool(s.deepseek_api_key and not s.deepseek_api_key.startswith("sk-your-key"))},
            "copy": {"label": "文案改写", "provider": "3080", "model": s.dzs3080_text_model, "online": dzs_online},
        },
        "providers": {
            "dzs3080": {"name": "3080 中继 (qwen2.5-vl + holo3-35b)", "base_url": s.dzs3080_base_url, "has_key": False, "configured": True, "online": dzs_online},
            "deepseek": {"name": "DeepSeek API (审核)", "base_url": s.deepseek_base_url, "has_key": True, "configured": bool(s.deepseek_api_key and not s.deepseek_api_key.startswith("sk-your-key"))},
            "ollama": {"name": "Ollama 本地 (备用)", "base_url": s.ollama_base_url, "has_key": False, "configured": True, "online": False},
            "openai": {"name": "OpenAI (可选)", "base_url": "https://api.openai.com", "has_key": True, "configured": cred_map.get("OpenAI API", False)},
        },
        "tools_3080": {
            "mineru": {"label": "MinerU 文档解析", "enabled": s.dzs3080_mineru_enabled},
            "paddleocr": {"label": "PaddleOCR-VL 文字识别", "enabled": s.dzs3080_paddleocr_enabled},
            "omniparser": {"label": "OmniParser UI解析", "enabled": s.dzs3080_omniparser_enabled},
        },
        "pricing": {
            "shipping_cost_cny": s.shipping_cost_cny,
            "ebay_commission_rate": s.ebay_commission_rate,
            "paypal_rate": s.paypal_rate,
            "paypal_fixed_fee_usd": s.paypal_fixed_fee_usd,
            "target_profit_margin": s.target_profit_margin,
        },
        "scraper": {
            "delay_min": s.scraper_delay_min,
            "delay_max": s.scraper_delay_max,
            "max_retries": s.scraper_max_retries,
        },
        "browser": {
            "chrome_path": s.chrome_path,
            "cdp_port": s.chrome_cdp_port,
            "headless": s.chrome_headless,
        },
    }


class SystemConfigPayload(BaseModel):
    section: str  # "models" | "providers" | "pricing" | "scraper" | "browser"
    key: str
    value: str = ""

@app.post("/api/system/config")
async def api_system_config_update(payload: SystemConfigPayload):
    """更新系统配置（写入 .env）"""
    import os
    env_path = os.path.join(os.path.dirname(__file__), ".env")

    # section.key → ENV_VAR 映射
    env_map = {
        "models.vision": "OLLAMA_VISION_MODEL",
        "models.text": "OLLAMA_TEXT_MODEL",
        "models.pricing": "USE_OLLAMA_FOR_PRICING",
        "providers.ollama": "OLLAMA_BASE_URL",
        "providers.deepseek": "DEEPSEEK_API_KEY",
        "pricing.shipping": "SHIPPING_COST_CNY",
        "pricing.ebay_commission": "EBAY_COMMISSION_RATE",
        "pricing.paypal_rate": "PAYPAL_RATE",
        "pricing.paypal_fixed": "PAYPAL_FIXED_FEE_USD",
        "pricing.target_margin": "TARGET_PROFIT_MARGIN",
        "scraper.delay_min": "SCRAPER_DELAY_MIN",
        "scraper.delay_max": "SCRAPER_DELAY_MAX",
        "scraper.max_retries": "SCRAPER_MAX_RETRIES",
        "browser.chrome_path": "CHROME_PATH",
        "browser.cdp_port": "CHROME_CDP_PORT",
        "browser.headless": "CHROME_HEADLESS",
    }
    env_key = env_map.get(f"{payload.section}.{payload.key}")
    if not env_key:
        raise HTTPException(status_code=400, detail=f"未知配置项: {payload.section}.{payload.key}")

    # 读写 .env
    lines = []
    if os.path.exists(env_path):
        with open(env_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

    found = False
    for i, line in enumerate(lines):
        if line.startswith(env_key + "="):
            lines[i] = f"{env_key}={payload.value}\n"
            found = True
            break
    if not found:
        lines.append(f"\n{env_key}={payload.value}\n")

    with open(env_path, "w", encoding="utf-8") as f:
        f.writelines(lines)

    # 清除配置缓存
    from config import get_settings
    get_settings.cache_clear()

    return {"success": True, "env_key": env_key, "value": payload.value}


# --- 定价结果查询 ---

@app.get("/api/pricing/results")
async def api_pricing_results(product_ids: str = ""):
    """批量获取已定价结果，逗号分隔ID"""
    if not product_ids:
        return {}
    from models.pricing import get_latest_by_products
    ids = [int(x.strip()) for x in product_ids.split(",") if x.strip().isdigit()]
    results = await get_latest_by_products(ids)
    return {r["product_id"]: r for r in results}


# --- AI 文案改写 ---

class CopyRewritePayload(BaseModel):
    product_id: int
    platform: str = "ebay"
    type: str = "title"
    lang: str = "en"
    prompt: str
    temperature: float = 0.7
    max_tokens: int = 1024

@app.post("/api/ai/copy-rewrite")
async def api_copy_rewrite(payload: CopyRewritePayload):
    """用 3080 holo3-35b 生成/改写商品文案"""
    product = await ProductModel.get_product(payload.product_id)
    if not product:
        raise HTTPException(status_code=404, detail="商品不存在")

    # 替换变量
    p = payload.prompt
    for k, v in {
        "{title}": product.get("title",""),
        "{price}": str(product.get("price_min","")),
        "{platform}": payload.platform,
        "{shop}": (product.get("raw_data",{}) or {}).get("shop_name","") if isinstance(product.get("raw_data"),dict) else "",
        "{lang}": payload.lang,
    }.items():
        p = p.replace(k, v)

    from utils.remote_ai_client import copy_rewrite
    try:
        result = await copy_rewrite(p, payload.type, payload.platform, payload.lang,
                                     payload.temperature, payload.max_tokens)
        return {"success": True, "result": result, "model": "holo3-35b-local"}
    except Exception as e:
        # 如果 3080 不可用，返回友好提示
        raise HTTPException(status_code=500, detail=f"文案生成失败: {e}")


# --- AI 生图 (ComfyUI) ---

@app.get("/api/ai/image-gen/status")
async def api_image_gen_status():
    """检测 ComfyUI 是否在线"""
    import requests
    try:
        r = requests.get("http://localhost:8188/system_stats", timeout=5)
        return {"online": r.status_code == 200, "comfyui": "http://localhost:8188"}
    except Exception:
        return {"online": False, "comfyui": "http://localhost:8188", "hint": "请启动 ComfyUI"}

class ImageGenPayload(BaseModel):
    product_id: int
    prompt: str = ""
    style: str = "white_bg"  # white_bg | lifestyle | multi_angle

@app.post("/api/ai/image-gen")
async def api_image_gen(payload: ImageGenPayload):
    """用 ComfyUI 为商品生成图片"""
    product = await ProductModel.get_product(payload.product_id)
    if not product:
        raise HTTPException(status_code=404, detail="商品不存在")

    from utils.comfyui_client import generate_product_image
    try:
        result = await generate_product_image(
            product=product,
            prompt=payload.prompt or product.get("title",""),
            style=payload.style,
        )
        # 保存到 image_history
        return {"success": True, "images": result.get("images",[]), "product_id": payload.product_id}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"生图失败: {e}")


# --- AI 测试 API ---

class TestModelPayload(BaseModel):
    provider: str
    model: str

@app.post("/api/ai/test-model")
async def api_test_model(payload: TestModelPayload):
    """测试指定模型连通性"""
    if payload.provider == "3080":
        from utils.remote_ai_client import health_check
        return health_check()
    elif payload.provider == "ollama":
        import requests
        try:
            r = requests.get("http://localhost:11434/api/tags", timeout=5)
            models = [m["name"] for m in r.json().get("models", [])]
            return {"online": True, "models": models}
        except Exception as e:
            return {"online": False, "error": str(e)}
    elif payload.provider == "deepseek":
        from config import get_settings
        s = get_settings()
        if not s.deepseek_api_key or s.deepseek_api_key.startswith("sk-your-key"):
            raise HTTPException(status_code=400, detail="DeepSeek API Key 未配置")
        import requests
        try:
            r = requests.post(f"{s.deepseek_base_url}/v1/chat/completions",
                headers={"Authorization": f"Bearer {s.deepseek_api_key}"},
                json={"model": "deepseek-chat", "messages":[{"role":"user","content":"hi"}], "max_tokens":5},
                timeout=10)
            return {"online": r.status_code == 200, "status": r.status_code}
        except Exception as e:
            return {"online": False, "error": str(e)}
    else:
        return {"online": False, "error": f"未知提供商: {payload.provider}"}

@app.get("/api/system/tool-check/{tool}")
async def api_tool_check(tool: str):
    """检测 3080 工具连通性"""
    from config import get_settings
    s = get_settings()
    paths = {"mineru": "/mineru/health", "paddleocr": "/paddleocr-vl/health", "omniparser": "/omniparser/health"}
    if tool not in paths:
        raise HTTPException(status_code=400, detail="未知工具")
    import requests
    try:
        r = requests.get(f"{s.dzs3080_base_url}{paths[tool]}",
            headers={"Authorization": f"Bearer {s.dzs3080_api_key}"},
            timeout=5, verify=False)
        return {"online": r.status_code == 200}
    except Exception as e:
        return {"online": False, "error": str(e)}


# --- 选品 API ---

SOURCING_CHANNELS = {
    "1688": {"name": "1688", "script": "search.py", "desc": "1688 搜索选品"},
    "yiwu": {"name": "义乌购", "script": "yiwugo_search.py", "desc": "义乌购商铺搜索选品"},
    "taobao": {"name": "淘宝", "script": None, "desc": "淘宝选品（开发中）"},
    "aliexpress": {"name": "AliExpress", "script": None, "desc": "速卖通选品（开发中）"},
}

@app.get("/api/sourcing/channels")
async def api_sourcing_channels():
    """获取可选选品渠道"""
    return [
        {"key": k, "name": v["name"], "desc": v["desc"], "available": v["script"] is not None}
        for k, v in SOURCING_CHANNELS.items()
    ]

class SourcingScrapePayload(BaseModel):
    channel: str  # "1688", "yiwu", etc.
    keywords: list[str]
    pages: int = 1

@app.post("/api/sourcing/scrape")
async def api_sourcing_scrape(payload: SourcingScrapePayload):
    """选品抓取：输入关键词 → 入库 → 触发抓取"""
    import models.keyword as KeywordModel
    from utils.job_runner import start_job

    if payload.channel not in SOURCING_CHANNELS:
        raise HTTPException(status_code=400, detail=f"未知渠道: {payload.channel}")

    channel = SOURCING_CHANNELS[payload.channel]
    if not channel["script"]:
        raise HTTPException(status_code=400, detail=f"渠道 {channel['name']} 尚未支持")

    if not payload.keywords:
        raise HTTPException(status_code=400, detail="关键词不能为空")

    # 1. 把关键词写入数据库（不存在则新增，存在则激活+更新channel）
    added = []
    for kw in payload.keywords:
        kw = kw.strip()
        if not kw:
            continue
        await KeywordModel.add(kw, payload.pages, channel=payload.channel)
        added.append(kw)

    if not added:
        raise HTTPException(status_code=400, detail="没有有效关键词")

    # 2. 触发抓取任务
    job = await start_job(channel["script"])

    return {
        "success": True,
        "channel": payload.channel,
        "keywords": added,
        "pages": payload.pages,
        "job": job,
    }

# --- 任务管理 API ---

class RunJobPayload(BaseModel):
    script: str  # "search.py" 或 "fetch_details.py"

@app.post("/api/jobs/run")
async def api_run_job(payload: RunJobPayload):
    """启动爬虫脚本"""
    from utils.job_runner import start_job
    try:
        job = await start_job(payload.script)
        return {"success": True, "job": job}
    except FileNotFoundError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/jobs")
async def api_list_jobs():
    """列出所有任务"""
    from utils.job_runner import list_jobs
    return list_jobs()

@app.get("/api/jobs/{job_id}")
async def api_get_job(job_id: str):
    """获取单个任务状态+日志"""
    from utils.job_runner import get_job
    job = get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="任务不存在")
    return job

# --- 商品 CRUD ---

@app.get("/api/products")
async def api_list_products(
    keyword: str = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    products = await ProductModel.list_products(keyword=keyword, page=page, page_size=page_size)
    count = await ProductModel.product_count(keyword=keyword)
    return {
        "total": count,
        "page": page,
        "page_size": page_size,
        "products": products,
    }


@app.get("/api/products/{product_id}")
async def api_get_product(product_id: int):
    product = await ProductModel.get_product(product_id)
    if not product:
        raise HTTPException(status_code=404, detail="商品不存在")
    # 同时获取最新定价
    pricing = await PricingModel.get_latest_pricing(product_id)
    product["latest_pricing"] = dict(pricing) if pricing else None
    return product



@app.post("/api/products/{product_id}/download-images")
async def api_download_images(product_id: int):
    """下载商品图片到本地"""
    product = await ProductModel.get_product(product_id)
    if not product:
        raise HTTPException(status_code=404, detail="商品不存在")

    images = product.get("images") or []
    if isinstance(images, str):
        images = json.loads(images)

    if not images:
        raise HTTPException(status_code=400, detail="商品无图片URL")

    local_paths = download_images(images, product_id)
    await ProductModel.update_images(product_id, local_paths)

    return {"success": True, "downloaded": len(local_paths), "paths": local_paths}


# --- Ollama 状态检查 ---

@app.get("/api/ollama/status")
async def api_ollama_status():
    """检查 Ollama 服务状态"""
    available = check_ollama_available()
    settings = get_settings()
    return {
        "available": available,
        "base_url": settings.ollama_base_url,
        "vision_model": settings.ollama_vision_model,
        "text_model": settings.ollama_text_model,
        "use_ollama_for_pricing": settings.use_ollama_for_pricing,
        "enable_deepseek_review": settings.enable_deepseek_review,
    }


# --- 视觉模型协作管道 ---

async def _vision_pipeline(
    product_id: int,
    content_type: str,
    max_images: int = 5,
    model_override: str | None = None,
):
    """
    通用视觉协作管道工厂函数
    流程: 加载商品 → 确保图片下载 → Ollama 生成 → DeepSeek 审核 → 入库 → 返回

    Args:
        product_id: 商品 ID
        content_type: 'vision_description' | 'vision_quality' | 'vision_category'
        max_images: 最多使用几张图片
        model_override: 覆盖配置的 Ollama 视觉模型
    """
    settings = get_settings()

    # 1. 加载商品
    product = await ProductModel.get_product(product_id)
    if not product:
        raise HTTPException(status_code=404, detail="商品不存在")

    # 2. 确保图片下载
    local_paths = await ensure_images_downloaded(product, product_id)
    if not local_paths:
        raise HTTPException(status_code=400, detail="商品无本地图片，请先下载图片")

    image_paths = local_paths[:max_images]

    # 3. 视觉生成 — 3080 优先 → Ollama 兜底
    ollama_output = None
    ollama_model_used = "unknown"
    ollama_raw = {}

    # OCR 预处理：读图片中的中文文字，注入 prompt
    ocr_text = ""
    try:
        from utils.remote_ai_client import ocr_batch as remote_ocr_batch
        ocr_text = await remote_ocr_batch(image_paths)
        if ocr_text:
            pass  # OCR 成功
    except Exception:
        pass

    from utils.remote_ai_client import (
        describe_images as remote_describe_images,
        assess_image_quality as remote_assess_quality,
        classify_product_category as remote_classify_category,
    )
    try_remote = content_type in ("vision_description", "vision_quality", "vision_category")
    if try_remote:
        try:
            if content_type == "vision_description":
                ollama_output = await remote_describe_images(image_paths)
            elif content_type == "vision_quality":
                ollama_output = await remote_assess_quality(image_paths)
            elif content_type == "vision_category":
                ollama_output = await remote_classify_category(image_paths)
            ollama_model_used = ollama_output.pop("_model", "qwen2.5-vl-7b-awq")
            try_remote = False
        except Exception:
            pass  # 3080 不可用，继续用 Ollama

    if try_remote:
        try:
            if content_type == "vision_description":
                ollama_output = describe_product_images(image_paths, model=model_override)
            elif content_type == "vision_quality":
                ollama_output = assess_image_quality(image_paths, model=model_override)
            elif content_type == "vision_category":
                ollama_output = classify_product_category(image_paths, model=model_override)
            else:
                raise HTTPException(status_code=400, detail=f"未知 content_type: {content_type}")
        except OllamaUnavailableError as e:
            raise HTTPException(status_code=503, detail=f"Ollama 服务不可用: {e}")
        except OllamaResponseError as e:
            raise HTTPException(status_code=500, detail=f"Ollama 返回异常: {e}")
        ollama_model_used = ollama_output.pop("_ollama_model", settings.ollama_vision_model)
        ollama_raw = ollama_output.pop("_ollama_raw", {})

    # 4. 审核 — 3080 holo3-35b 优先 → DeepSeek API 兜底
    review_result = None
    final_content = ollama_output
    review_score = None
    deepseek_model_used = "unknown"

    if settings.enable_deepseek_review:
        from utils.remote_ai_client import review_content as remote_review
        try:
            review_result = await remote_review(ollama_output, product.get("title", ""))
            final_content = review_result.get("final", ollama_output)
            review_score = review_result.get("review_score")
            deepseek_model_used = "holo3-35b-local"
        except Exception:
            # 3080 不可用 → DeepSeek API
            ds_key = await CredentialModel.get_credential_by_name("deepseek_api")
            if not ds_key:
                ds_key = settings.deepseek_api_key
            if ds_key and not ds_key.startswith("sk-your-key"):
                try:
                    if content_type == "vision_description":
                        review_result = review_description(ollama_output, product, api_key=ds_key)
                    elif content_type == "vision_quality":
                        review_result = review_quality_assessment(ollama_output, api_key=ds_key)
                    elif content_type == "vision_category":
                        review_result = review_category(ollama_output, api_key=ds_key)
                    final_content = review_result.get("final", ollama_output)
                    review_score = review_result.get("score")
                    deepseek_model_used = "deepseek-chat"
                except Exception as e:
                    review_result = {"error": str(e), "fallback": True}
            else:
                # 没有 DeepSeek key，用原始输出
                review_result = {"skipped": True, "reason": "no deepseek key"}
                deepseek_model_used = "none"

    # 5. 保存到数据库
    await AIContentModel.save_ai_content(
        product_id=product_id,
        content_type=content_type,
        ollama_raw={
            "output": ollama_output,
            "raw_response": ollama_raw,
        },
        final_content=final_content,
        deepseek_review=review_result,
        ollama_model=ollama_model_used,
        deepseek_model=deepseek_model_used,
        review_score=review_score,
    )

    # 6. 返回结果
    return {
        "final": final_content,
        "review_score": review_score,
        "review_notes": review_result.get("review_notes", []) if review_result else [],
        "changes_made": review_result.get("changes_made", []) if review_result else [],
        "ollama_model": ollama_model_used,
        "deepseek_model": deepseek_model_used,
        "images_used": len(image_paths),
    }


@app.post("/api/products/{product_id}/vision-description")
async def api_vision_description(
    product_id: int,
    max_images: int = Query(default=5, ge=1, le=10),
    model: str | None = None,
):
    """使用视觉模型生成 eBay 商品描述（Ollama 生成 + DeepSeek 审核）"""
    return await _vision_pipeline(product_id, "vision_description", max_images, model)


@app.post("/api/products/{product_id}/vision-quality")
async def api_vision_quality(
    product_id: int,
    max_images: int = Query(default=5, ge=1, le=10),
    model: str | None = None,
):
    """使用视觉模型评估图片质量（Ollama 生成 + DeepSeek 审核）"""
    return await _vision_pipeline(product_id, "vision_quality", max_images, model)


@app.post("/api/products/{product_id}/vision-category")
async def api_vision_category(
    product_id: int,
    max_images: int = Query(default=5, ge=1, le=10),
    model: str | None = None,
):
    """使用视觉模型识别 eBay 品类（Ollama 生成 + DeepSeek 审核）"""
    return await _vision_pipeline(product_id, "vision_category", max_images, model)


@app.get("/api/products/{product_id}/ai-content")
async def api_get_ai_content(
    product_id: int,
    content_type: str | None = None,
    limit: int = Query(default=10, ge=1, le=50),
):
    """查询某个商品的历史 AI 生成内容"""
    product = await ProductModel.get_product(product_id)
    if not product:
        raise HTTPException(status_code=404, detail="商品不存在")
    results = await AIContentModel.get_ai_content(product_id, content_type, limit)
    return {"product_id": product_id, "count": len(results), "results": results}


# --- 定价 API ---

async def _do_deepseek_pricing(product: dict) -> dict:
    """调用 DeepSeek API 进行定价分析"""
    settings = get_settings()

    # 从凭证表获取 key（优先），否则从环境变量
    api_key = await CredentialModel.get_credential_by_name("deepseek_api")
    if not api_key:
        api_key = settings.deepseek_api_key
    if not api_key or api_key.startswith("sk-your-key"):
        raise HTTPException(status_code=400, detail="DeepSeek API Key 未配置，请先添加凭证")

    # 计算进货成本（人民币）
    cost_price = float(product.get("price_min", 10) or 10)

    prompt = f"""你是跨境電商定價專家。根據以下1688商品信息，計算eBay美國站建議售價（美元）。

成本結構：
- 商品進貨成本：¥{cost_price}/件
- 預估物流費：¥{settings.shipping_cost_cny}/件
- eBay佣金：{settings.ebay_commission_rate*100}%
- PayPal手續費：{settings.paypal_rate*100}% + ${settings.paypal_fixed_fee_usd}
- 目標淨利潤率：{settings.target_profit_margin*100}%

商品信息：
- 品名：{product.get('title', '')}
- 1688价格区间：¥{product.get('price_min', '?')} - ¥{product.get('price_max', '?')}
- 最小起批量：{product.get('min_order', '?')}

請返回純JSON（不要markdown代碼塊）：
{{"suggested_price_usd": 数字, "estimated_profit_cny": 数字, "cost_breakdown": {{"进货成本": 数字, "物流费": 数字, "eBay佣金": 数字, "PayPal手续费": 数字, "净利润": 数字}}, "analysis": "簡單分析"}}"""

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": "你是跨境電商定價專家。只返回純JSON，不要markdown代碼塊。"},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.3,
        "max_tokens": 800,
    }

    resp = requests.post(
        f"{settings.deepseek_base_url}/v1/chat/completions",
        headers=headers,
        json=payload,
        timeout=60,
    )

    if resp.status_code != 200:
        raise HTTPException(status_code=500, detail=f"DeepSeek API 錯誤: {resp.text}")

    data = resp.json()
    content = data["choices"][0]["message"]["content"].strip()

    # 去掉可能的 markdown 代码块
    if content.startswith("```"):
        content = content.split("```")[1]
        if content.startswith("json"):
            content = content[4:]

    try:
        result = json.loads(content)
    except json.JSONDecodeError:
        # 尝试提取 JSON
        import re
        m = re.search(r'\{.*\}', content, re.DOTALL)
        if m:
            result = json.loads(m.group())
        else:
            raise HTTPException(status_code=500, detail=f"無法解析DeepSeek返回: {content[:200]}")

    return {
        "model": data.get("model", "deepseek-chat"),
        "raw_response": data,
        "parsed": result,
        "channel": "deepseek",
    }


async def _do_ai_pricing(product: dict) -> dict:
    """
    AI 定价三通道：3080 holo3-35b → Ollama → DeepSeek
    """
    settings = get_settings()

    # 1. 3080 holo3-35b-local 优先
    review_result = None
    try:
        from utils.remote_ai_client import pricing_analysis as remote_pricing, review_pricing as remote_review_pricing
        result = await remote_pricing(product)
        result["channel"] = "3080-holo3-35b"
        # 定价审核
        try:
            review_result = await remote_review_pricing(result, product)
        except Exception:
            pass
    except Exception:
        result = None

    if result is not None:
        result["_review"] = review_result
        return result

    # 2. Ollama 文本模型
    if settings.use_ollama_for_pricing:
        try:
            if not check_ollama_available():
                raise OllamaUnavailableError("Ollama 服务不可用")
            result = ollama_pricing_analysis(product)
            result["channel"] = "ollama"
            return result
        except (OllamaUnavailableError, OllamaResponseError, Exception):
            pass

    # 3. DeepSeek API
    result = await _do_deepseek_pricing(product)
    result["channel"] = "deepseek"
    return result


@app.post("/api/products/{product_id}/price")
async def api_price_product(product_id: int):
    """对单个商品进行定价分析"""
    product = await ProductModel.get_product(product_id)
    if not product:
        raise HTTPException(status_code=404, detail="商品不存在")

    result = await _do_ai_pricing(product)
    parsed = result["parsed"]
    cost_breakdown = parsed.get("cost_breakdown", {})

    pricing_id = await PricingModel.insert_pricing(
        product_id=product_id,
        suggested_price_usd=parsed.get("suggested_price_usd", 0),
        estimated_profit_cny=parsed.get("estimated_profit_cny", 0),
        cost_breakdown=cost_breakdown,
        analysis=parsed.get("analysis", ""),
        deepseek_model=result.get("model", result.get("channel", "unknown")),
        raw_response=result.get("raw_response", {}),
    )

    # 自动设为采纳
    await PricingModel.adopt_pricing(pricing_id)

    return {
        "success": True,
        "pricing_id": pricing_id,
        "channel": result.get("channel", "unknown"),
        "suggested_price_usd": parsed.get("suggested_price_usd"),
        "estimated_profit_cny": parsed.get("estimated_profit_cny"),
        "cost_breakdown": cost_breakdown,
        "analysis": parsed.get("analysis", ""),
    }


@app.post("/api/pricing/batch")
async def api_batch_price(payload: PricingRequest, background_tasks: BackgroundTasks):
    """批量定价（后台执行）"""
    from database import execute, fetchval

    job_id = await fetchval(
        "INSERT INTO job_logs (job_type, status, input_params) VALUES ($1, $2, $3::jsonb) RETURNING id",
        "price",
        "running",
        json.dumps({"product_ids": payload.product_ids}),
    )

    background_tasks.add_task(_batch_pricing_task, payload.product_ids, job_id)

    return {"success": True, "job_id": job_id, "message": f"批量定价已启动，共 {len(payload.product_ids)} 个商品"}


async def _batch_pricing_task(product_ids: list, job_id: int):
    from database import execute
    success_count = 0
    fail_count = 0

    for pid in product_ids:
        try:
            product = await ProductModel.get_product(pid)
            if not product:
                fail_count += 1
                continue

            result = await _do_ai_pricing(product)
            parsed = result["parsed"]

            pricing_id = await PricingModel.insert_pricing(
                product_id=pid,
                suggested_price_usd=parsed.get("suggested_price_usd", 0),
                estimated_profit_cny=parsed.get("estimated_profit_cny", 0),
                cost_breakdown=parsed.get("cost_breakdown", {}),
                analysis=parsed.get("analysis", ""),
                deepseek_model=result.get("model", result.get("channel", "unknown")),
                raw_response=result.get("raw_response", {}),
            )
            await PricingModel.adopt_pricing(pricing_id)
            success_count += 1
        except Exception:
            fail_count += 1

        time.sleep(random.uniform(1, 3))  # 避免 API 限速

    await execute(
        "UPDATE job_logs SET status=$1, output_summary=$2::jsonb, finished_at=NOW() WHERE id=$3",
        "success",
        json.dumps({"success": success_count, "failed": fail_count}),
        job_id,
    )


@app.get("/api/pricing")
async def api_list_pricing(
    product_id: int = None,
    adopted_only: bool = False,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    results = await PricingModel.list_pricing(
        product_id=product_id,
        adopted_only=adopted_only,
        page=page,
        page_size=page_size,
    )
    return {"page": page, "page_size": page_size, "results": results}


@app.get("/api/pricing/{pricing_id}")
async def api_get_pricing(pricing_id: int):
    result = await PricingModel.get_pricing(pricing_id)
    if not result:
        raise HTTPException(status_code=404, detail="定价记录不存在")
    return result


# --- eBay Listing API ---

@app.post("/api/listings")
async def api_create_listing(payload: ListingCreate):
    listing_id = await ListingModel.create_listing(
        product_id=payload.product_id,
        pricing_id=payload.pricing_id,
        listing_title=payload.listing_title,
        listing_price=payload.listing_price,
    )
    return {"success": True, "listing_id": listing_id}


@app.get("/api/listings")
async def api_list_listings(
    status: str = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    results = await ListingModel.list_listings(status=status, page=page, page_size=page_size)
    return {"page": page, "page_size": page_size, "listings": results}


@app.get("/api/listings/{listing_id}")
async def api_get_listing(listing_id: int):
    result = await ListingModel.get_listing(listing_id)
    if not result:
        raise HTTPException(status_code=404, detail="上架记录不存在")
    return result


@app.put("/api/listings/{listing_id}/status")
async def api_update_listing_status(
    listing_id: int,
    status: str = Query(..., description="draft, csv_exported, listed, sold, ended"),
    ebay_item_id: str = None,
):
    await ListingModel.update_listing_status(listing_id, status, ebay_item_id)
    return {"success": True}


@app.post("/api/listings/export-csv")
async def api_export_csv(payload: ListingExport):
    """导出选中商品为 eBay 兼容 CSV"""
    rows = []
    for lid in payload.listing_ids:
        listing = await ListingModel.get_listing(lid)
        if not listing:
            continue
        product = await ProductModel.get_product(listing["product_id"])
        if not product:
            continue

        rows.append({
            "Title": listing.get("listing_title") or product.get("title", ""),
            "Description": (product.get("raw_data") or {}).get("description", ""),
            "StartPrice": listing.get("listing_price") or 0,
            "Quantity": 10,
            "Category": product.get("category", ""),
            "Condition": "New",
            "PicURL": ((product.get("images") or [])[:1] or [""])[0],
            "ShippingService-1:Option": "Standard International",
            "ShippingService-1:Cost": "0.00",
            "ShipToLocations": "Worldwide",
        })

    if not rows:
        raise HTTPException(status_code=400, detail="没有可导出的商品")

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

    await ListingModel.mark_exported(payload.listing_ids)

    return StreamingResponse(
        io.BytesIO(output.getvalue().encode("utf-8-sig")),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=ebay_listings_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"},
    )


# --- 凭据管理 API ---

@app.post("/api/credentials")
async def api_add_credential(payload: CredentialCreate):
    cred_id = await CredentialModel.add_credential(
        name=payload.name,
        provider=payload.provider,
        credential_type=payload.credential_type,
        plaintext_value=payload.plaintext_value,
        description=payload.description,
    )
    return {"success": True, "id": cred_id}


@app.get("/api/credentials")
async def api_list_credentials(provider: str = None):
    """凭据列表（encrypted_value 已脱敏，不返回真实值）"""
    return await CredentialModel.list_credentials(provider=provider)


@app.get("/api/credentials/{credential_id}/decrypt")
async def api_decrypt_credential(credential_id: int):
    """获取解密后的凭据值（管理用）"""
    value = await CredentialModel.get_credential_value(credential_id)
    if not value:
        raise HTTPException(status_code=404, detail="凭据不存在或已失效")
    return {"plaintext": value}


@app.delete("/api/credentials/{credential_id}")
async def api_deactivate_credential(credential_id: int):
    await CredentialModel.deactivate_credential(credential_id)
    return {"success": True}


# --- 调试会话 & 自愈系统 ---

@app.get("/api/debug/screenshots")
async def api_list_screenshots(limit: int = Query(default=50, ge=1, le=200)):
    """列出最近的错误截图"""
    screenshots = get_list_screenshots(limit)
    return {"count": len(screenshots), "screenshots": screenshots}


@app.get("/api/debug/sessions")
async def api_list_debug_sessions(
    status: str = None,
    task: str = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
):
    """列出调试会话"""
    sessions = await DebugModel.list_debug_sessions(status=status, task=task, page=page, page_size=page_size)
    total = await DebugModel.count_debug_sessions(status=status, task=task)
    return {"total": total, "page": page, "page_size": page_size, "sessions": sessions}


@app.get("/api/debug/sessions/unresolved")
async def api_list_unresolved():
    """列出未解决的调试会话"""
    sessions = await DebugModel.get_unresolved_sessions()
    return {"count": len(sessions), "sessions": sessions}


@app.get("/api/debug/sessions/{session_id}")
async def api_get_debug_session(session_id: int):
    """获取调试会话详情"""
    session = await DebugModel.get_debug_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="调试会话不存在")
    return session


@app.post("/api/debug/sessions/{session_id}/analyze")
async def api_analyze_debug_session(session_id: int):
    """对调试会话执行 AI 分析（视觉截图 + DeepSeek 修复建议）"""
    session = await DebugModel.get_debug_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="调试会话不存在")

    screenshot_path = session.get("screenshot_path")
    if not screenshot_path or not os.path.isfile(screenshot_path):
        raise HTTPException(status_code=400, detail="调试会话无有效截图")

    error_info = {
        "task": session.get("task", "unknown"),
        "step": session.get("step", "unknown"),
        "url": session.get("url", ""),
        "error_message": session.get("error_message", ""),
    }

    # Step 1: OmniParser 识别 UI 元素
    ui_elements = []
    try:
        from utils.remote_ai_client import omniparser_find_elements as omni_find
        ui_elements = await omni_find(screenshot_path, "all")
    except Exception:
        pass

    # Step 2: 视觉模型分析截图 + OmniParser 结果
    try:
        if ui_elements:
            # 有 OmniParser 结果，结合 UI 元素再分析
            vision_analysis = analyze_screenshot_with_vision(screenshot_path, {
                **error_info,
                "ui_elements": ui_elements[:30],  # 避免过大
            })
        else:
            vision_analysis = analyze_screenshot_with_vision(screenshot_path, error_info)
        vision_analysis["ui_elements"] = ui_elements[:50]
        await DebugModel.update_vision_analysis(session_id, vision_analysis)
    except Exception as e:
        # 3080 不可用 → Ollama
        try:
            vision_analysis = analyze_screenshot_with_vision(screenshot_path, error_info)
            await DebugModel.update_vision_analysis(session_id, vision_analysis)
        except Exception as e2:
            raise HTTPException(status_code=500, detail=f"视觉分析失败: {e} / {e2}")

    # Step 3: holo3-35b 修复建议（优先）→ DeepSeek API（兜底）
    try:
        from utils.remote_ai_client import _curl, TEXT_MODEL
        prompt = f"""A 1688 scraper failed with error: {error_info.get('error_message','')}
Task: {error_info.get('task','')} Step: {error_info.get('step','')}

OmniParser found these UI elements: {json.dumps(ui_elements[:20] if ui_elements else [], ensure_ascii=False)}

Suggest CSS selectors or code fixes to handle this page. Return JSON:
{{"css_selectors":["selector1","selector2"],"click_strategy":"describe where to click","code_fix":"specific code change"}}"""

        body = {"model": TEXT_MODEL, "messages": [
            {"role":"system","content":"You are a web scraping expert. Return valid JSON only."},
            {"role":"user","content":prompt}
        ], "temperature":0.2, "max_tokens":600}
        result = _curl("POST", "/v1/chat/completions", body)
        fix_suggestion = json.loads(result["choices"][0]["message"]["content"])
        fix_suggestion["_model"] = TEXT_MODEL
        await DebugModel.update_deepseek_fix(session_id, fix_suggestion)
    except Exception:
        # fallback: DeepSeek
        try:
            ds_key = await CredentialModel.get_credential_by_name("deepseek_api")
            if not ds_key:
                ds_key = settings.deepseek_api_key
            if not ds_key or ds_key.startswith("sk-your-key"):
                raise Exception("DeepSeek API Key 未配置")
            scraper_file = os.path.join(os.path.dirname(__file__), "scripts", "search.py")
            scraper_code = ""
            if os.path.isfile(scraper_file):
                with open(scraper_file, "r", encoding="utf-8") as f:
                    scraper_code = f.read()
            fix_suggestion = suggest_fix_with_deepseek(vision_analysis, error_info, scraper_code, api_key=ds_key)
            await DebugModel.update_deepseek_fix(session_id, fix_suggestion)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"修复分析失败: {e}")

    # 返回完整结果
    return {
        "session_id": session_id,
        "status": "fix_suggested",
        "vision_analysis": vision_analysis,
        "fix_suggestion": fix_suggestion,
    }


@app.post("/api/debug/sessions/{session_id}/apply-fix")
async def api_mark_fix_applied(session_id: int):
    """标记修复已应用"""
    session = await DebugModel.get_debug_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="调试会话不存在")
    await DebugModel.mark_fix_applied(session_id)
    return {"success": True, "message": "修复已标记为已应用"}


@app.post("/api/debug/sessions/{session_id}/ignore")
async def api_ignore_debug_session(session_id: int):
    """忽略此调试会话"""
    from database import execute
    session = await DebugModel.get_debug_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="调试会话不存在")
    await execute("UPDATE debug_sessions SET status='ignored', updated_at=NOW() WHERE id=$1", session_id)
    return {"success": True, "message": "已忽略"}


# --- 静态文件 ---
settings = get_settings()
if os.path.isdir(settings.image_dir):
    app.mount("/images", StaticFiles(directory=settings.image_dir), name="images")


# --- 根路由 ---

@app.get("/")
async def root():
    return {
        "app": "跨境电商自动化系统",
        "version": "1.0.0",
        "docs": "/docs",
    }
