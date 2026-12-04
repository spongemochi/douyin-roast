---
name: douyin-roast
description: 每日抖音锐评：用官方 douyin-open-cli 读今天的观看记录，在本机统计后写一段毒舌锐评，生成分享卡和日报。用户说"锐评我的抖音""今天刷了多少"时使用。
---

# 抖音锐评（每日）

观看记录只在用户电脑上处理。卡片上只出现统计数字和话题名，不出现视频标题和博主名字。

## 前置条件

1. 已安装官方 `douyin-open-cli`（默认在 `~/.local/bin/`）。没有的话按官方指南安装：
   https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/douyin-open-cli-installation-guide.md
2. 已安装本项目（`dyroast` 命令可用）。没有的话在本 Skill 所在目录运行
   `uv tool install -e ".[png]" && uvx playwright install chromium`；
   没有 uv 就用 `pip install -e ".[png]" && playwright install chromium`。
   实在装不上，也可以在本目录用 `python3 -m dyroast.cli` 代替 `dyroast`。
3. 已登录：运行 `douyin-open-cli auth status`，`logged_in` 为 false 时：
   - `douyin-open-cli auth login --begin`，把返回的 `qr_image_path` 图片给用户看（macOS 可以 `open` 这个路径），请用户用抖音 App 扫码确认；
   - 用户确认后运行 `douyin-open-cli auth login --complete`。授权一次有效 1 天。

## 每日流程

1. **导出今天的数据**：`dyroast today`
   它会打印这次导出的文件夹路径，下面记为 `$D`。旧的导出不要删，它们会累积成本地存档。
2. **读标题，挑话题**：`dyroast titles $D`
   通读一遍，找出今天反复出现、或者集中在某个时间段连刷的 2 到 5 个话题。
   每个话题给一组关键词，关键词要能从标题里直接匹配到。不要选涉及健康、性、宗教、政治、家庭隐私的话题。
   不要把标题原文贴给用户。
3. **算统计**：
   `dyroast facts --from-json $D -o $D/facts.json --topic 话题A=词1,词2 --topic 话题B=词3`
   看一下 `topics`，数量明显不对就调整关键词重跑。
4. **问语气**：毒舌损友（默认）、阴阳怪气、发疯文学、温柔吐槽，让用户选；用户不在就用默认。
5. **写锐评**：运行 `dyroast prompt $D/facts.json --tone <语气>`，严格按打印出的规则写 JSON，存为 `$D/roast.json`。
6. **校验**：`dyroast check $D/facts.json $D/roast.json`。不通过就改写，最多 3 次；
   还不通过就用 `dyroast roast $D/facts.json -o $D/roast.json` 生成规则模板版。
7. **出卡片**：`dyroast card $D/facts.json $D/roast.json -o $D --style all`
   生成三张：`card.png`（竖版分享卡）、`daily.png`（每日日报）、`x.png`（X 用 4:5）。
   把 PNG 给用户看；没装 Playwright 就给 HTML。

## 规矩

- 只用只读命令。不替用户发布、评论、点赞或私信，分享由用户自己决定。
- 不把原始观看记录或标题原文贴进对话，也不上传到任何地方。
- 用户说不喜欢某一句，就删掉重写，不争辩。
- 如果数据属于别人（比如朋友的账号），提醒用户公开分享前先征得对方同意。
