# 在 Claude 里用抖音锐评

按你用的 Claude 产品选一种。三种方式最后都会得到同样的三张卡片。

## 方式一：Claude Code（推荐，全自动）

Claude Code 直接在你的电脑上运行，能调用官方 `douyin-open-cli`，从安装到出卡片都能自己完成。

**1. 安装 Skill**

Claude Code 会读取 `~/.claude/skills/` 里的个人 Skill，对所有项目生效。

```bash
git clone https://github.com/spongemochi/douyin-roast ~/.claude/skills/douyin-roast
uv tool install -e "$HOME/.claude/skills/douyin-roast[png]"        # 没有 uv 就用：pip install -e "$HOME/.claude/skills/douyin-roast[png]"
uvx playwright install chromium             # 出 PNG 用；没有 uv 就用：playwright install chromium
```

**2. 在 Claude Code 里说**

> 锐评我今天的抖音

没装官方 CLI 的话，Claude 会按 SKILL.md 里的官方指南先装好，然后把登录二维码发给你，用抖音 App 扫码就行。

## 方式二：Claude 桌面 App + 你的电脑

Claude 桌面 App 跑命令的地方是一个隔离环境，**连不上抖音的服务器**。所以要分工：你在自己电脑的终端里导出数据，剩下的交给 Claude。

**1. 在终端里安装并导出**（只需做一次安装）

```bash
# 安装官方 CLI
tmp_dir="$(mktemp -d)"; curl --fail --location --proto '=https' --proto-redir '=https' \
  'https://lf-aihub.douyinpic.com/obj/developer/douyin-open-cli/install.sh' \
  --output "$tmp_dir/install.sh" && sh "$tmp_dir/install.sh"

# 安装本项目
git clone https://github.com/spongemochi/douyin-roast ~/douyin-roast
uv tool install -e "$HOME/douyin-roast[png]" && uvx playwright install chromium

# 每天：登录（扫码），再导出今天的数据到项目文件夹
~/.local/bin/douyin-open-cli auth login
cd ~/douyin-roast && dyroast today -o ./data
```

**2. 在 Claude 桌面 App 里**

点输入框的「+」→「Add folder」，加上 `~/douyin-roast` 文件夹，然后说：

> 按 douyin-roast 文件夹里的 SKILL.md，用 data 里最新的数据锐评我今天的抖音（从第 2 步开始）

## 方式三：Claude 网页版 / 手机

**1. 上传 Skill**（只需一次）

把仓库打包成 ZIP，在 Claude 里打开 **Customize → Skills**，点「+」→「Create skill」→「Upload a skill」，上传这个 ZIP。

```bash
cd ~ && zip -r douyin-roast.zip douyin-roast -x 'douyin-roast/data/*' 'douyin-roast/.git/*'
```

**2. 每天**：照方式二的第 1 步在电脑上导出今天的数据，把 `data` 里最新的那个文件夹压缩成 ZIP 上传到对话里，然后说：

> 用 douyin-roast Skill 锐评这份抖音数据

注意：这种方式会把你今天的观看记录上传到 Claude 的对话里。不想上传原始记录的话，用方式一或方式二。
