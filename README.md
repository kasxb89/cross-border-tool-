# 跨境电商自动化工作台 · Cross-Border E-Commerce Workbench

> 一个人做跨境，从选品到上架，原来要两天，现在两小时。<br>
> *From sourcing to listing — what used to take two days now takes two hours.*

---

如果你正在做 eBay 跨境，你一定懂这些痛点：

*If you sell on eBay from China, you know these pains:*

- 每天在 1688 和义乌购上翻几百个商品，手动复制标题价格 / *Manually browsing hundreds of products, copying titles and prices*
- 用翻译软件一句句翻成英文，翻出来还像机翻 / *Machine-translated listings that sound robotic*
- 算售价全靠 Excel，搞不清 eBay 扣多少、PayPal 扣多少、关税多少 / *Spreadsheet pricing — never sure about the real fees*
- 商品图不够好，找美工又贵又慢 / *Mediocre product photos, hiring designers is slow and expensive*
- 最后导出 CSV 上架，格式还经常不对 / *CSV export formatting issues when listing*

**这个工具把上面全部自动化了。你只需要点几下鼠标。**
*This tool automates it all. Just a few clicks.*

---

## 一句话说清楚 / TL;DR

**选品 → AI 写文案 → AI 算定价 → AI 生成商品图 → 一键导出 eBay CSV**

五个步骤，一个面板，全部搞定。
*Five steps, one dashboard, done.*

![选品](docs/screenshots/01-sourcing.png)

---

## 能帮你做什么 / What It Does

### 1. 一键选品 / One-Click Sourcing

输入关键词，点开始，系统会自动打开浏览器帮你搜索 1688 和义乌购，把商品信息全部抓回来。标题、价格、图片、规格、发货地址，一个不落。

*Enter keywords, hit start. The system opens a browser, searches 1688 and Yiwugo, and pulls back everything: titles, prices, images, specs, shipping addresses.*

**省多少时间？** 原来手动翻 10 页搜索结果、复制 50 个商品，至少半小时。现在输入关键词点一下，3 分钟搞定。

*Used to take 30+ minutes to browse 10 pages and copy 50 products. Now it's 3 minutes.*

支持 1688 和义乌购两个渠道，还可以扩展更多。
*Supports 1688 and Yiwugo. More channels can be added.*

### 2. 商品管理 / Product Management

抓回来的商品用卡片展示，大图、价格、来源清清楚楚。点进去能看到完整详情——规格参数、商品描述、所有图片、发货地址。

*Card-style product list with images, prices, and source labels. Click for full details: specs, descriptions, all images, shipping info.*

![商品列表](docs/screenshots/02-products.png)

![image-20260706021120791](docs/README.assets/image-20260706021120791.png)

不用再打开原始网页一个一个看了。*No more opening the original product pages one by one.*

### 3. AI 写英文文案 / AI Copywriting

选好商品，选平台（eBay / Amazon / Shopify），点生成，AI 自动写出地道的英文标题、卖点、描述。

*Pick a product, choose a platform, click generate. AI writes authentic English titles, bullet points, and descriptions.*

![AI改文案](docs/screenshots/03-copy.png)

**为什么好用？ / Why it works:**
- 不是机翻，是 AI 根据商品特征重新创作的 / *Not translation — AI rewrites from scratch*
- 可以修改提示词，定制风格 / *Editable prompts, customizable style*
- 生成完还能手动编辑微调 / *Edit the results before saving*
- 历史记录自动保存，随时找回 / *Auto-saved history, never lost*

原来一个商品写 Listing 要 10-15 分钟，现在 30 秒。
*Used to be 10-15 min per listing. Now 30 seconds.*

### 4. 定价不再靠猜 / Smart Pricing, No Guessing

你不需要手动算 eBay 扣多少、PayPal 扣多少、美国海关收多少税。点一下「计算」，系统自动把每项费用列得明明白白。

*No more manual calculations for eBay fees, PayPal fees, or US customs. Click "Calculate" and see every cost item broken down.*

![image-20260706021226110](docs/README.assets/image-20260706021226110.png)

![image-20260706020949317](docs/README.assets/image-20260706020949317.png)

**每一项费用都有解释**，鼠标悬停在 ? 上就能看到这笔钱是干嘛的。比如：

*Hover over the ? icon next to each fee for a detailed explanation:*

- 美国关税为什么是 17.5%？因为 2025 年 8 月起 $800 免税额度取消了
- PayPal 为什么比想象的多？因为还有一个 3% 的汇率加价是隐藏的

定价结果自动保存，下次打开还在，不用重复算。
*Results are cached — no need to recalculate.*

### 5. AI 生成商品图 / AI Product Images

不用找美工，不用学 PS。选商品、选风格（白底图 / 场景图 / 多角度），AI 自动出图。

*No designer needed. Pick a product, choose a style (white background / lifestyle / multi-angle), and AI generates the images.*

![AI生图](docs/screenshots/05-genimg.png)

![cross_border_00001_](docs/README.assets/cross_border_00001_.png)

