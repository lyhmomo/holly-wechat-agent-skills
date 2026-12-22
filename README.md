# Holly WeChat Agent Skills（生活掌家定制版公众号 AI 运营技能套件）

> 基于开源项目 [`aiworkskills/wechat-article-skills`](https://github.com/aiworkskills/wechat-article-skills)（Apache 2.0）深度重构，融合公众号 **「生活掌家」** 实战打磨出的高颜值移动端排版主题、手机端一键模拟预览、大众轻阅读科普规范、国标精准图解标准与微信官方 API 直连流程。

---

## ✨ 相比上游做了哪些核心重构与升级

1. **全新独立命名空间（零冲突）**：9 个子技能统一重构为 `holly-wechat-*`（`main` / `topics` / `writing` / `review` / `formatting` / `images` / `publish` / `assets` / `sticker`），支持项目级隔离安装，不污染全局环境。
2. **内置「生活掌家」高颜值移动端主题（骨架 `zhangjia`）**：
   - 开箱即用，默认内置 **3 套轮换配色**：`暖砖红 #C84B31`（默认）、`森林绿 #2E6B4E`、`海盐蓝 #2B6CB0`。
   - 配套 **6 套手机微信端专属组件**（零负边距、100% 微信内联样式兼容）：
     - 「今日划重点」圆角导语卡（`lead.yaml`）
     - `PART 01` 实心编号徽章 + 渐变色带小标题（`h2-deco.yaml`）
     - 浅暖卡片式要点列表（`li-label.yaml`，告别丑黑点）
     - 半高荧光笔重点高亮（`strong`）
     - 暖色渐变大引号金句卡（`quote-card.yaml`）
     - `生活掌家 · END` 品牌胶囊收尾（`article-end.yaml`）
3. **新增一键手机端模拟预览脚本（`preview.py`）**：
   - 排版生成 `article.html` 后，一行命令自动结合 `article.yaml`（标题、作者、摘要、封面）产出 `414px` 微信手机端模拟预览页 `preview.html`，推草稿箱前所见即所得。
4. **沉淀「生活掌家」高流量科普写作与图解规范**（`presets/writing-spec.zhangjia.md`）：
   - 面向大众轻阅读、短段少字高密度、前 3 秒反差数据钩子；
   - 成分/原理必须讲清「作用 + 危害 + 实操挑法」，禁用拗口缩写；
   - `PART` 编号严格对齐标题承诺数量，文末速查卡用 `###` 小标签平滑承接，杜绝多余分隔符断层；
   - 科普图解强制国标数值自洽核算（如 GB 28050 NRV%）、橙/绿/红方向图例、零交叉直连箭头与红绿刻度条；
   - 图解上方自然「长按保存」引导 + 文末低门槛「随手翻包装报数」评论钩子。
5. **安全优先 · 微信官方 API 直连**：
   - 默认 `wechat_api_base: "https://api.weixin.qq.com"`，凭证仅存项目本地 `aws.env` 且默认加入 `.gitignore`，绝不经过不明第三方中转。

---

## 📦 项目级安装（推荐，仅装在当前项目）

> 依赖要求：**Python 3.10+**、`PyYAML`（必需）、`Pillow`（可选，用于图片压缩及微信封面 2.35:1 / 1:1 裁剪框计算）。

### Antigravity / OpenClaw / Cursor / Claude Code

将本仓库 `skills/` 下的 9 个目录复制到你项目的本地技能目录（例如 Antigravity 为 `.agents/skills/`，Cursor 为 `.cursor/skills/`，Claude Code 为 `.claude/skills/`）：

```powershell
# Windows PowerShell（在你的公众号项目根目录执行）
git clone --depth 1 https://github.com/lyhmomo/holly-wechat-agent-skills.git _tmp_skills
New-Item -ItemType Directory -Force -Path ".agents\skills" | Out-Null
Copy-Item -Recurse -Path "_tmp_skills\skills\*" -Destination ".agents\skills\"
Remove-Item -Recurse -Force "_tmp_skills"
```

```bash
# macOS / Linux（在你的公众号项目根目录执行）
git clone --depth 1 https://github.com/lyhmomo/holly-wechat-agent-skills.git _tmp_skills
mkdir -p .agents/skills
cp -r _tmp_skills/skills/* .agents/skills/
rm -rf _tmp_skills
```

---

## 🚀 快速开始

### 1. 初始化项目配置与写作规范

```powershell
New-Item -ItemType Directory -Force -Path ".aws-article" | Out-Null
Copy-Item ".agents\skills\holly-wechat-main\references\config.example.yaml" ".aws-article\config.yaml"
Copy-Item ".agents\skills\holly-wechat-main\references\writing-spec.example.md" ".aws-article\writing-spec.md"
```

在项目根目录创建 `aws.env`（**务必确保已加入 `.gitignore`，不要提交到 Git**），填入微信公众平台凭证（写作/生图 API 为可选项，不填则自动由当前对话 AI 代执行）：

```dotenv
WECHAT_1_APPID=你的AppID
WECHAT_1_APPSECRET=你的AppSecret

# 可选：外接第三方写作/生图大模型 API
WRITING_MODEL_API_KEY=
IMAGE_MODEL_API_KEY=
```

### 2. 环境校验

```powershell
# Windows
py -3 -X utf8 .agents\skills\holly-wechat-main\scripts\validate_env.py

# macOS / Linux
python3 .agents/skills/holly-wechat-main/scripts/validate_env.py
```

### 3. 常用命令速查

```powershell
# 查看内置主题（生活掌家排在第一位，支持 暖砖红 / 森林绿 / 海盐蓝）
py -3 -X utf8 .agents\skills\holly-wechat-formatting\scripts\format.py --list-themes

# 写作自检（核对摘要、加粗提要、标签列表、金句卡）
py -3 -X utf8 .agents\skills\holly-wechat-writing\scripts\write.py check drafts/你的文章目录/draft.md

# 一键微信排版（默认套用「生活掌家 × 暖砖红」）
py -3 -X utf8 .agents\skills\holly-wechat-formatting\scripts\format.py drafts/你的文章目录/article.md -o drafts/你的文章目录/article.html

# 生成 414px 手机端模拟预览页（preview.html）
py -3 -X utf8 .agents\skills\holly-wechat-formatting\scripts\preview.py drafts/你的文章目录/

# 一键上传素材并推送至微信公众号草稿箱（默认 publish_method: draft，不自动群发）
py -3 -X utf8 .agents\skills\holly-wechat-publish\scripts\publish.py --account 1 full drafts/你的文章目录/
```

---

## 🧩 9 个技能分工一览

| 技能 Slug | 职责 | 说明 |
| :--- | :--- | :--- |
| `holly-wechat-main` | 一条龙总控 | 选题 → 写稿 → 审稿 → 配图 → 排版 → 预览 → 草稿箱全链路编排 |
| `holly-wechat-topics` | 选题与标题 | 热点/常青调研，输出高传播选题卡片与摘要候选 |
| `holly-wechat-writing` | 长文写作与自检 | 遵循生活掌家轻阅读规范，内置 `write.py check` 机器配额自检 |
| `holly-wechat-review` | 合规与 AI 味审稿 | 敏感词、错别字、数据准确性、AI 味诊断与引用剥离 |
| `holly-wechat-formatting` | 微信排版与预览 | 内置 `生活掌家` 主题 + `preview.py` 手机模拟预览 + 4 套经典主题 |
| `holly-wechat-images` | 封面与信息图 | 2.35:1 封面方法论 + 国标精准数据图解 + `image_create.py check` |
| `holly-wechat-publish` | 公众号直连发布 | 直连 `api.weixin.qq.com`，自动传图、计算封面裁剪框并写入草稿箱 |
| `holly-wechat-assets` | 资料库与预设包 | 管理 `.aws-article/products/` 产品资料库与 `.aws` 预设包 |
| `holly-wechat-sticker` | 多图/小绿书贴图 | 统一画风多图策划与配文生成 |

---

## 📄 许可与致谢

- 本项目遵循 [Apache License 2.0](LICENSE) 开源许可。
- 衷心感谢开源项目 [aiworkskills/wechat-article-skills](https://github.com/aiworkskills/wechat-article-skills) 提供的优秀底座架构，详见 [NOTICE](NOTICE)。
