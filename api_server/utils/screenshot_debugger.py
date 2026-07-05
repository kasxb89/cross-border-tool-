"""截图调试与自愈系统

自动化流程出错时：
1. 截图保存到 screenshots/ 目录
2. Ollama 视觉模型分析截图（发生了什么错误）
3. DeepSeek 分析问题并建议修复方案
4. 记录到数据库，逐步完善脚本
"""

import os
import json
import base64
import io
from datetime import datetime
from typing import Optional

import requests
from PIL import Image

from config import get_settings


SCREENSHOTS_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "screenshots")


def _ensure_screenshot_dir() -> str:
    """确保截图目录存在，返回按日期分组的子目录"""
    today = datetime.now().strftime("%Y-%m-%d")
    path = os.path.join(SCREENSHOTS_DIR, today)
    os.makedirs(path, exist_ok=True)
    return path


def save_screenshot(page, error_context: str = "", step: str = "unknown") -> str:
    """
    从 Playwright page 截取当前页面截图

    Args:
        page: Playwright Page 对象
        error_context: 错误描述
        step: 当前执行步骤名

    Returns:
        截图文件路径
    """
    try:
        dir_path = _ensure_screenshot_dir()
        timestamp = datetime.now().strftime("%H%M%S")
        safe_step = step.replace("/", "_").replace("\\", "_").replace(" ", "_")[:50]
        filename = f"{timestamp}_{safe_step}.png"
        filepath = os.path.join(dir_path, filename)

        page.screenshot(path=filepath, full_page=False)
        return filepath
    except Exception:
        # 如果截图本身失败，返回空
        return ""


def save_web_screenshot_from_bytes(screenshot_bytes: bytes, error_context: str = "", step: str = "unknown") -> str:
    """从二进制数据保存截图（用于已关闭的浏览器上下文）"""
    try:
        dir_path = _ensure_screenshot_dir()
        timestamp = datetime.now().strftime("%H%M%S")
        safe_step = step.replace("/", "_").replace("\\", "_").replace(" ", "_")[:50]
        filename = f"{timestamp}_{safe_step}.png"
        filepath = os.path.join(dir_path, filename)

        with open(filepath, "wb") as f:
            f.write(screenshot_bytes)
        return filepath
    except Exception:
        return ""


