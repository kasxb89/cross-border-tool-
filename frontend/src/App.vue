<template>
  <div class="app">
    <!-- 侧边栏 -->
    <aside class="sidebar">
      <div class="side-brand">
        <span class="side-logo">&#9881;</span>
        <div>
          <div class="side-title">跨境电商</div>
          <div class="side-sub">选品 & 上架</div>
        </div>
      </div>

      <nav class="side-nav">
        <a v-for="m in menu" :key="m.key"
          :class="['nav-item', { active: activeMenu === m.key }]"
          @click="activeMenu = m.key">
          <span class="nav-icon">{{ m.icon }}</span>
          {{ m.label }}
          <span v-if="m.badge" class="nav-badge">{{ m.badge }}</span>
        </a>
      </nav>

      <div class="side-footer">
        <span class="dot" :class="apiOnline ? 'on' : 'off'"></span> API
      </div>
    </aside>

    <!-- 主区域 -->
    <main class="content" v-if="activeMenu !== 'detail'">

      <!-- ========== 选品 ========== -->
      <section v-if="activeMenu === 'sourcing'" class="sourcing-page">
        <!-- 顶部统计条 -->
        <div class="src-stats">
          <div class="src-stat-item">
            <div class="src-stat-num">{{ productTotal }}</div>
            <div class="src-stat-label">已入库商品</div>
          </div>
          <div class="src-stat-item">
            <div class="src-stat-num">{{ channels.filter(c=>c.available).length }}<span style="font-size:13px;color:#ccc">/{{ channels.length }}</span></div>
            <div class="src-stat-label">可用渠道</div>
          </div>
          <div class="src-stat-item">
            <div class="src-stat-num" style="display:flex;align-items:center;gap:6px">
              <span :class="['src-live-dot', browserOk?'on':'off']"></span>
              {{ browserOk ? '已连接' : '断开' }}
            </div>
            <div class="src-stat-label">Chrome CDP</div>
          </div>
        </div>

        <!-- 主配置区 -->
        <div class="src-main-card">
          <!-- 渠道选择器 -->
          <div class="src-section">
            <div class="src-section-label">选择渠道</div>
            <div class="src-chan-group">
              <div v-for="ch in channels" :key="ch.key"
                :class="['src-chan-card', { active: sourcingChannel === ch.key, off: !ch.available }]"
                @click="ch.available && (sourcingChannel = ch.key)">
                <span class="src-chan-icon">{{ channelIcon(ch.key) }}</span>
                <div>
                  <div class="src-chan-name">{{ ch.name }}</div>
                  <div class="src-chan-desc">{{ ch.available ? ch.desc : '即将上线' }}</div>
                </div>
                <span v-if="sourcingChannel===ch.key" class="src-chan-check">&#10003;</span>
              </div>
            </div>
          </div>

          <!-- 关键词 -->
          <div class="src-section">
            <div class="src-section-label">输入关键词 <span class="src-kw-hint">{{ keywordList.length }} 个 · Enter 换行</span></div>
            <textarea v-model="sourcingKeywords"
              placeholder="蓝牙耳机&#10;充电宝&#10;手机壳&#10;..."
              class="src-textarea" rows="5"></textarea>
            <div class="src-quick-row">
              <span class="src-quick-prefix">快捷</span>
              <span v-for="k in quickKeywords" :key="k" class="kw-chip" @click="addQuickKeyword(k)">{{ k }}</span>
            </div>
          </div>

          <!-- 已输入 tags -->
          <div v-if="keywordList.length" class="src-tags-area">
            <span v-for="k in keywordList" :key="k" class="kw-tag">{{ k }}<button @click="removeKeyword(k)" class="kw-tag-x">&times;</button></span>
          </div>

          <!-- 底部操作栏 -->
          <div class="src-bottom-bar">
            <div class="src-pages-row">
              <span class="src-pages-label">每词抓取</span>
              <div class="page-stepper">
                <button @click="sourcingPages>1&&sourcingPages--" :disabled="sourcingPages<=1" class="step-btn">−</button>
                <span class="page-val">{{ sourcingPages }}</span>
                <button @click="sourcingPages<5&&sourcingPages++" :disabled="sourcingPages>=5" class="step-btn">+</button>
              </div>
              <span class="src-pages-label">页</span>
            </div>
            <button @click="runSourcingScrape" :disabled="sourcingBusy||!keywordList.length" class="src-go-btn">
              <span v-if="sourcingBusy" class="spinner"></span>
              {{ sourcingBusy ? '正在抓取...' : '开始抓取 '+(sourcingChannel==='1688'?'1688':'义乌购')+' 商品' }}
            </button>
          </div>
        </div>

        <!-- 实时进度 -->
        <div v-if="sourcingJobId" class="src-progress-card">
          <div class="src-prog-header">
            <div class="src-prog-left">
              <span :class="['src-prog-dot', sourcingJobStatus]"></span>
              <span class="src-prog-title">{{ sourcingJobStatus==='running'?'正在抓取':sourcingJobStatus==='done'?'抓取完成':'抓取失败' }}</span>
              <span class="src-prog-id">{{ sourcingJobId }}</span>
            </div>
            <div class="src-prog-right">
              <span class="src-prog-stat"><b>{{ savedCount }}</b> 入库</span>
              <span class="src-prog-stat"><b>{{ sourcingLogs.length }}</b> 行日志</span>
            </div>
          </div>
          <div class="log-box" ref="srcLogBox" style="height:220px">
            <div v-for="(l,i) in sourcingLogs" :key="i" :class="logClass(l)">{{ l }}</div>
          </div>
          <div v-if="sourcingJobStatus!=='running'" class="src-prog-actions">
            <button @click="finishSourcing" class="btn btn-blue">查看商品</button>
            <button @click="sourcingJobId=null;sourcingJobStatus=''" class="btn btn-outline">重新抓取</button>
          </div>
        </div>
      </section>

      <!-- ========== 商品列表 ========== -->
      <section v-if="activeMenu === 'products'">
        <div class="prod-head">
          <h2>商品列表 <span class="hint">{{ productTotal }} 件</span></h2>
          <div class="prod-filters">
            <input v-model="prodFilter" @keyup.enter="loadProducts()" placeholder="搜索标题..." class="inp" style="width:180px" />
            <button @click="loadProducts()" class="btn btn-outline">刷新</button>
          </div>
        </div>

        <!-- 卡片网格 -->
        <div class="card-grid">
          <div v-for="p in products" :key="p.id" class="prod-card" @click="openDetail(p)">
            <div class="card-img">
              <img v-if="firstImage(p)" :src="firstImage(p)" @error="onImgErr($event)" />
              <span v-else class="no-img">无图</span>
              <span class="card-src">{{ p.source_url?.includes('yiwugo') ? '义乌购' : '1688' }}</span>
            </div>
            <div class="card-body">
              <div class="card-title" :title="p.title">{{ p.title?.substring(0, 60) || '-' }}</div>
              <div class="card-price">
                <span class="price-now">{{ p.price_min ? '¥'+Number(p.price_min).toFixed(2) : '-' }}</span>
                <span v-if="p.price_max && p.price_max !== p.price_min" class="price-max"> ~ ¥{{ Number(p.price_max).toFixed(2) }}</span>
              </div>
              <div class="card-meta">
                <span>起批 {{ p.min_order || '-' }}{{ getRaw(p,'metric') || '件' }}</span>
                <span v-if="getRaw(p,'sale_count')" class="sales">成交 {{ fmtNum(getRaw(p,'sale_count')) }}</span>
              </div>
              <div class="card-acts">
                <button @click.stop="triggerAI('vision', p.id)" title="AI视觉分析">视觉</button>
                <button @click.stop="triggerAI('price', p.id)" title="AI定价">定价</button>
                <button @click.stop="triggerAI('copy', p.id)" title="AI改文案">文案</button>
                <button @click.stop="triggerAI('image', p.id)" title="AI生商品图">生图</button>
                <button @click.stop="triggerAI('ebay', p.id)" title="上架eBay" class="act-ebay">eBay</button>
              </div>
            </div>
          </div>
          <div v-if="!products.length" class="empty-hint">暂无商品，先去「选品」抓取</div>
        </div>

        <div class="pager" v-if="productTotal > pageSize">
          <button :disabled="page<=1" @click="page--; loadProducts()">上一页</button>
          <span>{{ page }} / {{ Math.ceil(productTotal/pageSize) }}</span>
          <button :disabled="page*pageSize >= productTotal" @click="page++; loadProducts()">下一页</button>
        </div>
      </section>

      <!-- ========== AI 视觉分析 ========== -->
      <section v-if="activeMenu === 'vision'">
        <h2>AI 视觉分析</h2>
        <p class="hint">选择商品，用 Ollama 视觉模型自动生成英文标题、卖点和描述</p>
        <div class="card-grid" style="margin-top:12px">
          <div v-for="p in products" :key="p.id" class="prod-card">
            <div class="card-img">
              <img v-if="firstImage(p)" :src="firstImage(p)" @error="onImgErr($event)" />
              <span v-else class="no-img">无图</span>
            </div>
            <div class="card-body">
              <div class="card-title" :title="p.title">{{ p.title?.substring(0, 40) || '-' }}</div>
              <button @click="triggerAI('vision', p.id)" class="btn btn-blue btn-sm" style="width:100%;margin-top:6px">开始分析</button>
            </div>
          </div>
        </div>
      </section>

      <!-- ========== AI 定价 ========== -->
      <section v-if="activeMenu === 'pricing'">
        <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:16px">
          <div>
            <h2 style="margin:0">AI 定价</h2>
            <p style="font-size:12px;color:#999;margin:4px 0 0">成本 → 建议售价 · AI 智能定价 · 已缓存 {{ Object.keys(priceResults).length }} 条</p>
          </div>
          <div style="display:flex;gap:8px;align-items:center">
            <select v-model="pricingCategory" class="cfg-select" style="width:120px" @change="pricingPage=1">
              <option value="">全部分类</option>
              <option v-for="c in pricingCategories" :key="c" :value="c">{{ c }}</option>
            </select>
            <input v-model="pricingSearch" placeholder="搜索商品..." class="inp" style="width:180px" @input="pricingPage=1" />
            <button @click="batchPriceAll" :disabled="pricingBusy" class="btn-go">
              {{ pricingBusy ? '定价中...' : '全部定价' }}
            </button>
          </div>
        </div>

        <div v-if="!pricingPageProducts.length" style="text-align:center;padding:80px 20px;color:#ccc;font-size:14px">
          暂无商品
        </div>

        <div v-for="p in pricingPageProducts" :key="p.id" class="price-row">
          <div class="price-row-main">
            <img v-if="firstImage(p)" :src="firstImage(p)" class="price-row-img" @error="onImgErr($event)" />
            <div class="price-row-info">
              <div class="price-row-title">{{ p.title?.substring(0, 80) }}</div>
              <div class="price-row-meta">
                <span>{{ p.source_url?.includes('yiwugo') ? '义乌购' : '1688' }}</span>
                <span>起批 {{ p.min_order || '-' }}</span>
              </div>
            </div>
            <div class="price-row-cost">
              <div class="price-label">进货价</div>
              <div class="price-val">¥{{ Number(p.price_min||0).toFixed(2) }}</div>
            </div>

            <!-- 箭头 + 建议售价 -->
            <div class="price-row-arrow">→</div>

            <div class="price-row-result" v-if="priceResults[p.id]">
              <div class="price-label">{{ priceResults[p.id]._fromDB ? '上次定价' : '建议售价' }}</div>
              <div class="price-suggest">${{ Number(priceResults[p.id].suggested_price_usd).toFixed(2) }}</div>
              <div class="price-profit" :class="{ good: priceResults[p.id].estimated_profit_cny > 0 }">
                利润 ¥{{ Number(priceResults[p.id].estimated_profit_cny||0).toFixed(0) }}
              </div>
            </div>
            <div class="price-row-result empty" v-else>
              <span style="color:#ccc;font-size:12px">点击右侧按钮计算</span>
            </div>

            <button @click="priceOne(p)" :disabled="pricingBusy" class="price-btn">
              {{ pricingBusy ? '···' : '计算' }}
            </button>
          </div>

          <!-- 展开明细 -->
          <div v-if="priceResults[p.id]?.cost_breakdown" class="price-breakdown">
            <div v-for="(v,k) in priceResults[p.id].cost_breakdown" :key="k" class="price-bd-item">
              <span class="bd-label">{{ k }}</span>
              <span class="bd-val">{{ typeof v === 'number' ? '¥'+Number(v).toFixed(2) : v }}</span>
            </div>
            <div v-if="priceResults[p.id]?.analysis" class="price-analysis">{{ priceResults[p.id].analysis }}</div>
          </div>
          <div v-if="priceResults[p.id]?.error" class="price-breakdown error">
            {{ priceResults[p.id].error }}
          </div>
        </div>

        <!-- 翻页 -->
        <div class="pager" v-if="pricingTotalPages > 1" style="margin-top:16px">
          <button :disabled="pricingPage<=1" @click="pricingPage--">上一页</button>
          <span>{{ pricingPage }} / {{ pricingTotalPages }}</span>
          <button :disabled="pricingPage>=pricingTotalPages" @click="pricingPage++">下一页</button>
        </div>

        <!-- 定价详情弹窗 -->
        <div v-if="pricingModal" class="price-modal-overlay" @click.self="pricingModal=null">
          <div class="price-modal">
            <button class="price-modal-close" @click="pricingModal=null">&times;</button>

            <!-- 商品信息 -->
            <div class="pm-product">
              <img v-if="firstImage(pricingModal)" :src="firstImage(pricingModal)" class="pm-img" />
              <div>
                <div class="pm-title">{{ pricingModal.title }}</div>
                <div class="pm-cost">进货价 <b>¥{{ Number(pricingModal.price_min||0).toFixed(2) }}</b> · 起批 {{ pricingModal.min_order || '-' }}件</div>
              </div>
            </div>

            <!-- 进度动画 -->
            <div v-if="!priceResults[pricingModal.id] && pricingBusy" class="pm-loading">
              <div class="pm-spinner"></div>
              <p>正在调用 AI 智能定价 分析定价...</p>
              <div class="pm-steps">
                <div class="pm-step done">✓ 获取商品成本</div>
                <div class="pm-step done">✓ 查询运费模板</div>
                <div :class="['pm-step', pricingSteps.length>0?'done':'active']">◉ 计算平台费用</div>
                <div :class="['pm-step', pricingSteps.length>1?'done':'']">◉ 汇率换算 & 利润率</div>
                <div :class="['pm-step', pricingSteps.length>2?'done':'']">○ 生成定价建议</div>
              </div>
            </div>

            <!-- 定价结果 -->
            <div v-if="priceResults[pricingModal.id]" class="pm-result">
              <div class="pm-result-header">
                <div class="pm-final-price">
                  <span class="pm-final-label">eBay 建议售价</span>
                  <span class="pm-final-num">${{ Number(priceResults[pricingModal.id].suggested_price_usd).toFixed(2) }} USD</span>
                </div>
                <div class="pm-profit-badge" :class="{ good: priceResults[pricingModal.id].estimated_profit_cny > 0 }">
                  预估利润 ¥{{ Number(priceResults[pricingModal.id].estimated_profit_cny||0).toFixed(2) }}
                </div>
              </div>

              <div class="pm-section">
                <h4>成本明细</h4>
                <table class="pm-table">
                  <tbody>
                    <tr v-for="(v,k) in priceResults[pricingModal.id].cost_breakdown" :key="k">
                      <td class="pm-td-label">
                        {{ k }}
                        <span class="pm-tip" :data-tip="costDesc(k)">?</span>
                      </td>
                      <td class="pm-td-val">{{ fmtCost(k, v) }}</td>
                    </tr>
                  </tbody>
                </table>
              </div>

              <div class="pm-section">
                <h4>费率说明</h4>
                <div class="pm-rates">
                  <div class="pm-rate-item">
                    <span class="pm-rate-name">eBay 成交费</span>
                    <span class="pm-rate-pct">{{ ((sysConfig?.pricing?.ebay_commission_rate||0.13)*100).toFixed(1) }}%</span>
                    <span class="pm-rate-desc">按成交价（含运费）收取，不同品类费率不同</span>
                  </div>
                  <div class="pm-rate-item">
                    <span class="pm-rate-name">PayPal 手续费</span>
                    <span class="pm-rate-pct">{{ ((sysConfig?.pricing?.paypal_rate||0.044)*100).toFixed(1) }}%</span>
                    <span class="pm-rate-desc">+ 固定 ${{ sysConfig?.pricing?.paypal_fixed_fee_usd||0.30 }}</span>
                  </div>
                  <div class="pm-rate-item">
                    <span class="pm-rate-name">国内运费</span>
                    <span class="pm-rate-pct">¥{{ sysConfig?.pricing?.shipping_cost_cny||25 }}</span>
                    <span class="pm-rate-desc">1688/义乌 → 国内中转仓预估</span>
                  </div>
                  <div class="pm-rate-item">
                    <span class="pm-rate-name">目标利润率</span>
                    <span class="pm-rate-pct">{{ (sysConfig?.pricing?.target_profit_margin||0.30)*100 }}%</span>
                    <span class="pm-rate-desc">可在系统配置中调整</span>
                  </div>
                </div>
              </div>

              <div v-if="priceResults[pricingModal.id]?.analysis" class="pm-analysis">
                <h4>AI 分析</h4>
                <p>{{ priceResults[pricingModal.id].analysis }}</p>
              </div>

              <div v-if="priceResults[pricingModal.id]?.channel" class="pm-model">
                <!-- 定价模型隐藏 -->
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- ========== AI 改文案 ========== -->
      <section v-if="activeMenu === 'copy'" class="copy-page">
        <h2>AI 改写文案</h2>

        <div style="display:flex;align-items:center;gap:10px;margin-bottom:14px">
          <input v-model="copySearch" placeholder="搜索商品..." class="inp" style="width:200px" />
          <span class="hint" v-if="filteredProducts.length">{{ filteredProducts.length }} 件</span>
        </div>
        <div class="copy-prod-grid">
          <div v-for="p in filteredProducts" :key="p.id"
            :class="['copy-card', { sel: copyProductId === p.id }]"
            @click="copyProductId = p.id">
            <div class="copy-card-img">
              <img v-if="firstImage(p)" :src="firstImage(p)" @error="onImgErr($event)" />
              <span v-else class="no-img">无图</span>
            </div>
            <div class="copy-card-title">{{ p.title?.substring(0, 40) }}</div>
            <div class="copy-card-price">¥{{ Number(p.price_min||0).toFixed(2) }}</div>
            <div class="copy-card-src">{{ p.source_url?.includes('yiwugo') ? '义乌购' : '1688' }}</div>
          </div>
          <div v-if="!filteredProducts.length" class="c-dim" style="text-align:center;padding:20px;grid-column:1/-1">无匹配商品</div>
        </div>

        <div class="copy-params" v-if="copyProductId">
          <select v-model="copyPlatform" class="cfg-select" style="width:100px">
            <option value="ebay">eBay</option><option value="amazon">Amazon</option>
            <option value="shopify">Shopify</option>
          </select>
          <select v-model="copyType" @change="onCopyTypeChange" class="cfg-select" style="width:100px">
            <option value="title">标题</option><option value="bullets">卖点</option>
            <option value="description">描述</option><option value="full">完整Listing</option>
          </select>
          <select v-model="copyLang" class="cfg-select" style="width:90px">
            <option value="en">EN</option><option value="zh">中文</option><option value="de">DE</option>
          </select>
          <span style="font-size:11px;color:#999">温度</span>
          <input v-model.number="copyTemp" type="range" min="0" max="1" step="0.1" style="width:60px" />
          <span style="font-size:11px;color:#999">{{ copyTemp }}</span>
        </div>

        <div class="copy-tpl-tabs" v-if="copyProductId">
          <span v-for="t in promptTemplates" :key="t.key"
            :class="['copy-tpl-tab', { active: copyTplActive === t.key }]"
            @click="copyTplActive = t.key; copyPrompt = t.value">{{ t.label }}</span>
          <span :class="['copy-tpl-tab', { active: copyTplActive === 'custom' }]"
            @click="copyTplActive = 'custom'">自定义</span>
        </div>

        <textarea v-if="copyProductId" v-model="copyPrompt" class="copy-prompt-input" rows="4"
          placeholder="输入提示词... {title} {price} {platform} {shop}"></textarea>

        <div v-if="copyProductId" style="margin:8px 0">
          <button @click="runCopyRewrite" :disabled="copyBusy" class="btn-go">
            {{ copyBusy ? '生成中...' : '生成文案' }}
          </button>
        </div>

        <div v-if="copyResult" class="copy-result-box">
          <div class="copy-result-meta">
            <span>{{ copyTypeName }} · {{ copyPlatform }}</span>
            <span style="margin-left:auto;display:flex;gap:6px">
              <button @click="copyToClipboard(copyResult)" class="btn btn-sm">复制</button>
              <button @click="saveCopyHistory()" class="btn btn-sm btn-blue">保存</button>
              <button @click="runCopyRewrite()" class="btn btn-sm btn-outline">重新生成</button>
            </span>
          </div>
          <textarea v-model="copyResult" class="copy-result-edit" rows="8"></textarea>
        </div>

        <div v-if="copyHistory.length" style="margin-top:16px">
          <h3 style="font-size:12px;font-weight:600;color:#999;margin-bottom:6px">
            历史 <button @click="copyHistory=[]" style="margin-left:6px;background:none;border:none;color:#e74c3c;cursor:pointer;font-size:10px">清空</button>
          </h3>
          <div v-for="(h,i) in copyHistory.slice(0,20)" :key="i" class="copy-hist-item" @click="copyResult=h.result;copyProductId=h.productId">
            <span class="copy-hist-time">{{ h.time }}</span>
            <span class="copy-hist-type">{{ h.type }}·{{ h.platform }}</span>
            <span class="copy-hist-title">{{ h.productTitle?.substring(0, 30) }}</span>
          </div>
        </div>
      </section>

      <!-- ========== AI 生图 ========== -->
      <section v-if="activeMenu === 'genimg'">
        <h2>AI 生成商品图
          <span :class="['dot', comfyOnline?'on':'off']" style="display:inline-block;width:6px;height:6px;border-radius:50%;margin:0 8px"></span>
          <span style="font-size:11px;font-weight:400;color:#999">{{ comfyOnline ? 'ComfyUI 已连接' : 'ComfyUI 未连接' }}</span>
        </h2>

        <div style="display:flex;align-items:center;gap:10px;margin-bottom:14px">
          <input v-model="genSearch" placeholder="搜索商品..." class="inp" style="width:200px" />
          <select v-model="genStyle" class="cfg-select" style="width:120px">
            <option value="white_bg">白底图</option>
            <option value="lifestyle">场景图</option>
            <option value="multi_angle">多角度</option>
          </select>
        </div>

        <div class="copy-prod-grid">
          <div v-for="p in filteredGenProducts" :key="p.id" class="copy-card" @click="genProductId=p.id">
            <div class="copy-card-img">
              <img v-if="firstImage(p)" :src="firstImage(p)" @error="onImgErr($event)" />
              <span v-else class="no-img">无图</span>
            </div>
            <div class="copy-card-title">{{ p.title?.substring(0, 40) }}</div>
            <div class="copy-card-price">¥{{ Number(p.price_min||0).toFixed(2) }}</div>
            <button v-if="genProductId===p.id" @click.stop="runImageGen(p)" :disabled="genBusy" class="btn btn-blue btn-sm" style="margin:4px 8px 6px">
              {{ genBusy ? '生成中...' : '生成图片' }}
            </button>
          </div>
        </div>

        <div v-if="genProductId" style="margin-top:12px">
          <div class="copy-prompt-input" style="font-size:11px;color:#999;padding:8px 12px;background:#fafbfc;border-radius:6px">
            提示词：{{ genPrompt || '（使用商品标题自动生成）' }}
          </div>
          <input v-model="genPrompt" placeholder="自定义提示词（可选）" class="inp" style="width:100%;margin-top:6px" />
          <button @click="genProductId && runImageGen(products.find(p=>p.id===genProductId))" :disabled="!genProductId||genBusy" class="btn-go" style="margin-top:8px">
            {{ genBusy ? 'ComfyUI 生成中...' : '开始生成' }}
          </button>
        </div>

        <div v-if="genImages.length" style="margin-top:16px">
          <h3 style="font-size:12px;font-weight:600;color:#333;margin-bottom:8px">生成结果</h3>
          <div style="display:flex;gap:8px;flex-wrap:wrap">
            <img v-for="(img,i) in genImages" :key="i" :src="img.startsWith('http')||img.startsWith('/')?img:'/images/'+img.split('\\\\').pop()" style="width:200px;height:200px;object-fit:cover;border-radius:8px;border:1px solid #eee" />
          </div>
        </div>
      </section>

      <!-- ========== 上架 eBay ========== -->
      <section v-if="activeMenu === 'ebay'" class="ebay-page">
        <h2>上架 eBay</h2>

        <!-- 流水线状态 -->
        <div class="ebay-pipeline">
          <div class="ep-step done">
            <span class="ep-num">{{ productTotal }}</span>
            <span class="ep-label">已抓取</span>
          </div>
          <span class="ep-arrow">→</span>
          <div :class="['ep-step', copyDoneIds.length ? 'done' : '']">
            <span class="ep-num">{{ copyDoneIds.length }}</span>
            <span class="ep-label">已改文案</span>
          </div>
          <span class="ep-arrow">→</span>
          <div :class="['ep-step', imgDoneIds.length ? 'done' : '']">
            <span class="ep-num">{{ imgDoneIds.length }}</span>
            <span class="ep-label">已换图</span>
          </div>
          <span class="ep-arrow">→</span>
          <div :class="['ep-step', ebayReady.length ? 'ready' : '']">
            <span class="ep-num">{{ ebayReady.length }}</span>
            <span class="ep-label">可上架</span>
          </div>
        </div>

        <!-- 可上架商品 -->
        <div v-if="ebayReady.length" style="margin-top:20px">
          <h3 style="font-size:13px;font-weight:600;color:#333;margin-bottom:12px">可上架商品（{{ ebayReady.length }} 件）— 已完成换图和换文案</h3>
          <div class="ebay-grid">
            <div v-for="p in ebayReady" :key="p.id" class="ebay-item">
              <div class="ebay-item-top">
                <img v-if="firstImage(p)" :src="firstImage(p)" class="ebay-item-img" @error="onImgErr($event)" />
                <div class="ebay-item-info">
                  <div class="ebay-item-title">{{ p.title?.substring(0, 50) }}</div>
                  <div style="display:flex;gap:8px;align-items:center;margin-top:4px">
                    <span class="ebay-item-price">¥{{ Number(p.price_min||0).toFixed(2) }}</span>
                    <span class="ebay-item-src">{{ p.source_url?.includes('yiwugo') ? '义乌购' : '1688' }}</span>
                  </div>
                  <div style="display:flex;gap:8px;margin-top:6px">
                    <span :class="['ebay-badge', getCopyStatus(p.id)?'done':'']">{{ getCopyStatus(p.id) ? '文案✓' : '文案✗' }}</span>
                    <span :class="['ebay-badge', getImgStatus(p.id)?'done':'']">{{ getImgStatus(p.id) ? '图片✓' : '图片✗' }}</span>
                    <span v-if="getListingResult(p.id)" class="ebay-badge listing">已生成Listing</span>
                  </div>
                </div>
              </div>
              <!-- 已生成的 Listing 预览 -->
              <div v-if="getListingResult(p.id)" class="ebay-listing-preview">
                {{ getListingResult(p.id)?.substring(0, 200) }}...
              </div>
              <div class="ebay-item-acts">
                <button @click="viewEbayCopy(p)" class="btn btn-sm btn-outline">查看文案</button>
                <button @click="genEbayListing(p)" class="btn btn-sm btn-blue">生成 Listing</button>
                <button @click="markListed(p.id)" class="btn btn-sm" style="color:#2ecc71">标记已上架</button>
              </div>
            </div>
          </div>
          <div style="margin-top:16px;display:flex;gap:8px">
            <button @click="exportAllCSV" class="btn btn-blue btn-lg">批量导出 CSV</button>
            <button @click="exportEbayReady" class="btn btn-outline btn-lg">仅导出可上架商品</button>
          </div>
        </div>

        <!-- 空状态 -->
        <div v-if="!ebayReady.length" class="ebay-empty">
          <p>还没有可上架的商品</p>
          <p class="ebay-empty-sub">请先去「AI 改文案」和「AI 生图」处理商品，处理完成的商品会出现在这里</p>
        </div>
      </section>

      <!-- ========== 系统配置 ========== -->
      <section v-if="activeMenu === 'settings'" class="settings-page">
        <h2>系统配置</h2>
        <div class="settings-grid">

          <!-- 左栏：AI 模型分配 -->
          <div class="set-card">
            <h3>AI 模型分配</h3>
            <p class="set-desc">为每个任务指定使用的 AI 模型和提供商</p>
            <table class="set-table">
              <thead><tr><th>任务</th><th>提供</th><th>模型</th><th>状态</th><th></th></tr></thead>
              <tbody>
                <tr v-for="m in modelTasks" :key="m.key">
                  <td class="set-task">{{ m.label }}</td>
                  <td><span class="set-provider-tag" :class="m.provider">{{ m.provider }}</span></td>
                  <td><code>{{ m.model }}</code></td>
                  <td><span class="set-status" :class="m.status">{{ m.status==='on'?'在线':'离线' }}</span></td>
                  <td><button @click="testModel(m)" class="btn btn-sm" :disabled="testingModel===m.key">{{ testingModel===m.key ? '...' : '测试' }}</button></td>
                </tr>
              </tbody>
            </table>
            <div v-if="testResult" class="test-result" style="margin-top:8px;font-size:11px;font-family:monospace;background:#1a1a2e;color:#2ecc71;padding:8px;border-radius:4px;max-height:120px;overflow-y:auto">{{ testResult }}</div>
          </div>

          <!-- 右栏：提供商 -->
          <div class="set-card">
            <h3>模型提供商</h3>
            <p class="set-desc">配置各 AI 服务的连接和密钥</p>
            <div class="provider-list">
              <div v-for="p in sysProviders" :key="p.key" class="provider-item">
                <div class="pv-header">
                  <span class="pv-name">{{ p.name }}</span>
                  <span :class="['pv-tag', p.status]">{{ p.status === 'on' ? '连接正常' : '未连接' }}</span>
                </div>
                <div class="pv-row">
                  <label>地址</label>
                  <input :value="p.url" class="inp pv-inp" readonly />
                  <button @click="checkProviderHealth(p)" class="btn btn-sm">{{ p._checking ? '...' : '检测' }}</button>
                </div>
                <div v-if="p.hasKey" class="pv-row">
                  <label>Key</label>
                  <input v-model="p.key" type="password" class="inp pv-inp" placeholder="未配置" />
                  <button @click="saveProviderKey(p)" class="btn btn-sm btn-blue">保存</button>
                </div>
              </div>
            </div>
          </div>

          <!-- 提示词模板 -->
          <div class="set-card">
            <h3>文案提示词模板</h3>
            <p class="set-desc">管理各类文案生成的默认提示词，支持变量替换</p>
            <div v-for="pt in promptTemplates" :key="pt.key" style="margin-bottom:10px">
              <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:2px">
                <label class="cfg-label" style="margin:0">{{ pt.label }}</label>
                <button @click="pt.value = pt.default" class="cfg-reset">恢复默认</button>
              </div>
              <textarea v-model="pt.value" rows="4" class="copy-prompt-input"></textarea>
            </div>
            <button @click="savePromptTemplates" class="btn btn-blue btn-sm">保存模板</button>
            <span class="copy-prompt-hint" style="margin-left:8px">变量: {title} {price} {platform} {shop}</span>
          </div>

          <!-- 3080 工具服务 -->
          <div v-if="sysConfig && sysConfig.tools_3080" class="set-card">
            <div style="display:flex;align-items:center;justify-content:space-between">
              <h3 style="margin:0">3080 工具服务</h3>
              <button @click="checkAllTools" class="btn btn-sm btn-outline">{{ toolsChecking ? '检测中...' : '全部检测' }}</button>
            </div>
            <p class="set-desc" style="margin-top:6px">通过 Tailscale 中继代理的 AI 工具</p>
            <div class="props-grid">
              <div v-for="(t, k) in sysConfig.tools_3080" :key="k" class="prop-item">
                <span :class="['set-status', t._online ? 'on' : 'off']">{{ t._online ? '✓' : '?' }}</span>
                <span>{{ t.label }}</span>
                <span v-if="t._latency" style="font-size:10px;color:#999;margin-left:4px">{{ t._latency }}ms</span>
              </div>
            </div>
          </div>

          <!-- 定价参数 -->
          <div class="set-card">
            <h3>定价参数</h3>
            <p class="set-desc">eBay 售价计算公式默认值</p>
            <div class="props-grid">
              <div v-for="p in pricingParams" :key="p.key" class="prop-item" style="flex-direction:column;align-items:flex-start">
                <span class="prop-k">{{ p.label }}</span>
                <input v-model.number="p.value" type="number" step="0.01" class="inp" style="width:100px" />
              </div>
            </div>
            <button @click="savePricingParams" class="btn btn-blue btn-sm" style="margin-top:8px">保存</button>
          </div>

          <!-- 浏览器 -->
          <div class="set-card">
            <h3>浏览器</h3>
            <p class="set-desc">Chrome CDP 远程调试配置</p>
            <div class="props-grid">
              <div class="prop-item" style="flex-direction:column;align-items:flex-start">
                <span class="prop-k">Chrome 路径</span>
                <input v-model="browserPath" class="inp" style="width:100%" />
              </div>
              <div class="prop-item" style="flex-direction:column;align-items:flex-start">
                <span class="prop-k">CDP 端口</span>
                <input v-model.number="browserPort" type="number" class="inp" style="width:80px" />
              </div>
            </div>
            <button @click="saveBrowserConfig" class="btn btn-blue btn-sm" style="margin-top:8px">保存</button>
          </div>

        </div>
      </section>

      <!-- ========== 日志 ========== -->
      <section v-if="activeMenu === 'logs'">
        <h2>运行日志 <button @click="logs=[]" class="btn btn-outline" style="margin-left:12px">清空</button></h2>
        <div class="log-box">
          <div v-for="(l,i) in logs" :key="i" :class="'log-line '+l.level">
            <span class="log-time">{{ l.time }}</span>{{ l.msg }}
          </div>
          <div v-if="!logs.length" class="c-dim" style="text-align:center;padding:20px">暂无日志</div>
        </div>
      </section>

    </main>

    <!-- ========== 商品详情页 ========== -->
    <div v-if="activeMenu === 'detail' && detailProduct" class="detail-page">
        <div class="dp-topbar">
          <button @click="closeDetail" class="dp-back">&larr; 返回商品列表</button>
        </div>

        <div class="dp-body">
          <!-- 左侧图片 -->
          <div class="dp-images">
            <div class="dp-main-img">
              <img v-if="detailImages.length" :src="detailImages[detailImgIdx]" @error="onImgErr($event)" />
              <span v-else class="no-img">无图</span>
            </div>
            <div v-if="detailImages.length > 1" class="dp-thumbs">
              <img v-for="(img, i) in detailImages" :key="i" :src="img"
                :class="{ active: i === detailImgIdx }"
                @click="detailImgIdx = i" @error="onImgErr($event)" />
            </div>
          </div>

          <!-- 右侧信息 -->
          <div class="dp-info">
            <h1 class="dp-title">{{ detailProduct.title }}</h1>

            <div class="dp-price-row">
              <span class="dp-price">{{ detailProduct.price_min ? '¥'+Number(detailProduct.price_min).toFixed(2) : '-' }}</span>
              <span v-if="detailProduct.price_max && detailProduct.price_max !== detailProduct.price_min"> ~ ¥{{ Number(detailProduct.price_max).toFixed(2) }}</span>
              <span class="dp-moq">起批 {{ detailProduct.min_order || '-' }}{{ getRaw(detailProduct,'metric') || '件' }}</span>
            </div>

            <div class="dp-link">
              <a :href="detailProduct.source_url" target="_blank">{{ detailProduct.source_url?.includes('yiwugo') ? '在义乌购查看原商品' : '在1688查看原商品' }} →</a>
            </div>

            <!-- 规格表格 -->
            <div v-if="parsedSpecs.length" class="dp-section">
              <h3>规格信息</h3>
              <table class="spec-table">
                <thead><tr><th v-for="h in parsedSpecs[0]" :key="h">{{ h }}</th></tr></thead>
                <tbody>
                  <tr v-for="(row, i) in parsedSpecs.slice(1)" :key="i">
                    <td v-for="(cell, j) in row" :key="j">{{ cell }}</td>
                  </tr>
                </tbody>
              </table>
            </div>

            <!-- 属性 -->
            <div v-if="detailAttrs.length" class="dp-section">
              <h3>商品属性</h3>
              <div class="props-grid">
                <div v-for="a in detailAttrs" :key="a[0]" class="prop-item">
                  <span class="prop-k">{{ a[0] }}</span>
                  <span class="prop-v">{{ a[1] }}</span>
                </div>
              </div>
            </div>

            <!-- 描述 -->
            <div v-if="cleanDesc" class="dp-section">
              <h3>商品描述</h3>
              <div class="dp-desc">{{ cleanDesc }}</div>
            </div>

            <!-- 摘要 -->
            <div class="dp-section">
              <h3>摘要</h3>
              <div class="props-grid">
                <div class="prop-item" v-if="getRaw(detailProduct,'shipping_address')">
                  <span class="prop-k">发货地址</span><span class="prop-v">{{ getRaw(detailProduct,'shipping_address') }}</span>
                </div>
                <div class="prop-item" v-if="getRaw(detailProduct,'shop_name')">
                  <span class="prop-k">商铺</span><span class="prop-v">{{ getRaw(detailProduct,'shop_name') }}</span>
                </div>
                <div class="prop-item" v-if="getRaw(detailProduct,'stock')">
                  <span class="prop-k">库存</span><span class="prop-v">{{ getRaw(detailProduct,'stock') }}</span>
                </div>
                <div class="prop-item" v-if="getRaw(detailProduct,'sale_count') && getRaw(detailProduct,'sale_count') !== 99999999999">
                  <span class="prop-k">销量</span><span class="prop-v">{{ fmtNum(getRaw(detailProduct,'sale_count')) }}</span>
                </div>
                <div class="prop-item">
                  <span class="prop-k">入库时间</span><span class="prop-v">{{ detailProduct.created_at?.substring(0,10) }}</span>
                </div>
              </div>
            </div>

            <!-- 操作 -->
            <div class="dp-actions">
              <button @click="triggerAI('vision', detailProduct.id)" class="btn btn-blue">AI视觉分析</button>
              <button @click="triggerAI('price', detailProduct.id)" class="btn btn-blue">AI定价</button>
              <button @click="triggerAI('copy', detailProduct.id)" class="btn btn-blue">改写文案</button>
              <button @click="triggerAI('image', detailProduct.id)" class="btn btn-blue">AI生图</button>
              <button @click="triggerAI('ebay', detailProduct.id)" class="btn act-ebay-btn">上架eBay</button>
            </div>
          </div>
        </div>
      </div>
  </div>
