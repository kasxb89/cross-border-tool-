"""DeepSeek 审核模块 — 审核 Ollama 生成的内容质量"""

import json
import requests

from config import get_settings
import models.credential as CredentialModel


def _call_deepseek(system_prompt: str, user_prompt: str, api_key: str = "", temperature: float = 0.3) -> dict:
    """调用 DeepSeek API，返回解析后的 JSON"""
    settings = get_settings()

    if not api_key:
        api_key = settings.deepseek_api_key
    if not api_key or api_key.startswith("sk-your-key"):
        raise Exception("DeepSeek API Key 未配置，请先添加凭证或设置环境变量")

    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }

    payload = {
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": temperature,
        "max_tokens": 1200,
    }

    resp = requests.post(
        f"{settings.deepseek_base_url}/v1/chat/completions",
        headers=headers,
        json=payload,
        timeout=60,
    )

    if resp.status_code != 200:
        raise Exception(f"DeepSeek API 错误: {resp.text[:300]}")

    data = resp.json()
    content = data["choices"][0]["message"]["content"].strip()

    # 去掉 markdown 代码块
    if content.startswith("```"):
        parts = content.split("```")
        if len(parts) >= 2:
            content = parts[1]
            if content.startswith("json"):
                content = content[4:]

    import re
    try:
        return json.loads(content.strip())
    except json.JSONDecodeError:
        m = re.search(r'\{.*\}', content, re.DOTALL)
        if m:
            return json.loads(m.group())
        raise Exception(f"DeepSeek 返回无法解析: {content[:300]}")


def review_description(ollama_output: dict, product_info: dict, api_key: str = "") -> dict:
    """
    审核 Ollama 生成的 eBay 商品描述

    Args:
        ollama_output: describe_product_images 的输出
        product_info: 商品数据库记录

    Returns:
        {"final": {title, bullet_points, description}, "review_notes": [...], "score": float, "changes_made": [...]}
    """
    title = ollama_output.get("title", "")
    bullet_points = ollama_output.get("bullet_points", [])
    description = ollama_output.get("description", "")
    product_title = product_info.get("title", "")
    specs = product_info.get("specs", {})

    user_prompt = f"""Review this AI-generated eBay listing content and improve it.

PRODUCT INFO FROM 1688:
- Original Chinese title: {product_title}
- Specs: {json.dumps(specs, ensure_ascii=False) if specs else "Not available"}

AI-GENERATED CONTENT:
- Title: {title}
- Bullet Points: {json.dumps(bullet_points, ensure_ascii=False)}
- Description: {description}

Review the content against these eBay best practices:
1. Title: Under 80 chars, includes key specs, keyword-rich, no ALL CAPS spam
2. Bullet points: Specific (not generic), each unique, measurable claims preferred
3. Description: SEO-friendly, natural English, sells benefits not just features
4. Grammar: Correct English, no awkward phrasing
5. Accuracy: Nothing contradicts the product specs from 1688

Return ONLY a JSON object:
{{
  "final": {{
    "title": "corrected title (or original if good)",
    "bullet_points": ["corrected bullet 1", "corrected bullet 2", ...],
    "description": "corrected description (or original if good)"
  }},
  "review_notes": ["specific note about what was changed and why"],
  "score": <1-10 overall quality>,
  "changes_made": ["list of specific changes"]
}}

If the original is already good, still return it in "final" but note that no changes were needed.
KEEP bullet points to exactly 5 items. Fix any formatting issues."""

    result = _call_deepseek(
        "You are an eBay listing quality reviewer. Review and improve AI-generated content. Return valid JSON only.",
        user_prompt,
        api_key=api_key,
        temperature=0.3,
    )

    return {
        "final": result.get("final", {
            "title": title,
            "bullet_points": bullet_points,
            "description": description,
        }),
        "review_notes": result.get("review_notes", []),
        "score": result.get("score", 5.0),
        "changes_made": result.get("changes_made", []),
    }


def review_quality_assessment(ollama_output: dict, api_key: str = "") -> dict:
    """
    审核图片质量评估的一致性

    Args:
        ollama_output: assess_image_quality 的输出

    Returns: {"final": {...}, "review_notes": [...], "score": float, "changes_made": [...]}
    """
    checks = ollama_output.get("checks", {})
    overall = ollama_output.get("overall_score", 5)
    issues = ollama_output.get("issues", [])
    recommendations = ollama_output.get("recommendations", [])

    user_prompt = f"""Review this AI-generated image quality assessment for consistency.

QUALITY ASSESSMENT:
- Overall score: {overall}/10
- Checks: {json.dumps(checks, ensure_ascii=False)}
- Issues: {json.dumps(issues, ensure_ascii=False)}
- Recommendations: {json.dumps(recommendations, ensure_ascii=False)}

Check for:
1. Score consistency: Does overall_score align with individual check scores? If all checks are 7-8 but overall is 3, that's inconsistent.
2. Actionable recommendations: Are they specific enough to act on? "Take better photos" is too vague.
3. Missing issues: If a check scored low, is there a corresponding issue listed?
4. Realistic: Scores should follow realistic distribution, not all 10s or all 1s

Return ONLY a JSON object:
{{
  "final": {{
    "overall_score": <corrected score 1-10>,
    "checks": {{<corrected checks>}},
    "issues": ["<corrected issues>"],
    "recommendations": ["<corrected or more specific recommendations>"]
  }},
  "review_notes": ["specific note about inconsistencies found"],
  "score": <review quality 1-10>,
  "changes_made": ["list of changes"]
}}"""

    result = _call_deepseek(
        "You are a quality assurance reviewer. Check the consistency of image assessments. Return valid JSON only.",
        user_prompt,
        api_key=api_key,
        temperature=0.2,
    )

    return {
        "final": result.get("final", ollama_output),
        "review_notes": result.get("review_notes", []),
        "score": result.get("score", 5.0),
        "changes_made": result.get("changes_made", []),
    }


