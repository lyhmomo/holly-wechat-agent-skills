# 发布脚本用法

脚本路径：**`skills/holly-wechat-publish/scripts/publish.py`**（在**仓库根**执行）。

- **微信凭证**来自仓库根 **`aws.env`**，每个槽位只有三个键：`WECHAT_{N}_APPID`、`WECHAT_{N}_APPSECRET`、可选 `WECHAT_{N}_API_BASE`（空则用官方 `https://api.weixin.qq.com`）。
- **槽位的数量与展示名在 `config.yaml`**：`wechat_accounts`、`wechat_{i}_name`。`aws.env` 里**没有** `NUMBER_ACCOUNTS` 或 `WECHAT_N_NAME` 这类键，写了也不会被读。
- **`publish_method`** 在 **`config.yaml`**：**`draft`**（默认）= **`full`** 只进**草稿箱**；**`published`** = 再**提交发布**；**`none`** = **`full`** **不调接口**（用户不填微信）。**`full --publish`** 可在 **`draft`** 下单次强制发布（**`none`** 下仍跳过）。

## `publish_method` 检查

```bash
{python} skills/holly-wechat-publish/scripts/publish.py check-screening
{python} skills/holly-wechat-publish/scripts/publish.py check-screening --config .aws-article/config.yaml
```

## 微信槽位检查

```bash
{python} skills/holly-wechat-publish/scripts/publish.py check-wechat-env
{python} skills/holly-wechat-publish/scripts/publish.py accounts
```

## 一键全流程

```bash
{python} skills/holly-wechat-publish/scripts/publish.py full path/to/article-dir/

{python} skills/holly-wechat-publish/scripts/publish.py full path/to/article-dir/ --publish

{python} skills/holly-wechat-publish/scripts/publish.py --account 2 full path/to/article-dir/
```

## 改稿后覆盖同一草稿（`update-draft`）

标题、正文、配图或文末推荐有修改时，**不要重跑 `full`**（那会 `draft/add` 新建一篇草稿）。用：

```bash
{python} skills/holly-wechat-publish/scripts/publish.py update-draft path/to/article-dir/
# 显式指定草稿：
{python} skills/holly-wechat-publish/scripts/publish.py update-draft path/to/article-dir/ --media-id <media_id>
```

`media_id` 缺省读取本篇 `article.yaml` 的 `draft_media_id`；脚本会重新上传封面与正文图并调用 `draft/update`，成功返回 `errcode: 0`。

## 已群发链接台账（`links.py`）

```bash
{python} skills/holly-wechat-publish/scripts/links.py list
{python} skills/holly-wechat-publish/scripts/links.py add \
  --name "文章标题" --url "https://mp.weixin.qq.com/s/xxxx" \
  --tags 冬季健康,饮食安全 --date 2026-12-28 --dir drafts/YYYYMMDD-slug
{python} skills/holly-wechat-publish/scripts/links.py suggest path/to/article-dir/ --top 3
```

`suggest` 按标题/摘要/标签相关性给出文末 `{embed:link:}` 占位与 YAML 片段；它不直接改写 `article.yaml`（该文件含注释），由 Agent 精确编辑后重新 `format.py` 排版，再 `update-draft`。含 `tempkey` 的草稿临时链会被 `add` 拒绝。

## 正式文章读取（`getdraft.py`）

与 **`publish.py` 独立**，用于 **`freepublish/batchget`** / **`freepublish/get`** / **`freepublish/getarticle`**（仓库根执行）：

```bash
{python} skills/holly-wechat-publish/scripts/getdraft.py published-fields
{python} skills/holly-wechat-publish/scripts/getdraft.py publish-get <publish_id>
{python} skills/holly-wechat-publish/scripts/getdraft.py article-get <article_id>
```

## 分步操作

```bash
{python} skills/holly-wechat-publish/scripts/publish.py token
{python} skills/holly-wechat-publish/scripts/publish.py upload-thumb cover.jpg
{python} skills/holly-wechat-publish/scripts/publish.py upload-content-image img.png
{python} skills/holly-wechat-publish/scripts/publish.py create-draft path/to/article.yaml
{python} skills/holly-wechat-publish/scripts/publish.py publish <media_id>
```
