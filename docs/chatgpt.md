# 在 ChatGPT / Codex 里用抖音锐评

## 方式一：Codex（CLI、IDE 插件或 ChatGPT 桌面 App 里的 Codex）

Codex 在你的电脑上运行，能直接调用官方 `douyin-open-cli`，全程自动。

**1. 安装 Skill**

Codex 会读取 `~/.codex/skills/` 里的用户级 Skill。

```bash
git clone https://github.com/spongemochi/douyin-roast ~/.codex/skills/douyin-roast
uv tool install -e "$HOME/.codex/skills/douyin-roast[png]"        # 没有 uv 就用：pip install -e "$HOME/.codex/skills/douyin-roast[png]"
uvx playwright install chromium             # 出 PNG 用；没有 uv 就用：playwright install chromium
```

装完重启 Codex。

**2. 在 Codex 里说**

> $douyin-roast 锐评我今天的抖音

（也可以不加 `$douyin-roast`，直接说"锐评我今天的抖音"。）

**如果 Codex 装官方 CLI 失败**：Codex 默认在沙箱里运行，可能连不上抖音的下载地址。遇到这种情况，在自己的终端里手动安装官方 CLI：

```bash
tmp_dir="$(mktemp -d)"; curl --fail --location --proto '=https' --proto-redir '=https' \
  'https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/install.sh' \
  --output "$tmp_dir/install.sh" && sh "$tmp_dir/install.sh"
```

## 方式二：ChatGPT 网页版 / 手机（不装 Skill）

ChatGPT 网页版跑不了你电脑上的命令，所以数据和卡片都在电脑上生成，ChatGPT 只负责写锐评。上传给它的只有统计数字，没有观看记录原文。

**1. 在电脑上安装**（只需一次）

照方式一的最后一段安装官方 CLI，然后：

```bash
git clone https://github.com/spongemochi/douyin-roast ~/douyin-roast
uv tool install -e "$HOME/douyin-roast[png]" && uvx playwright install chromium
```

**2. 每天**

```bash
~/.local/bin/douyin-open-cli auth login            # 用抖音扫码
cd ~/douyin-roast
dyroast today -o ./data                            # 记下它打印的文件夹，下面记为 $D
dyroast titles $D | head -80                       # 自己扫一眼，看今天在刷什么
dyroast facts --from-json $D -o $D/facts.json --topic 话题=关键词1,关键词2
dyroast prompt $D/facts.json | pbcopy              # 复制提示词（macOS）
```

把复制的提示词粘贴给 ChatGPT。它会回一段 JSON，把这段 JSON 存成 `$D/roast.json`，然后：

```bash
dyroast check $D/facts.json $D/roast.json          # 校验有没有编数字
dyroast card $D/facts.json $D/roast.json -o $D --style all
```

`$D` 文件夹里就会出现 `card.png`、`daily.png` 和 `x.png` 三张卡片。

不想用任何 AI 也行：把 `dyroast prompt` 换成 `dyroast roast $D/facts.json -o $D/roast.json`，就会用规则模板生成锐评。