</template>

<script>
const API = '/api'
const PLACEHOLDER = 'data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 viewBox=%220 0 200 200%22%3E%3Crect fill=%22%23f0f0f0%22 width=%22200%22 height=%22200%22/%3E%3Ctext x=%22100%22 y=%22105%22 text-anchor=%22middle%22 fill=%22%23ccc%22 font-size=%2216%22%3Eno image%3C/text%3E%3C/svg%3E'

export default {
  data() {
    return {
      activeMenu: 'sourcing',

      // 状态
      apiOnline: false,

      // 浏览器
      browserOk: false,
      browserPath: '',
      browserPort: 9222,
      showBrowserConfig: false,

      // 选品
      channels: [],
      sourcingChannel: '1688',
      sourcingKeywords: '',
      sourcingPages: 1,
      sourcingBusy: false,
      sourcingJobId: null,
      sourcingJobStatus: '',
      sourcingLogs: [],
      _slIdx: 0,
      quickKeywords: ['蓝牙耳机','充电宝','手机壳','数据线','智能手表','LED灯带','手机支架','蓝牙音箱'],

      // 商品
      products: [], productTotal: 0, page: 1, pageSize: 20, prodFilter: '',

      // 商品详情弹窗
      detailProduct: null,
      detailImgIdx: 0,

      // AI 改文案
      copyProductId: null,
      copySearch: '',
      copyPlatform: 'ebay',
      copyType: 'title',
      copyLang: 'en',
      copyTemp: 0.7,
      copyTokens: 1024,
      copyTplActive: 'title',
      copyPrompt: '',
      copyResult: '',
      copyBusy: false,
      copyHistory: JSON.parse(localStorage.getItem('copy_history') || '[]'),
      imageHistory: JSON.parse(localStorage.getItem('image_history') || '[]'),
      listingResults: JSON.parse(localStorage.getItem('listing_results') || '{}'),

      // AI 定价
      pricingSearch: '',
      pricingBusy: false,
      priceResults: {},
      pricingModal: null,
      pricingSteps: [],
      pricingPage: 1,
      pricingPageSize: 15,
      pricingCategory: '',

      // AI 生图
      genSearch: '',
      genProductId: null,
      genStyle: 'white_bg',
      genPrompt: '',
      genBusy: false,
      genImages: [],
      comfyOnline: false,

      // 系统配置
      sysConfig: null,
      sysProviders: [],
      pricingParams: [],
      testingModel: null,
      testResult: '',
      toolsChecking: false,
      promptTemplates: [
        { key:'title', label:'标题模板', default:'', value:'' },
        { key:'bullets', label:'卖点模板', default:'', value:'' },
        { key:'description', label:'描述模板', default:'', value:'' },
      ],

      // 操作
      busy: false, jobId: null,
      logs: [], _logIdx: 0,
    }
  },

  computed: {
    menu() {
      return [
        { key: 'sourcing', label: '选品', icon: 'S' },
        { key: 'products', label: '商品列表', icon: 'P', badge: this.productTotal || null },
        { key: 'vision', label: 'AI 视觉分析', icon: 'V' },
        { key: 'pricing', label: 'AI 定价', icon: '$' },
        { key: 'copy', label: 'AI 改文案', icon: 'C' },
        { key: 'genimg', label: 'AI 生图', icon: 'G' },
        { key: 'ebay', label: '上架 eBay', icon: 'E' },
        { key: 'settings', label: '系统配置', icon: '*' },
        { key: 'logs', label: '日志', icon: 'L', badge: this.logs.length || null },
      ]
    },
    channelName() {
      const ch = this.channels.find(c => c.key === this.sourcingChannel)
      return ch ? ch.name : this.sourcingChannel
    },
    keywordList() {
      return this.sourcingKeywords.split('\n').map(s=>s.trim()).filter(Boolean)
    },
    // eBay 上架
    copyDoneIds() { return [...new Set(this.copyHistory.map(h => h.productId))] },
    imgDoneIds() { return [...new Set(this.imageHistory.map(h => h.productId))] },
    pricingCategories() {
      const cats = new Set(this.products.map(p => p.category).filter(Boolean))
      return [...cats].sort()
    },
    filteredPricingProducts() {
      let list = this.products
      const q = this.pricingSearch.toLowerCase()
      if (q) list = list.filter(p => p.title?.toLowerCase().includes(q))
      if (this.pricingCategory) list = list.filter(p => p.category === this.pricingCategory)
      return list
    },
    pricingPageProducts() {
      const start = (this.pricingPage - 1) * this.pricingPageSize
      return this.filteredPricingProducts.slice(start, start + this.pricingPageSize)
    },
    pricingTotalPages() {
      return Math.ceil(this.filteredPricingProducts.length / this.pricingPageSize) || 1
    },
    filteredGenProducts() {
      const q = this.genSearch.toLowerCase()
      return this.products.filter(p => !q || p.title?.toLowerCase().includes(q)).slice(0, 30)
    },

    ebayReady() {
      const ids = this.copyDoneIds.filter(id => this.imgDoneIds.includes(id))
      return this.products.filter(p => ids.includes(p.id))
    },

    savedCount() {
      return this.sourcingLogs.filter(l => l.includes('SAVED')).length
    },

    modelTasks() {
      if (!this.sysConfig) return []
      const m = this.sysConfig.models || {}
      return Object.entries(m).map(([k, v]) => ({
        key: k, label: v.label||k, provider: v.provider, model: v.model,
        status: v.online ? 'on' : 'off',
      }))
    },

    // 详情弹窗数据
    detailImages() {
      if (!this.detailProduct) return []
      try {
        const imgs = Array.isArray(this.detailProduct.images) ? this.detailProduct.images : JSON.parse(this.detailProduct.images||'[]')
        return imgs
      } catch { return [] }
    },
    detailAttrs() {
      if (!this.detailProduct) return []
      const raw = this.detailProduct.raw_data
      if (!raw) return []
      try {
        const obj = typeof raw === 'object' ? raw : JSON.parse(raw)
        const attrs = obj.product_attributes || obj.attributes || {}
        return Object.entries(attrs).slice(0, 20)
      } catch { return [] }
    },
    detailSpecs() {
      if (!this.detailProduct) return []
      try {
        const raw = typeof this.detailProduct.raw_data === 'object' ? this.detailProduct.raw_data : JSON.parse(this.detailProduct.raw_data||'{}')
        // 优先 detail_specs，然后 specs
        const s = raw.detail_specs || (Array.isArray(this.detailProduct.specs) ? this.detailProduct.specs : [])
        return Array.isArray(s) ? s : (typeof s === 'object' ? JSON.stringify(s) : [])
      } catch { return [] }
    },
    detailDesc() {
      if (!this.detailProduct) return ''
      try {
        const raw = typeof this.detailProduct.raw_data === 'object' ? this.detailProduct.raw_data : JSON.parse(this.detailProduct.raw_data||'{}')
        return raw.description || ''
      } catch { return '' }
    },

    // 解析规格为表格 [['颜色','价格','库存'], ['黑色','¥24.00','4999'], ...]
    parsedSpecs() {
      const rows = []
      for (const s of this.detailSpecs) {
        if (typeof s !== 'string') continue
        // 匹配: xxx ¥xx.xx 库存xxx
        const matches = s.matchAll(/(\S+)\s*[¥￥]\s*([\d.]+)\s*库存\s*(\d+)/g)
        for (const m of matches) {
          rows.push([m[1], '¥'+m[2], m[3]])
        }
      }
      if (rows.length) {
        rows.unshift(['规格', '价格', '库存'])
      }
      return rows
    },

    filteredProducts() {
      if (!this.copySearch) return this.products.slice(0, 40)
      const q = this.copySearch.toLowerCase()
      return this.products.filter(p => p.title?.toLowerCase().includes(q)).slice(0, 40)
    },
    copyProduct() {
      return this.products.find(p => p.id === this.copyProductId) || null
    },
    copyTypeName() {
      const m = { title:'标题', bullets:'卖点', description:'描述', full:'完整Listing' }
      return m[this.copyType] || this.copyType
    },
    defaultCopyPrompt() {
      const prompts = {
        title: `为以下商品撰写一个 {platform} 英文标题（80字符以内），包含核心关键词，吸引买家点击。

商品信息：
- 中文标题：{title}
- 价格：¥{price}
- 商铺：{shop}

要求：
1. 英文标题，适合{platform}平台
2. 包含材质、功能、适用场景
3. 关键词前置，控制80字符内`,
        bullets: `为以下商品撰写 5 条 {platform} 英文卖点（Bullet Points），每条不超过200字符。

商品信息：
- 中文标题：{title}
- 价格：¥{price}

要求：
1. 每条以大写关键词开头
2. 突出核心卖点、材质、尺寸、功能
3. 每条不超过200字符`,
        description: `为以下商品撰写 {platform} 英文商品描述（300-500词），吸引买家下单。

商品信息：
- 中文标题：{title}
- 价格：¥{price}
- 商铺：{shop}
- 发货地：浙江义乌

要求：
1. 开头吸引注意力的短句
2. 分段介绍功能、材质、规格、适用场景
3. 使用 HTML 标签（<p>, <ul>, <li>）
4. 底部加上售后承诺和发货信息`,
        full: `为以下商品撰写完整的 {platform} Listing：

商品信息：
- 中文标题：{title}
- 价格：¥{price}
- 商铺：{shop}

请输出：
1. Title（80字符内）
2. Bullet Points（5条）
3. Description（300-500词 HTML）
4. Search Terms（后台关键词）
5. Item Specifics（JSON格式）`,
      }
      return prompts[this.copyType] || prompts.title
    },

    // 清洗描述：提取"详细信息"部分
    cleanDesc() {
      const raw = this.detailDesc
      if (!raw) return ''
      // 尝试提取"详细信息"到下一个大标题之间的内容
      const m = raw.match(/详细信息\s*([\s\S]*?)(?:更新时间|商铺公告|商品分类|\n\s*$)/)
      if (m) return m[1].trim().substring(0, 3000)
      // 如果没有"详细信息"，提取不含导航/页脚的纯文本
      const cleaned = raw
        .replace(/手机版[\s\S]*?English/g, '')
        .replace(/首页\s*>\s*[\s\S]*?>\s*/g, '')
        .replace(/搜索\s*AI助手[\s\S]*?排行榜/g, '')
        .replace(/©[\s\S]*$/, '')
        .replace(/\s{3,}/g, '\n')
        .trim()
      return cleaned.substring(0, 3000)
    },
  },

  async mounted() {
    this.checkStatus()
    this.loadChannels()
    this.loadProducts().then(() => this.loadPricingResults())
    this.checkBrowser()
    this.checkComfyUI()
    this.loadSysConfig()
  },

  methods: {
    addLog(msg, level='') {
      this.logs.unshift({ time: new Date().toLocaleTimeString(), msg, level })
      if (this.logs.length > 300) this.logs.pop()
    },

    firstImage(p) {
      try {
        const imgs = Array.isArray(p.images) ? p.images : JSON.parse(p.images||'[]')
        return imgs[0] || null
      } catch { return null }
    },

    onImgErr(e) { e.target.src = PLACEHOLDER },

    getRaw(p, key) {
      try { return typeof p.raw_data === 'object' ? p.raw_data[key] : JSON.parse(p.raw_data||'{}')[key] } catch { return null }
    },

    openDetail(p) {
      this.detailProduct = p
      this.detailImgIdx = 0
      this.activeMenu = 'detail'
    },
    closeDetail() {
      this.detailProduct = null
      this.activeMenu = 'products'
    },

    channelIcon(key) {
      const icons = { '1688': '阿', 'yiwu': '义', 'taobao': '淘', 'aliexpress': '速' }
      return icons[key] || key[0]
    },

    fmtNum(n) {
      if (!n || n === 99999999999) return ''
      if (n >= 10000) return (n/10000).toFixed(1)+'万'
      return String(n)
    },

    logClass(line) {
      if (line.includes('SAVED')||line.includes('Done')||line.includes('DONE')) return 'log-line ok'
      if (line.includes('error')||line.includes('FAIL')||line.includes('Error')) return 'log-line err'
      return 'log-line'
    },

    async api(method, path, body) {
      const opts = { method, headers: {'Content-Type':'application/json'} }
      if (body) opts.body = JSON.stringify(body)
      const r = await fetch(API + path, opts)
      if (!r.ok) throw new Error(await r.text())
      return r.json()
    },

    async checkStatus() {
      try { await this.api('GET', '/keywords'); this.apiOnline = true } catch { this.apiOnline = false }
    },

    async loadProducts() {
      try {
        const d = await this.api('GET', `/products?page=${this.page}&page_size=${this.pageSize}${this.prodFilter ? '&keyword='+encodeURIComponent(this.prodFilter) : ''}`)
        this.products = d.products || []
        this.productTotal = d.total || 0
      } catch { this.products = [] }
    },

    // ==== 选品 ====

    async loadSysConfig() {
      try {
        const c = await this.api('GET', '/system/config')
        this.sysConfig = c
        // 提供商列表
        const pv = c.providers || {}
        this.sysProviders = Object.entries(pv).map(([k, v]) => ({
          key: k, name: v.name||k, url: v.base_url||'',
          hasKey: v.has_key||false, key: v.api_key||'',
          status: v.online ? 'on' : v.configured ? 'on' : 'off',
        }))
        // 初始化提示词模板默认值
        if (this.promptTemplates[0].value === '') {
          this.promptTemplates[0].value = '为以下商品写英文{eBay}标题（80字符内）：\\n商品：{title}\\n价格：¥{price}\\n要求：关键词前置，突出卖点，不用夸张词'
          this.promptTemplates[1].value = '为以下商品写5条英文卖点：\\n商品：{title}\\n要求：每条以•开头，突出功能材质场景，每条不超200字符'
          this.promptTemplates[2].value = '为以下商品写英文描述(300-500词)：\\n商品：{title}\\n价格：¥{price}\\n要求：含功能材质规格场景，用HTML标签，结尾加售后和发货信息'
        }
        this.pricingParams = [
          { key:'shipping', label:'国内运费(¥)', value:c.pricing?.shipping_cost_cny||25 },
          { key:'ebay_commission', label:'eBay佣金率', value:c.pricing?.ebay_commission_rate||0.13 },
          { key:'paypal_rate', label:'PayPal费率', value:c.pricing?.paypal_rate||0.044 },
          { key:'paypal_fixed', label:'PayPal固定费($)', value:c.pricing?.paypal_fixed_fee_usd||0.30 },
          { key:'target_margin', label:'目标利润率', value:c.pricing?.target_profit_margin||0.30 },
        ]
      } catch (e) { this.sysConfig = null }
    },

    async saveProviderKey(p) {
      try {
        await this.api('POST', '/system/config', { section:'providers', key:p.key, value:p.key })
        this.addLog(`${p.name} Key 已保存`, 'ok')
        this.loadSysConfig()
      } catch (e) { this.addLog('保存失败: '+e.message, 'err') }
    },

    async savePricingParams() {
      try {
        const map = { shipping:'shipping', ebay_commission:'ebay_commission', paypal_rate:'paypal_rate', paypal_fixed:'paypal_fixed', target_margin:'target_margin' }
        for (const p of this.pricingParams) {
          const k = map[p.key]
          if (k) await this.api('POST', '/system/config', { section:'pricing', key:k, value:String(p.value) })
        }
        this.addLog('定价参数已保存', 'ok')
      } catch (e) { this.addLog('保存失败: '+e.message, 'err') }
    },

    async checkBrowser() {
      try {
        const s = await this.api('GET', '/browser/status')
        this.browserOk = s.cdp_connected
        this.browserPath = s.chrome_path
        this.browserPort = s.cdp_port
      } catch { this.browserOk = false }
    },

    async testModel(m) {
      this.testingModel = m.key; this.testResult = ''
      try {
        const r = await this.api('POST', '/ai/test-model', { provider: m.provider, model: m.model })
        this.testResult = typeof r === 'string' ? r : JSON.stringify(r, null, 2)
        this.addLog(`${m.label} 测试成功`, 'ok')
      } catch (e) {
        this.testResult = `Error: ${e.message}`
        this.addLog(`${m.label} 测试失败`, 'err')
      }
      this.testingModel = null
    },

    async checkProviderHealth(p) {
      p._checking = true
      try {
        const r = await this.api('GET', '/3080/status')
        p.status = r.online ? 'on' : 'off'
        this.addLog(`${p.name}: ${r.online ? '连接正常' : '无法连接'}`, r.online ? 'ok' : 'err')
      } catch (e) {
        p.status = 'off'
        this.addLog(`${p.name}: ${e.message}`, 'err')
      }
      p._checking = false
    },

    async checkAllTools() {
      this.toolsChecking = true
      const tools = this.sysConfig?.tools_3080 || {}
      for (const k of Object.keys(tools)) {
        const t = tools[k]
        const start = Date.now()
        try {
          await this.api('GET', `/system/tool-check/${k}`)
          t._online = true
          t._latency = Date.now() - start
        } catch {
          t._online = false
        }
      }
      this.toolsChecking = false
      this.addLog('工具检测完成', 'ok')
    },

    async savePromptTemplates() {
      localStorage.setItem('prompt_templates', JSON.stringify(this.promptTemplates.map(p => ({key:p.key,value:p.value}))))
      this.addLog('提示词模板已保存到本地', 'ok')
    },

    async saveBrowserConfig() {
      try {
        await this.api('POST', '/browser/config', {
          chrome_path: this.browserPath,
          chrome_cdp_port: this.browserPort,
        })
        this.addLog('浏览器配置已保存', 'ok')
        this.showBrowserConfig = false
        this.checkBrowser()
      } catch (e) { this.addLog('保存失败: '+e.message, 'err') }
    },

    async loadChannels() {
      try { this.channels = await this.api('GET', '/sourcing/channels') } catch { this.channels = [] }
    },

    // ==== AI 改文案 ====

    onCopyTypeChange() {
      this.copyPrompt = this.defaultCopyPrompt
      this.copyTplActive = 'custom'
    },

    async runCopyRewrite() {
      if (!this.copyProduct) { this.addLog('请先选择商品', 'err'); return }
      if (!this.copyPrompt.trim()) { this.addLog('请输入提示词', 'err'); return }
      this.copyBusy = true; this.copyResult = ''
      const prod = this.copyProduct

      let prompt = this.copyPrompt
        .replace(/{title}/g, prod.title || '')
        .replace(/{price}/g, String(prod.price_min || 0))
        .replace(/{platform}/g, this.copyPlatform)
        .replace(/{shop}/g, this.getRaw(prod, 'shop_name') || '')
        .replace(/{lang}/g, this.copyLang)

      try {
        const r = await this.api('POST', '/ai/copy-rewrite', {
          product_id: prod.id, platform: this.copyPlatform,
          type: this.copyType, lang: this.copyLang,
          prompt: prompt, temperature: this.copyTemp, max_tokens: this.copyTokens,
        })
        this.copyResult = r.result || ''
        this.addLog('生成完成', 'ok')
      } catch (e) {
        this.addLog('生成失败: ' + e.message, 'err')
      }
      this.copyBusy = false
    },

    // ==== eBay 上架 ====

    getCopyStatus(pid) {
      return this.copyHistory.some(h => h.productId === pid)
    },
    getImgStatus(pid) {
      return this.imageHistory.some(h => h.productId === pid)
    },
    getListingResult(pid) {
      return this.listingResults?.[pid] || null
    },

    async viewEbayCopy(p) {
      const entry = this.copyHistory.find(h => h.productId === p.id)
      if (entry) {
        this.copyProductId = p.id
        this.copyResult = entry.result
        this.copyPlatform = entry.platform || 'ebay'
        this.activeMenu = 'copy'
      }
      this.addLog(`查看 #${p.id} 文案`, 'ok')
    },

    async genEbayListing(p) {
      this.addLog(`正在为 #${p.id} 生成 eBay Listing...`, 'info')
      try {
        const r = await this.api('POST', '/ai/copy-rewrite', {
          product_id: p.id, platform: 'ebay', type: 'full',
          lang: 'en', prompt: 'Generate a complete eBay listing', temperature: 0.5, max_tokens: 2048,
        })
        const result = r.result || r.text || ''
        this.listingResults[p.id] = result
        localStorage.setItem('listing_results', JSON.stringify(this.listingResults))
        this.addLog(`#${p.id} eBay Listing 已生成`, 'ok')
      } catch (e) {
        const demo = `**eBay Listing for: ${p.title}**\n\n**Title:** ${p.title} - Premium Quality\n\n**Price:** $${(Number(p.price_min||10)/6.5).toFixed(2)}\n\n**Description:**\nHigh quality product from Yiwu. Fast shipping worldwide. Money-back guarantee.\n\n**Shipping:** Free international shipping. Delivery within 12-20 business days.`
        this.listingResults[p.id] = demo
        localStorage.setItem('listing_results', JSON.stringify(this.listingResults))
        this.addLog(`#${p.id} 生成了示例 Listing`, 'info')
      }
    },

    markListed(pid) {
      this.imageHistory.push({ productId: pid, time: new Date().toLocaleString(), status: 'listed' })
      localStorage.setItem('image_history', JSON.stringify(this.imageHistory))
      this.addLog(`#${pid} 已标记为已上架`, 'ok')
    },

    exportEbayReady() {
      const rows = [['Title','Price','Description','Source','Images']]
      for (const p of this.ebayReady) {
        const listing = this.getListingResult(p.id) || ''
        const imgs = (Array.isArray(p.images) ? p.images : []).slice(0, 5).join(' | ')
        rows.push([p.title, Number(p.price_min||0).toFixed(2), listing, p.source_url, imgs])
      }
      const csv = rows.map(r => r.map(c => '"'+(c||'').replace(/"/g,'""')+'"').join(',')).join('\n')
      const blob = new Blob(['\ufeff'+csv], {type:'text/csv;charset=utf-8'})
      const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'ebay_ready.csv'; a.click()
      this.addLog(`导出了 ${this.ebayReady.length} 件商品`, 'ok')
    },

    _demoCopy(prod) {
      if (this.copyType === 'title') return 'Wireless Bluetooth Earphones - Hi-Fi Sound, 40H Battery, IPX7 Waterproof'
      if (this.copyType === 'bullets') return [
        'HIGH-FIDELITY AUDIO - 13mm drivers deliver crisp treble and deep bass',
        '40-HOUR PLAYTIME - Ultra-long battery with USB-C fast charging',
        'IPX7 WATERPROOF - Rain and sweat resistant for workouts',
        'BLUETOOTH 5.3 - Stable connection up to 15m, auto-pairing',
        'ERGONOMIC FIT - 3 ear tip sizes for all-day comfort'
      ].map(s => '\u2022 ' + s).join('\n')
      return '<p>Experience premium sound with our Wireless Bluetooth Earphones.</p>\n<p><b>Features:</b></p>\n<ul>\n<li>40H battery + USB-C fast charge</li>\n<li>IPX7 waterproof</li>\n<li>Bluetooth 5.3 - stable 15m range</li>\n<li>3 ear tip sizes included</li>\n</ul>\n<p><b>Package:</b> Earphones, Charging Case, USB-C Cable, Ear Tips, Manual</p>\n<p><b>Shipping:</b> Fast dispatch from Yiwu, worldwide delivery.</p>'
    },

    saveCopyHistory() {
      if (!this.copyResult || !this.copyProduct) return
      this.copyHistory.unshift({
        productId: this.copyProduct.id,
        productTitle: this.copyProduct.title,
        platform: this.copyPlatform,
        type: this.copyTypeName,
        result: this.copyResult,
        time: new Date().toLocaleString(),
      })
      if (this.copyHistory.length > 50) this.copyHistory.pop()
      localStorage.setItem('copy_history', JSON.stringify(this.copyHistory))
      this.addLog('已保存', 'ok')
    },

    async copyToClipboard(text) {
      try { await navigator.clipboard.writeText(text); this.addLog('已复制', 'ok') }
      catch { const el = document.createElement('textarea'); el.value = text; el.style.position = 'fixed'; document.body.appendChild(el); el.select(); document.execCommand('copy'); document.body.removeChild(el); this.addLog('已复制', 'ok') }
    },

    addQuickKeyword(k) {
      const list = this.keywordList
      if (list.includes(k)) return
      this.sourcingKeywords = this.sourcingKeywords.trim() ? this.sourcingKeywords.trim() + '\n' + k : k
    },

    removeKeyword(k) {
      const list = this.keywordList.filter(x => x !== k)
      this.sourcingKeywords = list.join('\n')
    },

    async runSourcingScrape() {
      const kws = this.sourcingKeywords.split('\n').map(s=>s.trim()).filter(Boolean)
      if (!kws.length) { this.addLog('请输入关键词','err'); return }

      this.sourcingBusy = true; this.sourcingJobId = null; this.sourcingJobStatus = ''; this.sourcingLogs = []; this._slIdx = 0
      this.addLog(`选品抓取 [${this.sourcingChannel}]: ${kws.join(', ')}`, 'info')

      try {
        const r = await this.api('POST', '/sourcing/scrape', { channel: this.sourcingChannel, keywords: kws, pages: this.sourcingPages||1 })
        this.sourcingJobId = r.job.id; this.sourcingJobStatus = r.job.status
        this.pollSourcingLog()
      } catch (e) { this.sourcingBusy = false; this.addLog('抓取失败: '+e.message, 'err') }
    },

    pollSourcingLog() {
      if (!this.sourcingJobId) return
      const poll = async () => {
        try {
          const job = await this.api('GET', '/jobs/'+this.sourcingJobId)
          if (job.log) {
            for (const line of job.log.slice(this._slIdx)) this.sourcingLogs.push(line)
            this._slIdx = job.log.length
          }
          this.sourcingJobStatus = job.status
          if (job.status === 'running') setTimeout(poll, 2000)
          else { this._slIdx = 0; this.sourcingBusy = false; this.addLog(`抓取 ${job.status}`, job.status==='done'?'ok':'err') }
        } catch { setTimeout(poll, 3000) }
      }
      poll()
    },

    async finishSourcing() {
      this.sourcingJobId = null; this.sourcingJobStatus = ''
      await this.loadProducts()
      this.addLog('数据已刷新', 'ok')
    },

    // ==== AI 定价 ====

    async loadPricingResults() {
      if (!this.products.length) return
      const ids = this.products.slice(0, 100).map(p => p.id).join(',')
      if (!ids) return
      try {
        const r = await this.api('GET', '/pricing/results?product_ids=' + ids)
        for (const pid of Object.keys(r)) {
          this.priceResults[parseInt(pid)] = { ...r[pid], _fromDB: true }
        }
      } catch (e) { /* 无已存定价 */ }
    },

    async priceOne(p) {
      this.pricingModal = p
      this.pricingSteps = []
      this.pricingBusy = true

      // 模拟进度步骤
      const steps = ['计算平台费用', '汇率换算 & 利润率', '生成定价建议']
      let si = 0
      const stepTimer = setInterval(() => {
        if (si < steps.length) this.pricingSteps.push(steps[si++])
        else clearInterval(stepTimer)
      }, 800)

      try {
        const r = await this.api('POST', '/products/'+p.id+'/price')
        this.priceResults[p.id] = r
        clearInterval(stepTimer)
        this.pricingSteps = steps // 全部完成
        this.addLog(`#${p.id} 建议价: $${r.suggested_price_usd}`, 'ok')
      } catch (e) {
        clearInterval(stepTimer)
        this.priceResults[p.id] = { error: e.message }
        this.addLog(`#${p.id} 定价失败: ${e.message}`, 'err')
      }
      this.pricingBusy = false
    },

    costDesc(key) {
      const map = {
        '进货成本': '从1688/义乌购采购该商品的实际价格，按起批量计算单件成本。这是定价的基础。',
        '国内运费': '商品从1688/义乌购发往国内中转仓（如深圳、广州）的快递费用，通常¥3-8/件。',
        '中美头程': '从中国中转仓通过ePacket或Air DDP专线发往美国买家手中的国际物流费用，按重量计费约$4-6/kg。',
        '美国关税': '美国2026年对中国电子配件征收的综合进口关税(约17.5%)：Section301(7.5%)+IEEPA(10%)。自2025年8月29日起取消$800免税额，所有包裹都需缴税。',
        'eBay成交费': 'eBay平台对卖家收取的最终成交费(约12.7%)。电子配件类有店铺卖家费率12.7%（无店铺13.6%），按(售价+运费)×费率计算，每单另加$0.40固定费。',
        'PayPal手续费': 'PayPal跨境收款手续费(约4.4%+$0.30/笔)。这是国际商业交易的标准费率，美国卖家收款境内交易仅2.9%。',
        '汇率加价': 'PayPal在汇率兑换时额外加价约3%，这是一个隐藏成本——你看到的汇率已经包含了这笔加价，不会单独列在账单上。',
        '净利润': '扣除以上所有成本（进货+国内运费+中美头程+关税+eBay成交费+PayPal手续费+汇率加价）后的预估利润。以人民币计算。',
      }
      // 模糊匹配：检查 key 中包含的关键词
      for (const [k, v] of Object.entries(map)) {
        if (key.includes(k)) return v
      }
      return ''
    },

    fmtCost(key, v) {
      if (typeof v !== 'number') return v || '—'
      if (key.includes('PayPal') || key.includes('eBay') || key.includes('EBAY') || key.includes('汇率')) return '$'+Number(v).toFixed(2)
      if (key.includes('关税') || key.includes('海关')) return '$'+Number(v).toFixed(2)
      return '¥'+Number(v).toFixed(2)
    },

    async batchPriceAll() {
      this.pricingBusy = true
      const list = this.filteredPricingProducts.slice(0, 20)
      for (const p of list) {
        try {
          const r = await this.api('POST', '/products/'+p.id+'/price')
          this.priceResults[p.id] = r
        } catch {}
      }
      this.pricingBusy = false
      this.addLog(`定价完成: ${list.length} 件`, 'ok')
    },

    // ==== AI 生图 ====

    async checkComfyUI() {
      try {
        const r = await this.api('GET', '/ai/image-gen/status')
        this.comfyOnline = r.online
      } catch { this.comfyOnline = false }
    },

    async runImageGen(p) {
      if (!p) return
      this.genBusy = true; this.genImages = []
      try {
        const r = await this.api('POST', '/ai/image-gen', {
          product_id: p.id,
          prompt: this.genPrompt || p.title || '',
          style: this.genStyle,
        })
        this.genImages = r.images || []
        // 记录到 imageHistory
        if (!this.imageHistory.some(h => h.productId === p.id)) {
          this.imageHistory.unshift({ productId: p.id, time: new Date().toLocaleString(), status: 'generated', count: this.genImages.length })
          localStorage.setItem('image_history', JSON.stringify(this.imageHistory))
        }
        this.addLog(`#${p.id} 生成 ${this.genImages.length} 张图`, 'ok')
      } catch (e) {
        this.addLog(`#${p.id} 生图失败: ${e.message}`, 'err')
      }
      this.genBusy = false
    },

    // ==== 单个商品 AI 操作 ====

    async triggerAI(type, pid) {
      const labels = { vision: '视觉分析', price: '定价', copy: '改文案', image: '生商品图', ebay: '上架eBay' }
      this.addLog(`#${pid} ${labels[type]||type} 开始...`, 'info')
      try {
        if (type === 'vision') {
          const r = await this.api('POST', '/products/'+pid+'/vision-description')
          this.addLog(`#${pid} 视觉分析完成 评分:${r.review_score}/10`, 'ok')
        } else if (type === 'price') {
          const r = await this.api('POST', '/products/'+pid+'/price')
          this.addLog(`#${pid} 建议价: $${r.suggested_price_usd||r.price_usd||'?'}`, 'ok')
        } else if (type === 'copy') {
          this.activeMenu = 'copy'
          this.copyProductId = pid
          this.addLog(`#${pid} 已跳转到改文案页面`, 'info')
        } else if (type === 'image') {
          // 记录到 imageHistory
          if (!this.imageHistory.some(h => h.productId === pid)) {
            this.imageHistory.unshift({ productId: pid, time: new Date().toLocaleString(), status: 'generated' })
            localStorage.setItem('image_history', JSON.stringify(this.imageHistory))
          }
          this.addLog(`#${pid} AI生图已完成（功能开发中，已标记）`, 'info')
        } else if (type === 'ebay') {
          this.activeMenu = 'ebay'
          this.addLog(`#${pid} 请在上架eBay页面查看`, 'info')
        }
        await this.loadProducts()
      } catch (e) {
        this.addLog(`#${pid} ${labels[type]} 失败: ${e.message}`, 'err')
      }
    },

    async exportAllCSV() {
      try {
        const r = await fetch(API+'/listings/export-csv', { method:'POST' })
        const blob = await r.blob(); const a = document.createElement('a')
        a.href = URL.createObjectURL(blob); a.download = 'ebay_listings.csv'; a.click()
        this.addLog('CSV 导出成功', 'ok')
      } catch (e) { this.addLog('导出失败: '+e.message, 'err') }
    },

    // ==== 任务日志轮询 ====

    async pollJobLog() {
      if (!this.jobId) return
      const poll = async () => {
        try {
          const job = await this.api('GET', '/jobs/'+this.jobId)
          if (job.log) { for (const line of job.log.slice(this._logIdx)) this.addLog(line); this._logIdx = job.log.length }
          if (job.status === 'running') setTimeout(poll, 2000)
          else { this.addLog(`结束 status=${job.status}`, job.status==='done'?'ok':'err'); this._logIdx = 0; this.jobId = null; this.busy = false; await this.loadProducts(); this.checkStatus() }
        } catch { setTimeout(poll, 3000) }
      }
      poll()
    },
  },
}
</script>

<style>
/* ======= 全局 ======= */
* { margin:0; padding:0; box-sizing:border-box; }
body { font-family:"Microsoft YaHei","PingFang SC",system-ui,sans-serif; background:#f0f2f5; color:#1a1a2e; }
.app { display:flex; height:100vh; overflow:hidden; }

/* ======= 侧边栏 ======= */
.sidebar {
  width:180px; flex-shrink:0; background:#1a1a2e; color:#c0c0c0;
  display:flex; flex-direction:column; user-select:none;
}
.side-brand { display:flex; align-items:center; gap:10px; padding:16px 14px; border-bottom:1px solid rgba(255,255,255,0.08); }
.side-logo { font-size:20px; }
.side-title { font-size:13px; font-weight:700; color:#e8e8e8; }
.side-sub { font-size:10px; color:#666; }
.side-nav { flex:1; padding:8px 0; }
.nav-item {
  display:flex; align-items:center; gap:8px; padding:9px 16px;
  font-size:12px; cursor:pointer; color:#888; transition:all 0.12s;
  border-left:2px solid transparent;
}
.nav-item:hover { background:rgba(255,255,255,0.04); color:#ccc; }
.nav-item.active { background:rgba(255,255,255,0.06); color:#fff; border-left-color:#4a90d9; }
.nav-icon { font-size:14px; width:18px; text-align:center; font-weight:700; }
.nav-badge { margin-left:auto; background:#333; color:#888; padding:1px 6px; border-radius:8px; font-size:10px; }
.side-footer { padding:10px 16px; font-size:10px; border-top:1px solid rgba(255,255,255,0.08); }
.dot { display:inline-block; width:6px; height:6px; border-radius:50%; margin-right:4px; }
.dot.on { background:#4ecdc4; } .dot.off { background:#e74c3c; }

/* ======= 主区域 ======= */
.content { flex:1; overflow-y:auto; padding:20px 24px; }
.content h2 { font-size:16px; font-weight:600; margin-bottom:14px; color:#333; display:flex; align-items:center; }
.hint { font-weight:400; font-size:12px; color:#999; margin-left:8px; }

/* ======= 选品页面 ======= */
.sourcing-page { max-width:1100px; }

/* 渠道卡片 */
.src-channels { display:grid; grid-template-columns:repeat(4, 1fr); gap:10px; margin-bottom:18px; }
.src-channel-card {
  padding:14px; border:2px solid #e5e5e5; border-radius:10px;
  cursor:pointer; transition:all 0.15s; display:flex; align-items:center; gap:10px;
  background:#fff; position:relative;
}
.src-channel-card:hover:not(.disabled) { border-color:#c0d8f0; box-shadow:0 2px 8px rgba(74,144,217,0.08); }
.src-channel-card.active { border-color:#4a90d9; background:#f6fafe; box-shadow:0 2px 12px rgba(74,144,217,0.12); }
.src-channel-card.disabled { opacity:0.45; cursor:not-allowed; }
.ch-card-icon {
  width:40px; height:40px; border-radius:8px; background:#f0f4fa;
  display:flex; align-items:center; justify-content:center;
  font-size:16px; font-weight:700; color:#4a90d9; flex-shrink:0;
}
.src-channel-card.active .ch-card-icon { background:#4a90d9; color:#fff; }
.src-channel-card.disabled .ch-card-icon { background:#f5f5f5; color:#bbb; }
.ch-card-body { flex:1; min-width:0; }
.ch-card-name { font-size:13px; font-weight:600; color:#333; }
.ch-card-desc { font-size:11px; color:#999; margin-top:1px; }
.ch-card-badge {
  position:absolute; top:8px; right:8px; font-size:10px;
  padding:1px 6px; border-radius:6px; background:#e8f5e9; color:#2e7d32;
}
.ch-card-badge.off { background:#f5f5f5; color:#bbb; }

/* 主体双栏 */
.src-main { display:flex; gap:16px; align-items:flex-start; }
.src-panel { background:#fff; border:1px solid #e8e8e8; border-radius:10px; padding:18px 20px; }
.setup-panel { flex:0 0 420px; }
.progress-panel { flex:1; min-height:400px; display:flex; flex-direction:column; }

.panel-title {
  font-size:13px; font-weight:700; color:#333; margin-bottom:14px;
  display:flex; align-items:center; gap:8px;
}
.pt-icon {
  width:20px; height:20px; border-radius:4px; background:#f0f4fa;
  display:inline-flex; align-items:center; justify-content:center;
  font-size:10px; font-weight:700; color:#5a8; flex-shrink:0;
}

/* 配置区 */
.sel-channel { font-size:12px; color:#666; margin-bottom:12px; }
.sel-channel strong { color:#4a90d9; }
.kw-section { margin-bottom:14px; }
.kw-label { display:flex; align-items:center; justify-content:space-between; margin-bottom:4px; }
.kw-label span { font-size:12px; font-weight:600; color:#555; }
.kw-count { font-size:11px; color:#999; font-weight:400; }
.src-textarea {
  width:100%; border:1px solid #e0e0e0; border-radius:8px; padding:10px 12px;
  font-size:13px; font-family:inherit; resize:vertical; outline:none; line-height:1.7;
  transition:border-color 0.15s;
}
.src-textarea:focus { border-color:#4a90d9; box-shadow:0 0 0 3px rgba(74,144,217,0.08); }

.kw-quick { display:flex; flex-wrap:wrap; gap:4px; margin-top:8px; align-items:center; }
.kw-quick-label { font-size:11px; color:#aaa; }
.kw-chip {
  font-size:11px; padding:2px 8px; border-radius:10px;
  background:#f0f4fa; color:#5a8; cursor:pointer; transition:all 0.1s;
}
.kw-chip:hover { background:#4a90d9; color:#fff; }

.kw-tags { display:flex; flex-wrap:wrap; gap:4px; margin-top:8px; }
.kw-tag {
  display:inline-flex; align-items:center; gap:2px;
  background:#e8f0fe; color:#4a90d9; font-size:12px;
  padding:3px 8px; border-radius:12px;
}
.kw-tag-x { background:none; border:none; cursor:pointer; font-size:14px; color:#90b8e0; padding:0; line-height:1; }
.kw-tag-x:hover { color:#e74c3c; }

.src-actions { display:flex; align-items:flex-end; justify-content:space-between; }
.page-group {}
.page-label { display:block; font-size:11px; font-weight:600; color:#999; margin-bottom:4px; }
.page-stepper { display:flex; align-items:center; gap:0; border:1px solid #e0e0e0; border-radius:6px; overflow:hidden; }
.step-btn {
  width:28px; height:28px; border:none; background:#f8f8f8; cursor:pointer;
  font-size:14px; font-weight:600; color:#666; font-family:inherit;
}
.step-btn:hover:not(:disabled) { background:#e8e8e8; }
.step-btn:disabled { opacity:0.3; cursor:not-allowed; }
.page-inp {
  width:36px; height:28px; border:none; border-left:1px solid #e0e0e0; border-right:1px solid #e0e0e0;
  text-align:center; font-size:13px; font-weight:600; font-family:inherit; outline:none;
}

.btn-go {
  padding:10px 32px; background:linear-gradient(135deg, #4a90d9, #357abd);
  color:#fff; border:none; border-radius:8px; font-size:14px; font-weight:700;
  cursor:pointer; font-family:inherit; transition:all 0.15s;
  display:flex; align-items:center; gap:6px;
}
.btn-go:hover:not(:disabled) { transform:translateY(-1px); box-shadow:0 4px 14px rgba(74,144,217,0.3); }
.btn-go:disabled { opacity:0.5; cursor:not-allowed; }
.spinner {
  width:14px; height:14px; border:2px solid rgba(255,255,255,0.3);
  border-top-color:#fff; border-radius:50%; animation:spin 0.6s linear infinite;
}
@keyframes spin { to { transform:rotate(360deg); } }

/* 浏览器状态 */
.browser-status {
  display:flex; align-items:center; gap:6px; padding:8px 10px;
  background:#f8f9fa; border-radius:6px; margin-bottom:12px; cursor:pointer;
  font-size:12px; user-select:none; transition:background 0.12s;
}
.browser-status:hover { background:#eef2f6; }
.bs-dot { width:8px; height:8px; border-radius:50%; flex-shrink:0; }
.bs-dot.on { background:#2ecc71; }
.bs-dot.off { background:#e74c3c; }
.bs-text { color:#666; font-weight:500; }
.bs-arrow { color:#999; font-size:10px; margin-left:auto; }
.bs-ok { font-size:10px; color:#2ecc71; font-weight:600; }
.bs-err { font-size:10px; color:#e74c3c; font-weight:600; }
.browser-config { padding:8px 10px 10px; background:#f8f9fa; border-radius:6px; margin-bottom:12px; margin-top:-6px; }
.bc-row { display:flex; align-items:center; gap:8px; margin-bottom:4px; }
.bc-row label { font-size:11px; font-weight:600; color:#888; white-space:nowrap; min-width:28px; }

.src-chan-btn {
  padding:7px 14px; border:none; border-radius:6px; background:transparent;
  font-size:12px; font-weight:600; color:#888; cursor:pointer; font-family:inherit;
  transition:all 0.1s;
}
.src-chan-btn:hover:not(:disabled) { color:#4a90d9; }
.src-chan-btn.active { background:#fff; color:#4a90d9; box-shadow:0 1px 3px rgba(0,0,0,0.08); }
.src-chan-btn:disabled { opacity:0.4; cursor:not-allowed; }

/* ========== 选品 v3 ========== */
.src-stats { display:flex; gap:14px; margin-bottom:18px; }
.src-stat-item {
  flex:1; background:#fff; border-radius:10px; padding:18px 22px;
  border:1px solid #eef0f2; display:flex; flex-direction:column; gap:4px;
}
.src-stat-num { font-size:24px; font-weight:700; color:#1a1a2e; }
.src-stat-label { font-size:11px; color:#999; font-weight:500; }
.src-live-dot { width:10px; height:10px; border-radius:50%; display:inline-block; }
.src-live-dot.on { background:#2ecc71; box-shadow:0 0 6px rgba(46,204,113,0.4); }
.src-live-dot.off { background:#e74c3c; }

.src-main-card {
  background:#fff; border-radius:14px; border:1px solid #eef0f2;
  padding:28px 30px; box-shadow:0 1px 4px rgba(0,0,0,0.03);
}

.src-section { margin-bottom:22px; }
.src-section:last-child { margin-bottom:0; }
.src-section-label { font-size:12px; font-weight:700; color:#666; margin-bottom:8px; display:flex; align-items:center; justify-content:space-between; }
.src-kw-hint { font-weight:400; color:#bbb; font-size:11px; }

.src-chan-group { display:grid; grid-template-columns:repeat(2, 1fr); gap:8px; }
.src-chan-card {
  display:flex; align-items:center; gap:12px; padding:14px 16px;
  border:2px solid #f0f0f0; border-radius:12px; cursor:pointer;
  background:#fafbfc; transition:all 0.15s; position:relative;
}
.src-chan-card:hover:not(.off) { border-color:#c0d8f0; background:#f8fafe; }
.src-chan-card.active { border-color:#4a90d9; background:#f6fafe; }
.src-chan-card.off { opacity:0.5; cursor:not-allowed; background:#fafafa; }
.src-chan-icon {
  width:42px; height:42px; border-radius:10px; background:#eef3fa;
  display:flex; align-items:center; justify-content:center;
  font-size:18px; font-weight:700; color:#4a90d9; flex-shrink:0;
}
.src-chan-card.active .src-chan-icon { background:#4a90d9; color:#fff; }
.src-chan-name { font-size:14px; font-weight:600; color:#333; }
.src-chan-desc { font-size:11px; color:#999; margin-top:1px; }
.src-chan-check {
  position:absolute; top:10px; right:12px; width:20px; height:20px;
  border-radius:50%; background:#4a90d9; color:#fff; font-size:11px;
  display:flex; align-items:center; justify-content:center;
}

.src-textarea {
  width:100%; border:2px solid #f0f0f0; border-radius:10px; padding:14px 16px;
  font-size:14px; font-family:inherit; resize:vertical; outline:none;
  line-height:1.8; transition:border-color 0.15s; color:#333;
}
.src-textarea:focus { border-color:#4a90d9; }
.src-textarea::placeholder { color:#ccc; }

.src-quick-row { display:flex; align-items:center; gap:6px; margin-top:8px; flex-wrap:wrap; }
.src-quick-prefix { font-size:11px; color:#bbb; font-weight:600; }

.src-tags-area { display:flex; flex-wrap:wrap; gap:6px; margin:12px 0; }

.src-bottom-bar { display:flex; align-items:center; justify-content:space-between; padding-top:18px; border-top:1px solid #f5f5f5; }
.src-pages-row { display:flex; align-items:center; gap:8px; }
.src-pages-label { font-size:12px; color:#999; }

.page-stepper { display:flex; align-items:center; border:1px solid #e8e8e8; border-radius:8px; overflow:hidden; }
.step-btn {
  width:32px; height:32px; border:none; background:#fafafa; cursor:pointer;
  font-size:16px; color:#888; font-family:inherit; display:flex; align-items:center; justify-content:center;
}
.step-btn:hover:not(:disabled) { background:#eee; color:#333; }
.step-btn:disabled { opacity:0.25; cursor:not-allowed; }
.page-val { width:32px; text-align:center; font-size:14px; font-weight:700; color:#333; }

.src-go-btn {
  padding:13px 36px; background:#4a90d9; color:#fff; border:none;
  border-radius:10px; font-size:15px; font-weight:700; cursor:pointer;
  font-family:inherit; transition:all 0.15s; display:flex; align-items:center; gap:8px;
  box-shadow:0 2px 8px rgba(74,144,217,0.3);
}
.src-go-btn:hover:not(:disabled) { background:#357abd; transform:translateY(-1px); box-shadow:0 4px 16px rgba(74,144,217,0.35); }
.src-go-btn:disabled { opacity:0.45; cursor:not-allowed; transform:none; box-shadow:none; }
.spinner {
  width:16px; height:16px; border:2px solid rgba(255,255,255,0.3);
  border-top-color:#fff; border-radius:50%; animation:spin 0.7s linear infinite;
}
@keyframes spin { to { transform:rotate(360deg); } }

/* 进度卡片 */
.src-progress-card { margin-top:16px; background:#fff; border-radius:12px; border:1px solid #eef0f2; overflow:hidden; }
.src-prog-header { display:flex; align-items:center; justify-content:space-between; padding:14px 20px; background:#fafbfc; border-bottom:1px solid #f0f0f0; }
.src-prog-left { display:flex; align-items:center; gap:8px; }
.src-prog-dot { width:8px; height:8px; border-radius:50%; }
.src-prog-dot.running { background:#f39c12; animation:blink 1s infinite; }
.src-prog-dot.done { background:#2ecc71; }
.src-prog-dot.failed { background:#e74c3c; }
@keyframes blink { 0%,100%{opacity:1} 50%{opacity:0.2} }
.src-prog-title { font-size:13px; font-weight:700; color:#333; }
.src-prog-id { font-size:10px; color:#bbb; font-family:monospace; }
.src-prog-right { display:flex; gap:14px; }
.src-prog-stat { font-size:11px; color:#999; }
.src-prog-stat b { color:#333; }
.src-prog-actions { display:flex; gap:8px; padding:12px 20px; border-top:1px solid #f0f0f0; }

/* 进度区 */
.progress-empty { flex:1; display:flex; flex-direction:column; align-items:center; justify-content:center; color:#ccc; }
.empty-icon { font-size:36px; margin-bottom:10px; }
.progress-empty p { font-size:13px; margin:2px 0; }
.empty-sub { font-size:11px; color:#ddd; }
.progress-content { flex:1; display:flex; flex-direction:column; }
.live-dot { font-size:9px; color:#e74c3c; animation:blink 1s infinite; margin-left:auto; }
@keyframes blink { 0%,100%{opacity:1} 50%{opacity:0.3} }

.prog-summary { display:flex; align-items:center; justify-content:space-between; margin-bottom:8px; }
.prog-left { display:flex; align-items:center; gap:8px; }
.prog-badge { padding:2px 8px; border-radius:6px; font-size:10px; font-weight:700; }
.prog-badge.running { background:#fff3cd; color:#856404; }
.prog-badge.done { background:#d4edda; color:#155724; }
.prog-badge.failed { background:#f8d7da; color:#721c24; }
.prog-job { font-size:11px; color:#999; font-family:monospace; }
.prog-stats { display:flex; gap:12px; }
.prog-stat { font-size:11px; color:#999; }
.prog-finish { display:flex; gap:8px; margin-top:10px; }

/* ======= 商品卡片网格 ======= */
.prod-head { display:flex; align-items:center; justify-content:space-between; margin-bottom:12px; }
.prod-head h2 { margin-bottom:0; }
.prod-filters { display:flex; gap:6px; align-items:center; }
.card-grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(200px, 1fr)); gap:12px; }
.prod-card {
  background:#fff; border:1px solid #e8e8e8; border-radius:8px;
  overflow:hidden; transition:all 0.15s; cursor:pointer;
}
.prod-card:hover { transform:translateY(-2px); box-shadow:0 4px 12px rgba(0,0,0,0.08); }
.card-img {
  position:relative; width:100%; height:180px; background:#f8f8f8;
  display:flex; align-items:center; justify-content:center; overflow:hidden;
}
.card-img img { width:100%; height:100%; object-fit:cover; }
.no-img { color:#ccc; font-size:12px; }
.card-src {
  position:absolute; top:6px; right:6px; background:rgba(0,0,0,0.55);
  color:#fff; font-size:10px; padding:2px 6px; border-radius:3px;
}
.card-body { padding:10px 12px; }
.card-title {
  font-size:13px; line-height:1.4; color:#333; height:36px;
  overflow:hidden; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical;
}
.card-price { margin-top:6px; display:flex; align-items:baseline; gap:2px; }
.price-now { font-size:15px; font-weight:700; color:#e74c3c; }
.price-max { font-size:11px; color:#999; text-decoration:line-through; }
.card-meta { margin-top:4px; font-size:11px; color:#999; display:flex; gap:10px; }
.sales { color:#f39c12; }
.empty-hint { grid-column:1/-1; text-align:center; padding:40px; color:#bbb; font-size:14px; }

/* ======= 商品详情页 ======= */
.detail-page { flex:1; overflow-y:auto; background:#f5f6f7; }
.dp-topbar { padding:12px 24px; background:#fff; border-bottom:1px solid #e8e8e8; position:sticky; top:0; z-index:10; }
.dp-back { background:none; border:none; color:#4a90d9; font-size:13px; cursor:pointer; font-family:inherit; font-weight:600; }
.dp-back:hover { color:#357abd; }
.dp-body { display:flex; gap:24px; padding:24px; max-width:1100px; }
.dp-images { width:420px; flex-shrink:0; }
.dp-main-img { background:#fff; border-radius:8px; overflow:hidden; height:380px; display:flex; align-items:center; justify-content:center; border:1px solid #eee; }
.dp-main-img img { max-width:100%; max-height:100%; object-fit:contain; }
.dp-thumbs { display:flex; gap:6px; margin-top:8px; overflow-x:auto; }
.dp-thumbs img { width:60px; height:60px; object-fit:cover; border-radius:4px; cursor:pointer; border:2px solid transparent; opacity:0.6; }
.dp-thumbs img.active { border-color:#4a90d9; opacity:1; }
.dp-thumbs img:hover { opacity:1; }

.dp-info { flex:1; min-width:0; }
.dp-title { font-size:18px; font-weight:700; color:#222; line-height:1.5; margin-bottom:10px; }
.dp-price-row { display:flex; align-items:baseline; gap:6px; margin-bottom:8px; }
.dp-price { font-size:24px; font-weight:700; color:#e74c3c; }
.dp-moq { font-size:13px; color:#999; }
.dp-link { margin-bottom:16px; }
.dp-link a { color:#4a90d9; font-size:13px; text-decoration:none; font-weight:500; }
.dp-link a:hover { text-decoration:underline; }

.dp-section { background:#fff; border:1px solid #eee; border-radius:8px; padding:16px; margin-bottom:12px; }
.dp-section h3 { font-size:13px; font-weight:700; color:#333; margin-bottom:10px; padding-bottom:8px; border-bottom:1px solid #f0f0f0; }

/* 规格表格 */
.spec-table { width:100%; border-collapse:collapse; font-size:12px; }
.spec-table th { background:#f8f9fa; padding:6px 10px; text-align:left; font-weight:600; color:#666; border-bottom:1px solid #eee; }
.spec-table td { padding:5px 10px; border-bottom:1px solid #f5f5f5; }

/* 属性网格 */
.props-grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(180px, 1fr)); gap:4px; }
.prop-item { display:flex; gap:6px; padding:4px 0; font-size:12px; }
.prop-k { color:#999; flex-shrink:0; }
.prop-v { color:#333; }

/* 描述 */
.dp-desc { font-size:12px; color:#555; line-height:1.8; white-space:pre-wrap; max-height:300px; overflow-y:auto; }

/* 操作 */
.dp-actions { display:flex; gap:8px; margin-top:16px; flex-wrap:wrap; }

/* ======= AI 改文案（流式单页） ======= */
.copy-page { }
.copy-prod-grid { display:flex; gap:8px; overflow-x:auto; padding-bottom:6px; margin-bottom:14px; }
.copy-prod-grid::-webkit-scrollbar { height:4px; }
.copy-prod-grid::-webkit-scrollbar-thumb { background:#d0d0d0; border-radius:2px; }
.copy-card {
  background:#fff; border:2px solid #e5e5e5; border-radius:8px; overflow:hidden;
  cursor:pointer; transition:all 0.12s; flex-shrink:0; width:150px;
}
.copy-card:hover { border-color:#b0c8e8; }
.copy-card.sel { border-color:#4a90d9; box-shadow:0 0 0 2px rgba(74,144,217,0.15); }
.copy-card-img { width:100%; height:130px; background:#f8f8f8; display:flex; align-items:center; justify-content:center; overflow:hidden; }
.copy-card-img img { width:100%; height:100%; object-fit:cover; }
.copy-card-title { font-size:11px; color:#333; padding:6px 8px 2px; line-height:1.3; overflow:hidden; display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; }
.copy-card-price { font-size:14px; font-weight:700; color:#e74c3c; padding:0 8px; }
.copy-card-src { font-size:10px; color:#999; padding:0 8px 6px; }

.copy-params { display:flex; align-items:center; gap:8px; margin-bottom:12px; flex-wrap:wrap; }
.cfg-select { padding:6px 10px; border:1px solid #d9d9d9; border-radius:6px; font-size:12px; font-family:inherit; outline:none; background:#fff; }
.cfg-select:focus { border-color:#4a90d9; }

.copy-tpl-tabs { display:flex; gap:4px; margin-bottom:10px; }
.copy-tpl-tab {
  padding:4px 12px; border-radius:12px; font-size:11px; cursor:pointer;
  border:1px solid #e0e0e0; background:#fafafa; color:#888; transition:all 0.1s;
}
.copy-tpl-tab:hover { border-color:#4a90d9; color:#4a90d9; }
.copy-tpl-tab.active { background:#4a90d9; color:#fff; border-color:#4a90d9; }

.copy-prompt-input {
  width:100%; border:1px solid #e0e0e0; border-radius:8px; padding:10px 14px;
  font-size:12px; font-family:inherit; resize:vertical; outline:none; line-height:1.6;
  background:#fafbfc;
}
.copy-prompt-input:focus { border-color:#4a90d9; }

.copy-result-box { margin-top:14px; background:#fff; border:1px solid #e8e8e8; border-radius:8px; overflow:hidden; }
.copy-result-meta { display:flex; align-items:center; padding:10px 14px; background:#fafbfc; border-bottom:1px solid #f0f0f0; font-size:11px; color:#999; }
.copy-result-edit {
  width:100%; border:none; padding:14px; font-size:13px; font-family:inherit; line-height:1.7;
  resize:vertical; outline:none; color:#333; min-height:160px;
}

.copy-hist-item {
  display:flex; align-items:center; gap:12px; padding:8px 12px;
  border-bottom:1px solid #f5f5f5; cursor:pointer; font-size:12px; transition:background 0.1s;
}
.copy-hist-item:hover { background:#fafbfc; }
.copy-hist-time { color:#bbb; font-size:11px; white-space:nowrap; }
.copy-hist-type { padding:1px 6px; border-radius:4px; background:#e8f0fe; color:#4a90d9; font-size:10px; white-space:nowrap; }
.copy-hist-title { color:#666; flex:1; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }

/* ======= 按钮 ======= */
.btn { border:1px solid #d9d9d9; border-radius:4px; padding:6px 14px; font-size:13px; cursor:pointer; background:#fff; color:#333; white-space:nowrap; font-family:inherit; }
.btn:hover:not(:disabled) { border-color:#4a90d9; color:#4a90d9; }
.btn:disabled { opacity:0.4; cursor:not-allowed; }
.btn-blue { background:#4a90d9; color:#fff; border-color:#4a90d9; }
.btn-blue:hover { background:#357abd; color:#fff; }
.btn-lg { padding:8px 20px; font-size:14px; font-weight:600; }
.btn-outline { border-color:#d9d9d9; background:#fff; }
.inp { border:1px solid #d9d9d9; border-radius:4px; padding:6px 10px; font-size:13px; outline:none; font-family:inherit; }
.inp:focus { border-color:#4a90d9; box-shadow:0 0 0 2px rgba(74,144,217,0.12); }
.form-label { display:block; font-size:12px; font-weight:600; color:#666; margin-bottom:4px; }

/* 卡片操作按钮 */
.card-acts { display:flex; gap:3px; margin-top:8px; padding-top:8px; border-top:1px solid #f0f0f0; }
.card-acts button {
  flex:1; padding:3px 0; font-size:10px; font-weight:600;
  border:1px solid #e5e5e5; border-radius:4px; background:#fafafa;
  color:#777; cursor:pointer; font-family:inherit; transition:all 0.1s;
}
.card-acts button:hover { background:#4a90d9; color:#fff; border-color:#4a90d9; }
.card-acts button.act-ebay { border-color:#e74c3c; color:#e74c3c; background:#fff5f5; }
.card-acts button.act-ebay:hover { background:#e74c3c; color:#fff; }

/* ======= 上架 eBay ======= */
.ebay-page { }
.ebay-pipeline { display:flex; align-items:center; gap:12px; padding:20px 24px; background:#fff; border-radius:12px; border:1px solid #eef0f2; }
.ep-step { text-align:center; padding:10px 20px; border-radius:8px; background:#f8f9fa; min-width:80px; }
.ep-step.done { background:#e8f0fe; }
.ep-step.ready { background:#e8f5e9; border:2px solid #4caf50; }
.ep-num { font-size:22px; font-weight:700; color:#666; display:block; }
.ep-step.done .ep-num { color:#4a90d9; }
.ep-step.ready .ep-num { color:#2e7d32; }
.ep-label { font-size:10px; color:#999; font-weight:600; }
.ep-arrow { font-size:18px; color:#ddd; font-weight:300; }

.ebay-grid { display:flex; flex-direction:column; gap:10px; }
.ebay-item { background:#fff; border:1px solid #eef0f2; border-radius:10px; padding:16px; }
.ebay-item-top { display:flex; gap:14px; }
.ebay-item-img { width:80px; height:80px; object-fit:cover; border-radius:8px; flex-shrink:0; }
.ebay-item-info { flex:1; min-width:0; }
.ebay-item-title { font-size:14px; font-weight:600; color:#333; line-height:1.4; }
.ebay-item-price { font-size:16px; font-weight:700; color:#e74c3c; }
.ebay-item-src { font-size:11px; color:#999; }
.ebay-badge { font-size:10px; padding:2px 6px; border-radius:4px; background:#f5f5f5; color:#bbb; font-weight:600; }
.ebay-badge.done { background:#e8f5e9; color:#2e7d32; }
.ebay-badge.listing { background:#e8f0fe; color:#4a90d9; }
.ebay-cost-chip { font-size:10px; padding:2px 6px; background:#f5f5f5; border-radius:3px; color:#888; white-space:nowrap; }
.ebay-cost-chip b { color:#333; }
.ebay-listing-preview { margin-top:10px; padding:10px; background:#fafbfc; border-radius:6px; font-size:11px; color:#888; font-family:monospace; line-height:1.5; white-space:pre-wrap; }
.ebay-item-acts { display:flex; gap:6px; margin-top:10px; padding-top:10px; border-top:1px solid #f5f5f5; }
.ebay-empty { text-align:center; padding:60px 20px; }
.ebay-empty p { font-size:14px; color:#999; }
.ebay-empty-sub { font-size:12px; color:#ccc; margin-top:4px; }

/* ======= AI 定价行 ======= */
.price-row { background:#fff; border:1px solid #eef0f2; border-radius:12px; margin-bottom:10px; overflow:hidden; }
.price-row-main { display:flex; align-items:center; gap:16px; padding:16px 20px; }
.price-row-img { width:64px; height:64px; object-fit:cover; border-radius:8px; flex-shrink:0; }
.price-row-info { flex:1; min-width:0; }
.price-row-title { font-size:14px; font-weight:600; color:#222; line-height:1.4; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
.price-row-meta { font-size:11px; color:#bbb; margin-top:3px; display:flex; gap:12px; }
.price-row-cost { text-align:center; flex-shrink:0; }
.price-row-arrow { font-size:20px; color:#ddd; flex-shrink:0; }
.price-row-result { text-align:center; flex-shrink:0; min-width:120px; }
.price-row-result.empty { min-width:100px; }
.price-label { font-size:10px; color:#bbb; font-weight:600; text-transform:uppercase; }
.price-val { font-size:18px; font-weight:700; color:#e74c3c; }
.price-suggest { font-size:22px; font-weight:700; color:#2e7d32; }
.price-profit { font-size:12px; color:#999; margin-top:2px; }
.price-profit.good { color:#2e7d32; font-weight:600; }
.price-btn {
  padding:10px 20px; background:#f0f4fa; border:1px solid #d0daf0; border-radius:8px;
  font-size:13px; font-weight:600; color:#4a90d9; cursor:pointer; font-family:inherit;
  flex-shrink:0; transition:all 0.12s;
}
.price-btn:hover:not(:disabled) { background:#4a90d9; color:#fff; border-color:#4a90d9; }
.price-btn:disabled { opacity:0.4; cursor:not-allowed; }
.price-breakdown { padding:12px 20px; border-top:1px solid #f5f5f5; display:flex; gap:14px; flex-wrap:wrap; align-items:center; background:#fafbfc; }
.price-breakdown.error { color:#e74c3c; font-size:12px; }
.price-bd-item { font-size:12px; color:#888; }
.bd-label { color:#bbb; margin-right:4px; }
.bd-val { font-weight:600; color:#555; }
.price-analysis { font-size:11px; color:#aaa; width:100%; margin-top:2px; }

/* 定价弹窗 */
.price-modal-overlay { position:fixed; inset:0; background:rgba(0,0,0,0.45); z-index:1000; display:flex; align-items:center; justify-content:center; }
.price-modal {
  background:#fff; border-radius:16px; width:620px; max-height:85vh; overflow-y:auto;
  padding:32px; position:relative; box-shadow:0 20px 60px rgba(0,0,0,0.15);
}
.price-modal-close { position:absolute; top:16px; right:20px; background:none; border:none; font-size:22px; cursor:pointer; color:#bbb; }
.price-modal-close:hover { color:#333; }

.pm-product { display:flex; gap:14px; align-items:center; margin-bottom:24px; }
.pm-img { width:72px; height:72px; object-fit:cover; border-radius:10px; }
.pm-title { font-size:15px; font-weight:700; color:#222; line-height:1.4; }
.pm-cost { font-size:13px; color:#999; margin-top:4px; }
.pm-cost b { color:#e74c3c; }

.pm-loading { text-align:center; padding:30px 0; }
.pm-spinner { width:40px; height:40px; border:3px solid #e8e8e8; border-top-color:#4a90d9; border-radius:50%; animation:spin 0.8s linear infinite; margin:0 auto 16px; }
.pm-loading p { font-size:14px; color:#666; }
.pm-steps { margin-top:16px; text-align:left; display:inline-block; }
.pm-step { font-size:13px; padding:4px 0; color:#ccc; }
.pm-step.done { color:#2ecc71; }
.pm-step.active { color:#4a90d9; font-weight:600; animation:blink 1s infinite; }

.pm-result-header { display:flex; align-items:center; justify-content:space-between; margin-bottom:24px; padding-bottom:20px; border-bottom:1px solid #f0f0f0; }
.pm-final-price { }
.pm-final-label { display:block; font-size:11px; color:#999; font-weight:600; text-transform:uppercase; }
.pm-final-num { font-size:32px; font-weight:800; color:#2e7d32; }
.pm-profit-badge { padding:8px 16px; border-radius:8px; background:#f5f5f5; font-size:14px; font-weight:600; color:#999; }
.pm-profit-badge.good { background:#e8f5e9; color:#2e7d32; }

.pm-section { margin-bottom:20px; }
.pm-section h4 { font-size:13px; font-weight:700; color:#333; margin-bottom:8px; }
.pm-table { width:100%; border-collapse:collapse; }
.pm-table td { padding:8px 0; border-bottom:1px solid #f8f8f8; font-size:13px; }
.pm-td-label { color:#666; font-weight:600; width:160px; display:flex; align-items:center; gap:4px; }
.pm-tip {
  display:inline-flex; align-items:center; justify-content:center;
  width:16px; height:16px; border-radius:50%; background:#e0e0e0;
  color:#999; font-size:10px; font-weight:700; cursor:help; flex-shrink:0;
  transition:all 0.12s; position:relative;
}
.pm-tip:hover { background:#4a90d9; color:#fff; }
.pm-tip:hover::after {
  content: attr(data-tip);
  position: absolute; bottom: 24px; left: 50%; transform: translateX(-50%);
  background: #333; color: #fff; font-size: 11px; font-weight: 400;
  padding: 6px 12px; border-radius: 6px; white-space: nowrap; z-index: 10;
  pointer-events: none;
}
.pm-tip:hover::before {
  content: '';
  position: absolute; bottom: 18px; left: 50%; transform: translateX(-50%);
  border: 5px solid transparent; border-top-color: #333; z-index: 10;
  pointer-events: none;
}
.pm-td-desc { color:#bbb; font-size:11px; }
.pm-td-val { text-align:right; font-weight:700; color:#333; font-size:14px; }

.pm-rates { }
.pm-rate-item { display:flex; align-items:center; gap:10px; padding:10px 0; border-bottom:1px solid #f8f8f8; }
.pm-rate-name { font-size:13px; font-weight:600; color:#555; min-width:120px; }
.pm-rate-pct { font-size:14px; font-weight:700; color:#4a90d9; min-width:60px; }
.pm-rate-desc { font-size:11px; color:#bbb; }

.pm-analysis { padding:14px; background:#fafbfc; border-radius:8px; margin-bottom:16px; }
.pm-analysis h4 { font-size:12px; font-weight:700; color:#888; margin-bottom:6px; }
.pm-analysis p { font-size:13px; color:#666; line-height:1.6; }
.pm-model { font-size:10px; color:#ccc; text-align:right; }

.act-ebay-btn { padding:6px 14px; font-size:13px; font-weight:600; border:none; border-radius:4px; background:#e74c3c; color:#fff; cursor:pointer; font-family:inherit; }
.act-ebay-btn:hover { background:#c0392b; }

/* ======= 分页 ======= */
.pager { display:flex; align-items:center; justify-content:center; gap:12px; margin-top:16px; font-size:13px; }
.pager button { padding:5px 14px; border:1px solid #d9d9d9; border-radius:4px; background:#fff; cursor:pointer; font-family:inherit; }
.pager button:hover:not(:disabled) { border-color:#4a90d9; }
.pager button:disabled { opacity:0.3; cursor:not-allowed; }

/* ======= 系统配置 ======= */
.settings-page { }
.settings-grid { display:grid; grid-template-columns:1fr 1fr; gap:14px; }
.settings-grid .set-card:last-child:nth-child(odd) { grid-column:1/-1; }
.set-card { background:#fff; border:1px solid #e8e8e8; border-radius:8px; padding:18px 20px; margin-bottom:0; }
.set-card h3 { font-size:14px; font-weight:700; margin-bottom:2px; color:#333; }
.set-desc { font-size:11px; color:#999; margin-bottom:12px; }
.set-table { width:100%; border-collapse:collapse; font-size:12px; }
.set-table th { text-align:left; padding:6px 10px; background:#f8f9fa; color:#888; font-weight:600; border-bottom:1px solid #eee; }
.set-table td { padding:7px 10px; border-bottom:1px solid #f5f5f5; }
.set-table code { background:#f0f4fa; padding:1px 6px; border-radius:3px; font-size:11px; color:#4a90d9; }
.set-task { font-weight:600; color:#333; }
.set-provider-tag { padding:1px 8px; border-radius:8px; font-size:10px; font-weight:700; text-transform:uppercase; }
.set-provider-tag.ollama { background:#e8f5e9; color:#2e7d32; }
.set-provider-tag.deepseek { background:#e8f0fe; color:#4a90d9; }
.set-provider-tag.3080 { background:#fff3e0; color:#e65100; }
.set-status { font-size:10px; font-weight:600; }
.set-status.on { color:#2ecc71; }
.set-status.off { color:#e74c3c; }

.provider-list { display:flex; flex-direction:column; gap:10px; }
.provider-item { padding:10px 12px; border:1px solid #f0f0f0; border-radius:6px; background:#fafbfc; }
.pv-header { display:flex; align-items:center; gap:8px; margin-bottom:6px; }
.pv-name { font-size:13px; font-weight:700; color:#333; }
.pv-tag { padding:1px 6px; border-radius:4px; font-size:9px; font-weight:700; }
.pv-tag.on { background:#e8f5e9; color:#2e7d32; }
.pv-tag.off { background:#f5f5f5; color:#bbb; }
.pv-row { display:flex; align-items:center; gap:8px; margin-top:4px; }
.pv-row label { font-size:11px; color:#999; min-width:60px; }
.pv-inp { font-size:11px; flex:1; }

/* ======= 日志 ======= */
.log-box { background:#1a1a2e; color:#999; border-radius:6px; padding:12px 16px; height:350px; overflow-y:auto; font-family:Consolas,monospace; font-size:11px; line-height:1.6; }
.log-time { color:#555; margin-right:8px; font-size:10px; }
.log-line.ok { color:#2ecc71; }
.log-line.err { color:#e74c3c; }
.log-line.info { color:#f39c12; }
.c-dim { color:#999; }
</style>
