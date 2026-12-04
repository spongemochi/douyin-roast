# 抖音锐评 · douyin-roast

**让 AI 看看你今天刷了什么抖音，然后狠狠吐槽你。**

每天读取你今天的观看记录，在你自己的电脑上统计：刷了多少条、几秒划走一条、在哪个话题里连刷了 20 分钟。然后由你的 AI Agent 写一段毒舌锐评，生成三张能直接分享的卡片。

<p>
<img src="assets/demo-x.png" width="32%" alt="X 用 4:5 卡片">
<img src="assets/demo-card.png" width="27%" alt="竖版分享卡">
<img src="assets/demo-daily.png" width="27%" alt="每日日报">
</p>

<sub>以上卡片由虚构的示例数据生成。</sub>

## 一句话安装

如果你用 Claude Code 或 Codex，把这句话发给它：

> 参考 https://github.com/spongemochi/douyin-roast 安装抖音锐评 Skill，然后锐评我今天的抖音

它会安装抖音官方的 `douyin-open-cli` 和本项目，再把登录二维码发给你，用抖音 App 扫码就能开始。

各平台的详细用法：

- **Claude**（Claude Code / 桌面 App / 网页版）→ [docs/claude.md](docs/claude.md)
- **ChatGPT / Codex**（Codex / 网页版）→ [docs/chatgpt.md](docs/chatgpt.md)

## 先试一下（不需要抖音账号）

```bash
git clone https://github.com/spongemochi/douyin-roast && cd douyin-roast
uv tool install -e ".[png]" && uvx playwright install chromium   # 或 pip install -e ".[png]" && playwright install chromium
dyroast demo -o out
```

`out/` 里会出现 `card.png`、`daily.png`、`x.png`。

## 三张卡

| 卡片 | 尺寸 | 用途 |
| --- | --- | --- |
| `x.png` | 1080×1350（4:5） | 发 X，时间线里不会被裁 |
| `card.png` | 1080×1920（9:16） | 发朋友圈、小红书、Story |
| `daily.png` | 1080×自适应 | 每日日报：逐小时柱状图、节奏、今日兔子洞、锐评 |

## 怎么工作

```
douyin-open-cli（官方，只读）
        │  dyroast today
        ▼
今天的原始记录（只存在你电脑上）
        │  dyroast titles  → Agent 挑出今天的话题关键词
        │  dyroast facts   → 程序数数：节奏、每小时、话题连刷、点赞
        ▼
facts.json ──▶ Agent 按规则写锐评 ──▶ dyroast check（防编数字、防敏感话题）
                                            │
                                            ▼
                                 dyroast card --style all
```

几条原则：

- **数字只能来自程序。** 话题由 Agent 挑，但每个数字都由程序从真实数据里数出来；锐评里出现统计里没有的数字，`dyroast check` 会拦下。
- **不碰敏感话题。** 涉及健康、性、宗教、政治等内容的视频只计入总数，不参与任何细节统计。
- **只读。** 本项目只调用官方 CLI 的读取命令，不会替你发布、评论或点赞。

## 隐私

- 原始记录只保存在你自己的电脑上，默认位置是 `~/.dyroast/raw/`，可以随时删除。
- 卡片上没有视频标题和博主名字。
- 官方授权一次有效 1 天；不用时可以在抖音「设置 → 授权管理」里撤销。
- 用别人的账号测试时，公开分享卡片前请先征得对方同意。

## 已知限制

- 官方 CLI 还是实验版本。目前观看历史接口只返回当天的记录，而且只有一部分记录带标题；我们按"有标题的那部分"计算话题占比。
- 依赖官方 `douyin-open-cli`（目前测试的版本是 1.0.8）。接口一旦变动，可能需要更新 `dyroast/sources.py`。

## 路线图

- [x] 每日锐评：分享卡、日报、X 卡片
- [ ] 和昨天比：多刷了多少、换了什么口味
- [ ] 周报（本地存档攒够 7 天后）
- [ ] 好友兼容度（只交换由标签组成的"画像码"）
- [ ] 收藏夹 → 知识库（用官方的 `video text` 取文稿）

## 命令一览

```
dyroast demo                                  用虚构数据跑一遍
dyroast today                                 导出今天的观看记录、喜欢、收藏
dyroast titles <数据文件夹>                    列出标题，给 Agent 挑话题
dyroast facts --from-json <数据> --topic 名称=词1,词2
dyroast prompt facts.json --tone 毒舌损友      打印给 AI 的锐评提示词
dyroast check facts.json roast.json           校验锐评
dyroast roast facts.json                      不用 AI，按规则模板生成锐评
dyroast card facts.json roast.json --style all
```

## 声明

本项目是社区开源项目，与抖音、字节跳动无关。数据通过抖音开放平台官方 `douyin-open-cli` 获取，请遵守抖音开放平台的相关规则。

## 许可

[MIT](LICENSE)
