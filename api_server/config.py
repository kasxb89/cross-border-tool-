from pydantic_settings import BaseSettings
from functools import lru_cache
import os


class Settings(BaseSettings):
    database_url: str = "postgresql://kasxbls@localhost:5432/cross_border_ecommerce"
    encryption_key: str = ""
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    image_dir: str = os.path.abspath(os.path.join(os.path.dirname(os.path.dirname(__file__)), "images"))
    output_dir: str = os.path.abspath(os.path.join(os.path.dirname(os.path.dirname(__file__)), "output"))

    # 定价默认参数（2026年7月更新 — 基于真实费率调研）
    # eBay: 绝大多数品类 13.6%(无店铺) / 12.7%(有店铺), 电子配件 12.7%
    ebay_commission_rate: float = 0.127        # eBay成交费 (有店铺, 电子配件类)
    ebay_per_order_fee_usd: float = 0.40       # eBay每单固定费 ($10以上)
    # PayPal: 国际收款 4.4% + $0.30, 汇率加价 ~3%
    paypal_rate: float = 0.044                 # PayPal国际费率
    paypal_fixed_fee_usd: float = 0.30         # PayPal固定费
    paypal_fx_markup: float = 0.03             # PayPal汇率加价（隐藏成本）
    # 关税: 中国→美国 2026, Section301 7.5% + IEEPA 10% = 17.5% (电子配件)
    us_import_duty_rate: float = 0.175         # 美国进口综合关税
    us_mpf_rate: float = 0.003464             # 商品处理费 MPF
    us_mpf_min: float = 33.58                  # MPF最低收费
    # 物流: 中国→美国 ePacket ~$3-5/kg, 专线DDP $6-9/kg
    shipping_to_us_cny: float = 30.0           # 中国→美国头程运费预估(元/件)
    shipping_domestic_cny: float = 5.0         # 1688→中转仓运费(元/件)
    target_profit_margin: float = 0.25         # 目标利润率 25%

    # 爬虫参数
    scraper_delay_min: float = 2.0
    scraper_delay_max: float = 5.0
    scraper_max_retries: int = 3

    # 浏览器配置（Chrome CDP）
    chrome_path: str = r"D:\Google\Google\Chrome\Application\chrome.exe"
    chrome_cdp_port: int = 9222
    chrome_headless: bool = False
    chrome_user_data_dir: str = ""  # 空=自动使用项目目录下 .browser_data

    # Ollama 本地模型
    ollama_base_url: str = "http://localhost:11434"
    ollama_vision_model: str = "minicpm-v:latest"
    ollama_text_model: str = "deepseek-r1:8b"
    use_ollama_for_pricing: bool = True
    ollama_timeout: int = 120
    ollama_max_retries: int = 2
    # Ollama 生成后是否由 DeepSeek 审核
    enable_deepseek_review: bool = True

    # 3080 模型中转 (Tailscale)
    dzs3080_base_url: str = "https://dzs123.taila73f28.ts.net:8868"
    dzs3080_api_key: str = ""  # 请在 .env 中配置 DZS3080_API_KEY
    dzs3080_vision_model: str = "qwen2.5-vl-7b-awq"
    dzs3080_text_model: str = "holo3-35b-local"
    # 3080 工具
    dzs3080_mineru_enabled: bool = True
    dzs3080_paddleocr_enabled: bool = True
    dzs3080_omniparser_enabled: bool = True

    # ComfyUI（本地生图）
    comfyui_url: str = "http://localhost:8188"
    comfyui_install_dir: str = r"D:\ComfyUI"  # ComfyUI 安装目录（含 ComfyUI\output\）

    class Config:
        env_file = ".env"


@lru_cache
def get_settings() -> Settings:
    return Settings()