![Bluetooth_Earbud_00001_](docs/README.assets/Bluetooth_Earbud_00001_.png)

![cross_border_00004_](docs/README.assets/cross_border_00004_.png)

本地运行，不出电脑，图片自动保存到商品目录。生成 100 张图不花一分钱。
*Runs locally on your machine. Zero cost for unlimited images.*

### 6. 流水线上架 / Assembly-Line Listing

只有完成「改文案」和「换图」的商品，才会出现在这里。保证你上架的都是准备好的。

*Only products that have both rewritten copy and generated images appear here. Every listing is ready to go.*

![上架eBay](docs/screenshots/06-ebay.png)

一键导出 CSV，直接上传 eBay。*One-click CSV export for eBay.*

### 7. 系统配置 / Settings

所有费率、模型、密钥集中管理。

*Centralized management for all fee rates, AI models, and API keys.*

![系统配置](docs/screenshots/07-settings.png)

---

## 真实效率对比 / Real Efficiency Gains

| 环节 / Task | 手动 / Manual | 用这个工具 / With This Tool |
|-------------|--------------|---------------------------|
| 搜索 10 个关键词，收集 100 个商品 / Source 100 products | 2-3 小时 | 5-10 分钟 |
| 写 10 个英文 Listing / Write 10 listings | 2 小时 | 5 分钟 |
| 算 10 个商品的定价 / Price 10 products | 1 小时 | 2 分钟 |
| 做 10 个白底图 / Create 10 product photos | 找美工 2-3 天 | 10 分钟 |
| 导出 eBay CSV / Export CSV | 30 分钟 | 10 秒 |
| **总计 / Total** | **几天 / Days** | **半小时 / 30 min** |

---

## 费率说明 / Fee Reference

系统内置的定价参数定期更新。当前（2026 年 7 月）费率如下，可在系统配置中调整：

*Built-in pricing parameters are regularly updated. Current rates (July 2026) below, adjustable in Settings:*

| 费用 / Fee | 费率 / Rate | 备注 / Note |
|-----------|------------|------------|
| eBay 成交费 / Final Value Fee | 12.7% + $0.40 | 电子配件，有店铺 / Electronics, Store subscriber |
| PayPal 收款 / PayPal | 4.4% + $0.30 | 跨境交易 / Cross-border |
| PayPal 汇率加价 / FX Markup | ~3% | 容易被忽略的隐藏成本 / Hidden cost |
| 美国进口关税 / US Import Duty | ~17.5% | 2025.8 起所有包裹都要交 / No more de minimis |
| 中美物流 / Shipping | ~¥30/pc | ePacket / Air DDP |

---

## 快速开始 / Quick Start

### 你需要有 / Requirements

- Windows / Mac / Linux
- Chrome 浏览器
- Python 3.12+ & Node.js 18+

### 三步跑起来 / 3 Steps

**1. 装依赖 / Install**

```bash
pip install -r requirements.txt   # 后端 / Backend
npm install                        # 前端 / Frontend
```

**2. 配置 / Configure**

复制 `.env.example` 为 `.env`，填上 Chrome 路径和 API Key（可选）。
*Copy `.env.example` to `.env`, fill in your Chrome path and API keys (optional).*

**3. 启动 / Start**

```bash
python -m uvicorn main:app --host 0.0.0.0 --port 8000   # API
npm run dev                                               # Frontend → :3000
```

浏览器打开 `http://localhost:3000` 就能用了。
*Open `http://localhost:3000` and you're ready.*

---

## 常见问题 / FAQ

**Q：会不会被 1688 封？** / *Will 1688 ban me?*
A：用的是真实 Chrome 浏览器，模拟人类操作（随机鼠标轨迹、变速滚动、打字间隔），跟真人浏览一样。建议不要开得太频繁。
*Uses real Chrome with human-like behavior. Just don't scrape too aggressively.*

**Q：AI 功能要钱吗？** / *Do AI features cost money?*
A：文案、定价用的是自建 GPU 服务器，不花钱。生图用的 ComfyUI 也是本地跑，不用云服务。
*No. Copy and pricing run on self-hosted GPU. Image generation runs locally via ComfyUI.*

**Q：能加其他货源吗？** / *Can I add other sourcing channels?*
A：可以。渠道是可扩展的，淘宝、拼多多、AliExpress 都可以接入。
*Yes. The channel system is extensible.*

**Q：数据安全吗？** / *Is my data secure?*
A：所有数据都在你自己的电脑上，不上传任何云服务。API Key 加密存储在本地数据库。
*Everything stays on your machine. API keys are encrypted at rest.*

---

## 联系我 / Contact

| 方式 / Method | |
|--------------|------|
| 微信 / WeChat | `Java-seniorDs` |
| 手机 / Phone | `18202425937` |
| 二维码 / QR Code | ![6b8d435d2282b7914cc94e2d25fe87bf](docs/README.assets/6b8d435d2282b7914cc94e2d25fe87bf.jpg) |

---

## License

MIT
