# 参与贡献 · Contributing

欢迎参与跨境电商自动化工作台的开发！

## 开发流程

### 1. 克隆仓库

```bash
git clone https://github.com/kasxb89/cross-border-tool-.git
cd cross-border-tool-
```

### 2. 创建功能分支

```bash
git checkout -b feature/你的功能名
```

分支命名规范：
- `feature/xxx` — 新功能
- `fix/xxx` — 修复 bug
- `docs/xxx` — 文档更新
- `refactor/xxx` — 代码重构

### 3. 开发 & 测试

```bash
# 后端
cd api_server
pip install -r requirements.txt
python -m uvicorn main:app --host 0.0.0.0 --port 8000

# 前端
cd ../frontend
npm install
npm run dev
```

确保你的改动不会破坏现有功能。

### 4. 提交代码

```bash
git add .
git commit -m "feat: 添加了xxx功能"
```

Commit 信息用中文写清楚改了什么。

### 5. 推送 & 提 PR

```bash
git push -u origin feature/你的功能名
```

然后在 GitHub 上创建 Pull Request，描述你做了什么改动。

### 6. Code Review

仓库管理员会审查代码，可能需要几轮修改。通过后合并到 main。

---

## 代码规范

- Python 用 4 空格缩进
- Vue 用 2 空格缩进
- 函数/方法写简短注释说明用途
- 不要把密钥、密码、数据库连接信息写在代码里，用 `.env`

## 沟通

- 有问题在 GitHub Issues 里提
- 大的功能改动先开 Issue 讨论再动手

---

## 项目结构

```
api_server/     # FastAPI 后端
frontend/       # Vue 3 前端
scripts/        # 独立工具脚本
docs/           # 文档
```

## License

MIT