def review_category(ollama_output: dict, api_key: str = "") -> dict:
    """
    审核品类分类的准确性

    Returns: {"final": {...}, "review_notes": [...], "score": float, "changes_made": [...]}
    """
    primary = ollama_output.get("primary_category", "")
    secondary = ollama_output.get("secondary_category", "")
    confidence = ollama_output.get("confidence", 0.5)
    keywords = ollama_output.get("keywords", [])

    user_prompt = f"""Review this AI-generated eBay category classification.

CLASSIFICATION:
- Primary: {primary}
- Secondary: {secondary}
- Confidence: {confidence}
- Keywords: {json.dumps(keywords, ensure_ascii=False)}

Check for:
1. Are primary and secondary categories truly different? (They should NOT be the same or very similar)
2. Is confidence appropriate? (0.3-0.5 if unsure, 0.7-0.9 if very clear)
3. Are keywords relevant and search-friendly?
4. Does the category path use standard eBay category naming?

Return ONLY a JSON object:
{{
  "final": {{
    "primary_category": "<corrected>",
    "secondary_category": "<corrected or different>",
    "confidence": <0.0-1.0>,
    "ebay_category_id_suggestion": "<corrected>",
    "keywords": ["<corrected keywords>"]
  }},
  "review_notes": ["notes about corrections"],
  "score": <1-10>,
  "changes_made": ["list of changes"]
}}"""

    result = _call_deepseek(
        "You are an eBay category expert. Validate category classifications. Return valid JSON only.",
        user_prompt,
        api_key=api_key,
        temperature=0.2,
    )

    return {
        "final": result.get("final", ollama_output),
        "review_notes": result.get("review_notes", []),
        "score": result.get("score", 5.0),
        "changes_made": result.get("changes_made", []),
    }


def review_pricing(ollama_output: dict, product_info: dict, api_key: str = "") -> dict:
    """
    审核定价分析的正确性

    Returns: {"final": {...}, "review_notes": [...], "score": float, "changes_made": [...]}
    """
    settings = get_settings()
    parsed = ollama_output.get("parsed", {})
    cost_price = float(product_info.get("price_min", 10) or 10)

    breakdown = parsed.get("cost_breakdown", {})
    suggested_price = parsed.get("suggested_price_usd", 0)

    # 验算
    shipping_cny = settings.shipping_cost_cny
    exchange_rate = 7.25  # 人民币兑美元
    total_cost_cny = cost_price + shipping_cny
    total_cost_usd = total_cost_cny / exchange_rate

    user_prompt = f"""Review this AI-generated pricing analysis for accuracy.

INPUT DATA:
- 1688 price: ¥{cost_price}/unit
- Shipping: ¥{shipping_cny}/unit
- eBay commission: {settings.ebay_commission_rate*100}%
- PayPal: {settings.paypal_rate*100}% + ${settings.paypal_fixed_fee_usd}
- Target profit: {settings.target_profit_margin*100}%
- Reference exchange rate: ~7.25 CNY/USD

AI PRICING RESULT:
- Suggested price: ${suggested_price}
- Estimated profit: ¥{parsed.get('estimated_profit_cny', 0)}
- Breakdown: {json.dumps(breakdown, ensure_ascii=False)}
- Analysis: {parsed.get('analysis', '')}

Verify the math:
1. Total cost CNY = {cost_price} + {shipping_cny} = {total_cost_cny}
2. Total cost USD = {total_cost_cny} / 7.25 ≈ {total_cost_usd:.2f}
3. eBay fee = suggested_price * {settings.ebay_commission_rate}
4. PayPal fee = suggested_price * {settings.paypal_rate} + {settings.paypal_fixed_fee_usd}
5. Profit = suggested_price - cost_usd - ebay_fee - paypal_fee
6. Profit margin = profit / suggested_price

Return ONLY a JSON object:
{{
  "final": {{
    "suggested_price_usd": <corrected price>,
    "estimated_profit_cny": <corrected profit>,
    "cost_breakdown": {{<corrected breakdown>}},
    "analysis": "<corrected analysis>"
  }},
  "review_notes": ["math verification notes"],
  "score": <1-10>,
  "changes_made": ["list of corrections"]
}}

IMPORTANT: Do the math carefully. If the AI result is correct, return it unchanged but still verify."""

    result = _call_deepseek(
        "You are a pricing auditor. Verify pricing calculations carefully. Return valid JSON only.",
        user_prompt,
        api_key=api_key,
        temperature=0.1,
    )

    return {
        "final": result.get("final", parsed),
        "review_notes": result.get("review_notes", []),
        "score": result.get("score", 5.0),
        "changes_made": result.get("changes_made", []),
    }