def encode_screenshot_base64(filepath: str) -> str:
    """将截图编码为 base64"""
    img = Image.open(filepath).convert("RGB")
    # 压缩大小以适合 API
    w, h = img.size
    if max(w, h) > 1024:
        ratio = 1024 / max(w, h)
        img = img.resize((int(w * ratio), int(h * ratio)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80)
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def analyze_screenshot_with_vision(
    screenshot_path: str,
    error_info: dict,
) -> dict:
    """
    使用 Ollama 视觉模型分析截图，理解发生了什么错误

    Args:
        screenshot_path: 截图路径
        error_info: {"error_message": str, "step": str, "url": str, "task": str}

    Returns:
        {"what_happened": str, "visible_elements": str, "likely_cause": str, "page_state": str}
    """
    settings = get_settings()

    try:
        img_b64 = encode_screenshot_base64(screenshot_path)
    except Exception:
        return {"what_happened": "无法加载截图", "page_state": "unknown"}

    prompt = f"""You are a web automation debugging expert. Analyze this screenshot of a failed automation step.

CONTEXT:
- Task: {error_info.get('task', 'unknown')}
- Step: {error_info.get('step', 'unknown')}
- URL: {error_info.get('url', 'unknown')}
- Error: {error_info.get('error_message', 'unknown')}

Analyze the screenshot and return a JSON object:
{{
  "what_happened": "Describe what you see on the page (e.g., 'CAPTCHA challenge visible', 'Login page shown instead of search results', 'Anti-bot verification page')",
  "visible_elements": "What UI elements are visible? (e.g., 'login form', 'captcha image', 'error popup', 'blank page')",
  "likely_cause": "Most likely cause of the failure (e.g., 'Session expired - redirected to login', 'Rate limiting triggered', 'Anti-bot detection')",
  "page_state": "current_page_type (e.g., 'login', 'captcha', 'error', 'normal', 'blank', 'blocked')"
}}

Be specific and actionable. This analysis will be used to fix the automation script."""

    try:
        resp = requests.post(
            f"{settings.ollama_base_url}/api/chat",
            json={
                "model": settings.ollama_vision_model,
                "messages": [
                    {"role": "system", "content": "You are a web automation debugger. Always return valid JSON only."},
                    {"role": "user", "content": prompt, "images": [img_b64]},
                ],
                "stream": False,
                "options": {"temperature": 0.3, "num_predict": 600},
            },
            timeout=settings.ollama_timeout,
        )

        if resp.status_code != 200:
            return {"what_happened": f"Vision model error: {resp.status_code}", "page_state": "analysis_failed"}

        data = resp.json()
        content = data["message"]["content"].strip()

        # 解析 JSON
        if content.startswith("```"):
            parts = content.split("```")
            content = parts[1] if len(parts) >= 2 else content
            if content.startswith("json"):
                content = content[4:]

        import re
        try:
            return json.loads(content.strip())
        except json.JSONDecodeError:
            m = re.search(r'\{.*\}', content, re.DOTALL)
            if m:
                return json.loads(m.group())
            return {"what_happened": content[:500], "page_state": "analysis_raw"}

    except Exception as e:
        return {"what_happened": f"Vision analysis failed: {str(e)[:200]}", "page_state": "analysis_error"}


def suggest_fix_with_deepseek(
    vision_analysis: dict,
    error_info: dict,
    scraper_code: str = "",
    api_key: str = "",
) -> dict:
    """
    使用 DeepSeek 分析问题并建议修复方案

    Args:
        vision_analysis: analyze_screenshot_with_vision 的输出
        error_info: 错误上下文
        scraper_code: 当前爬虫脚本代码（可选）

    Returns:
        {"root_cause": str, "fix_suggestion": str, "code_patch": str, "priority": str, "prevention_tips": [str]}
    """
    settings = get_settings()

    if not api_key:
        api_key = settings.deepseek_api_key
    if not api_key or api_key.startswith("sk-your-key"):
        raise Exception("DeepSeek API Key 未配置，请先添加凭证或设置环境变量")

    prompt = f"""You are an expert in web scraping automation debugging. Analyze this failed automation step.

## Error Context
- Task: {error_info.get('task', 'unknown')}
- Step: {error_info.get('step', 'unknown')}
- URL: {error_info.get('url', 'unknown')}
- Error Message: {error_info.get('error_message', 'unknown')}

## Screenshot Analysis (from vision model)
- What happened: {vision_analysis.get('what_happened', 'unknown')}
- Visible elements: {vision_analysis.get('visible_elements', 'unknown')}
- Likely cause: {vision_analysis.get('likely_cause', 'unknown')}
- Page state: {vision_analysis.get('page_state', 'unknown')}

## Current Scraper Code (relevant portion)
```
{scraper_code[:3000] if scraper_code else 'Not provided'}
```

Based on the above, provide a detailed fix analysis. Return ONLY a JSON object:
{{
  "root_cause": "Specific technical root cause of the failure",
  "fix_suggestion": "Step-by-step fix instructions (in Chinese if the codebase is Chinese)",
  "code_patch": "The actual code that should be added/modified to fix this (Python code string, or 'N/A' if code change not needed)",
  "priority": "high|medium|low",
  "prevention_tips": ["tip 1 to prevent recurrence", "tip 2"]
}}

Be practical. If it's a CAPTCHA, suggest handling strategies. If it's anti-bot, suggest evasion techniques. If it's a login issue, suggest session management improvements."""

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": "You are a web scraping and automation expert. Analyze failures and suggest fixes. Return valid JSON only."},
            {"role": "user", "content": prompt},
        ],
        "temperature": 0.4,
        "max_tokens": 1500,
    }

    try:
        resp = requests.post(
            f"{settings.deepseek_base_url}/v1/chat/completions",
            headers=headers,
            json=payload,
            timeout=60,
        )

        if resp.status_code != 200:
            return {"root_cause": f"DeepSeek API error: {resp.status_code}", "fix_suggestion": "", "code_patch": "N/A", "priority": "medium", "prevention_tips": []}

        data = resp.json()
        content = data["choices"][0]["message"]["content"].strip()

        if content.startswith("```"):
            parts = content.split("```")
            content = parts[1] if len(parts) >= 2 else content
            if content.startswith("json"):
                content = content[4:]

        import re
        try:
            return json.loads(content.strip())
        except json.JSONDecodeError:
            m = re.search(r'\{.*\}', content, re.DOTALL)
            if m:
                return json.loads(m.group())
            return {"root_cause": content[:500], "fix_suggestion": "", "code_patch": "N/A", "priority": "medium", "prevention_tips": []}

    except Exception as e:
        return {"root_cause": f"DeepSeek analysis error: {str(e)[:200]}", "fix_suggestion": "", "code_patch": "N/A", "priority": "medium", "prevention_tips": []}


def get_list_screenshots(limit: int = 50) -> list[dict]:
    """列出最近的截图文件"""
    results = []
    if not os.path.isdir(SCREENSHOTS_DIR):
        return results

    for root, dirs, files in os.walk(SCREENSHOTS_DIR):
        for f in sorted(files, reverse=True):
            if f.endswith(('.png', '.jpg', '.jpeg')):
                filepath = os.path.join(root, f)
                results.append({
                    "filename": f,
                    "path": filepath,
                    "date": os.path.relpath(root, SCREENSHOTS_DIR),
                    "size": os.path.getsize(filepath),
                    "created": datetime.fromtimestamp(os.path.getmtime(filepath)).isoformat(),
                })
            if len(results) >= limit:
                break
        if len(results) >= limit:
            break

    return results
